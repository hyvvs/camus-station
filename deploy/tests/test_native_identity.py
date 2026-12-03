"""Real pinned-source identity overlays; no provider call or native imports."""
import ast
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("native_identity", ROOT / "deploy/adapt_native_identity.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
MANIFEST = json.loads((ROOT / "deploy/native-identity.json").read_text(encoding="utf-8"))
BRAND = json.loads((ROOT / "apps/shell/lib/brand.json").read_text(encoding="utf-8"))
SOURCE = ROOT / "upstream/deeptutor"


class NativeIdentity(unittest.TestCase):
    def test_exact_pinned_stock_overlay_and_source_preservation(self):
        before = {r["file"]: (SOURCE / r["file"]).read_bytes() for r in MANIFEST["files"]}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "overlay"
            receipt = adapter.overlay(SOURCE, out, MANIFEST, BRAND)
            self.assertEqual(receipt["stockFiles"], 68)
            self.assertEqual(len(list(out.rglob("*.yaml"))), 50)
            for row in MANIFEST["files"]:
                text = before[row["file"]].decode().replace("\r\n", "\n")
                for edit in row["edits"]:
                    text = text.replace(edit["before"], edit["after"].replace("{brand}", BRAND["name"]))
                self.assertEqual((out / row["file"]).read_text(encoding="utf-8"), text)
            self.assertEqual({p: (SOURCE / p).read_bytes() for p in before}, before)
            # No credentials/data/config/user prompts or notices in the overlay.
            self.assertTrue(all(p.startswith("deeptutor/") for p in receipt["overlayHashes"]))
            self.assertEqual(len(list(out.rglob("*.py"))), 18)

    def test_python_structure_changes_only_literal_copy_not_native_operations(self):
        class EraseCopy(ast.NodeTransformer):
            def visit_Constant(self, node):
                if isinstance(node.value, str):
                    return ast.copy_location(ast.Constant(value='<literal copy>'), node)
                return node
        overlay = adapter.prepare(SOURCE, MANIFEST, BRAND)
        for name, text in overlay.items():
            if name.endswith('.py'):
                before = ast.parse((SOURCE / name).read_text(encoding='utf-8'))
                after = ast.parse(text)
                self.assertEqual(ast.dump(EraseCopy().visit(before)), ast.dump(EraseCopy().visit(after)), name)

    def test_callback_test_copy_changes_only_the_canonical_product_expectation(self):
        spec = importlib.util.spec_from_file_location('callback_test_copy', ROOT / 'deploy/adapt_native_callback_test.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        source = SOURCE / 'tests/api/test_codex_oauth_callback.py'
        before = source.read_bytes()
        original = before.decode().replace('\r\n', '\n')
        adapted = helper.adapt(original, BRAND['name'])
        expected = 'Authentication received. You can return to ' + BRAND['name'] + '.'
        self.assertEqual(adapted.replace(expected, helper.BEFORE), original)
        self.assertEqual(source.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, 'Review changed'):
            helper.adapt(original + '\n# source drift\n', BRAND['name'])

    def test_permission_card_brands_only_stock_prefix_and_preserves_learner_paths(self):
        name = 'deeptutor/tools/workspace.py'
        prepared = adapter.prepare(SOURCE, MANIFEST, BRAND)[name]
        for text, prefix in [((SOURCE / name).read_text(encoding='utf-8'), 'DeepTutor'), (prepared, BRAND['name'])]:
            node = next(n for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'prompt' for t in n.targets))
            for chinese in [False, True]:
                request = {'source_path':'outputs/DeepTutor notes.txt', 'destination_path':'lessons/Dito and OpenMAIC.txt', 'overwrite':True}
                scope = {'request':request, 'chinese':chinese, 'action':'overwrite'}
                exec(compile(ast.Module(body=[node], type_ignores=[]), 'permission_copy', 'exec'), scope)
                self.assertTrue(scope['prompt'].startswith(prefix))
                for path in [request['source_path'], request['destination_path']]: self.assertIn(path, scope['prompt'])

    def test_plugin_copy_expectation_retains_original_compatibility_fixture(self):
        spec = importlib.util.spec_from_file_location('copy_test', ROOT / 'deploy/adapt_native_callback_test.py')
        helper = importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        source = SOURCE / 'tests/plugins/test_registry.py';before = source.read_bytes()
        original = before.decode().replace('\r\n','\n');adapted = helper.adapt_registry(original)
        self.assertEqual(adapted.replace('assert "requires tutoring engine"', 'assert "requires DeepTutor"'), original)
        self.assertEqual(source.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, 'Review changed'): helper.adapt_registry(original + '\n# source drift\n')

    def test_unreviewed_input_refused_before_any_output_is_created(self):
        manifest = copy.deepcopy(MANIFEST)
        manifest["files"][-1]["sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "overlay"
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                adapter.overlay(SOURCE, out, manifest, BRAND)
            self.assertFalse(out.exists())

    def test_source_and_ancestor_destinations_cannot_be_written(self):
        for target in [SOURCE, SOURCE.parent, SOURCE / "data"]:
            with self.assertRaisesRegex(ValueError, "separate fresh"):
                adapter.overlay(SOURCE, target, MANIFEST, BRAND)

    def test_side_chat_keeps_learner_transcripts_and_selected_text_behavior(self):
        name = "deeptutor/services/session/_turn_runtime_shared.py"
        original = (SOURCE / name).read_text(encoding="utf-8")
        adapted = adapter.prepare(SOURCE, MANIFEST, BRAND)[name]
        def extract(text):
            fn = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == "_format_side_chat_context")
            module = ast.Module(body=[fn], type_ignores=[])
            scope = {"Any": object, "_format_selection_tutor_context": lambda context, language: "selected:" + context["selected_text"]}
            exec(compile(module, "stock_side_chat", "exec"), scope)
            return scope[fn.name]
        old, new = extract(original), extract(adapted)
        context = {"parent_session_id": "DeepTutor-not-a-product-label", "conversation_messages": [{"role": "user", "content": "Dito and DeepTutor are names in my notes."}]}
        for lang in ["en", "zh"]:
            self.assertEqual(new(context, lang), old(context, lang).replace("You are Dito in a sidebar.", "You are " + BRAND["name"] + " in a sidebar.").replace("你是侧栏中的 Dito。", "你是侧栏中的 " + BRAND["name"] + "。"))
            selected = {**context, "selected_text": "DeepTutor and Dito"}
            self.assertEqual(new(selected, lang), old(selected, lang))

    def test_partner_names_placeholders_policy_and_attribution_are_retained(self):
        overlay = adapter.prepare(SOURCE, MANIFEST, BRAND)
        for language in ["en", "zh"]:
            name = "deeptutor/agents/chat/prompts/" + language + "/agentic_chat.yaml"
            original = (SOURCE / name).read_text(encoding="utf-8")
            # These native partner-identity sections are byte-identical.
            start = original.index("general_partner:")
            end = original.index("partner_turn_policy:")
            self.assertIn(original[start:end], overlay[name])
        for key in ["{user_label}", "{name}", "{description}"]:
            self.assertEqual(sum(s.count(key) for s in overlay.values()), sum((SOURCE / p).read_text(encoding="utf-8").count(key) for p in overlay))
        self.assertIn("Data Intelligence Lab at HKU", overlay["deeptutor/agents/chat/prompts/en/chat_agent.yaml"])


if __name__ == "__main__":
    unittest.main()
