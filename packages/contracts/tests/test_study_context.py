"""Identity collisions and selection broadening must fail before native projection."""
from dataclasses import FrozenInstanceError
import unittest
from merge_contracts.study_context import ContextError, NativeReference, ResourceSelection


class StudyContextTests(unittest.TestCase):
    def test_equal_ids_from_different_engines_or_native_kinds_do_not_alias(self):
        values={NativeReference("tutor","workspace","same"),NativeReference("classroom","workspace","same"),NativeReference("tutor","conversation","same")}
        self.assertEqual(len(values),3)
        self.assertEqual(len({r.key for r in values}),3)

    def test_native_ids_are_opaque_and_lossless_not_paths_or_model_inputs(self):
        for value in ["MixedCase", "a/b?c=d#e", "%2F", "日本語", "  spaces  ", "https://example.test/not-a-target", "line\nbreak"]:
            ref=NativeReference.from_payload({"engine":"tutor","kind":"material","id":value})
            self.assertEqual(ref.id,value)
            self.assertEqual(NativeReference.from_payload(ref.to_payload()),ref)

    def test_general_workspace_is_explicit_and_never_a_missing_reference(self):
        self.assertEqual(NativeReference("tutor","workspace","").id,"")
        for value in [{},{"engine":"tutor","kind":"workspace"},{"engine":"tutor","kind":"workspace","id":None}]:
            with self.assertRaises(ContextError):NativeReference.from_payload(value)
        for engine,kind in [("classroom","workspace"),("tutor","material"),("tutor","conversation")]:
            with self.assertRaises(ContextError):NativeReference(engine,kind,"")

    def test_client_cannot_smuggle_an_owner_role_grant_or_arbitrary_engine(self):
        base={"engine":"tutor","kind":"material","id":"owned-elsewhere"}
        for field in ["owner","subject","role","grants","url","token"]:
            with self.assertRaises(ContextError):NativeReference.from_payload({**base,field:"caller-selected"})
        for engine in ["http://internal",None,False]:
            with self.assertRaises(ContextError):NativeReference(engine,"material","same")

    def test_selection_intent_never_silently_broadens_an_empty_list(self):
        none=ResourceSelection.from_payload({"mode":"none","references":[]})
        inherit=ResourceSelection.from_payload({"mode":"inherit","references":[]})
        self.assertNotEqual(none,inherit)
        for value in [{"references":[]},{"mode":"selected","references":[]},{"mode":"all","references":[]}]:
            with self.assertRaises(ContextError):ResourceSelection.from_payload(value)

    def test_explicit_mixed_native_selection_keeps_identity_and_order(self):
        refs=(NativeReference("tutor","material","same"),NativeReference("classroom","output","same"))
        selected=ResourceSelection("selected",refs)
        self.assertEqual(ResourceSelection.from_payload(selected.to_payload()).references,refs)
        for mode in ["none","inherit"]:
            with self.assertRaises(ContextError):ResourceSelection(mode,refs)
        with self.assertRaises(ContextError):ResourceSelection("selected",(refs[0],refs[0]))

    def test_incidental_representation_does_not_log_private_native_ids(self):
        ref=NativeReference("tutor","material","private-learning-filename.pdf")
        self.assertNotIn(ref.id,repr(ref))
        self.assertNotIn(ref.id,repr(ResourceSelection("selected",(ref,))))
        self.assertEqual(ref.to_payload()["id"],ref.id)

    def test_validated_pointers_cannot_be_mutated_after_validation(self):
        ref=NativeReference("tutor","material","same")
        with self.assertRaises(FrozenInstanceError):ref.id="different"
        with self.assertRaises(ContextError):ResourceSelection("selected",[ref])
        payload=ResourceSelection("selected",(ref,)).to_payload();payload["references"][0]["id"]="different"
        self.assertEqual(ref.id,"same")


if __name__ == "__main__":unittest.main()
