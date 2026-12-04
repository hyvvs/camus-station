"""Selected materials keep source scope; validation alone confers no grants."""
from dataclasses import FrozenInstanceError
import unittest
from merge_contracts.study_context import ContextError, NativeReference, NativePointer, ScopedResourceSelection

class ScopedContextTests(unittest.TestCase):
    def pointer(self,scope):
        return NativePointer(NativeReference('tutor','material','same-id'),scope)
    def test_account_general_and_different_workspaces_do_not_alias(self):
        pointers=[self.pointer(None),self.pointer(NativeReference('tutor','workspace','')),self.pointer(NativeReference('tutor','workspace','course-a')),self.pointer(NativeReference('tutor','workspace','course-b'))]
        self.assertEqual(len(set(p.key for p in pointers)),4)
        selection=ScopedResourceSelection('selected',tuple(pointers))
        self.assertEqual(ScopedResourceSelection.from_payload(selection.to_payload()),selection)
    def test_mixed_engine_materials_keep_order_and_containing_scope(self):
        tutor=self.pointer(NativeReference('tutor','workspace','study'))
        classroom=NativePointer(NativeReference('classroom','material','same-id'),None)
        selected=ScopedResourceSelection('selected',(classroom,tutor))
        self.assertEqual(ScopedResourceSelection.from_payload(selected.to_payload()).references,(classroom,tutor))
    def test_explicit_none_inherit_and_missing_scope_are_distinct(self):
        self.assertNotEqual(ScopedResourceSelection('none'),ScopedResourceSelection('inherit'))
        with self.assertRaises(ContextError):ScopedResourceSelection('selected')
        with self.assertRaises(ContextError):NativePointer.from_payload({'reference':self.pointer(None).reference.to_payload()})
    def test_foreign_engine_or_non_workspace_scope_is_rejected(self):
        for workspace in [NativeReference('classroom','workspace','study'),NativeReference('tutor','conversation','study'),'study']:
            with self.assertRaises(ContextError):self.pointer(workspace)
        with self.assertRaises(ContextError):NativePointer(NativeReference('tutor','workspace','study'),NativeReference('tutor','workspace','other'))
    def test_client_owner_or_grant_cannot_be_embedded_in_a_pointer(self):
        raw=self.pointer(None).to_payload()
        for key in ['owner','roles','grants','url','token']:
            with self.assertRaises(ContextError):NativePointer.from_payload({**raw,key:'caller-chosen'})
    def test_duplicate_selected_pointer_and_mutable_collections_fail(self):
        pointer=self.pointer(None)
        with self.assertRaises(ContextError):ScopedResourceSelection('selected',(pointer,pointer))
        with self.assertRaises(ContextError):ScopedResourceSelection('selected',[pointer])
        with self.assertRaises(FrozenInstanceError):pointer.workspace=NativeReference('tutor','workspace','other')
    def test_payload_mutation_and_incidental_logs_do_not_change_or_expose_ids(self):
        pointer=NativePointer(NativeReference('tutor','material','private-document.pdf'),NativeReference('tutor','workspace','private-course'))
        selected=ScopedResourceSelection('selected',(pointer,));raw=selected.to_payload();raw['references'][0]['workspace']['id']='other'
        self.assertEqual(pointer.workspace.id,'private-course')
        self.assertNotIn('private-document.pdf',repr(selected));self.assertNotIn('private-course',repr(selected))

if __name__=='__main__':unittest.main()
