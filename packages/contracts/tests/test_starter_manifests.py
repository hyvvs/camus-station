"""First-party manifest metadata tests, never run skill or host commands."""
import json
from pathlib import Path
import unittest

from merge_contracts import InvocationError, parse_invocation, validate_manifests


ROOT = Path(__file__).resolve().parents[1]
NAMES = ("socratic-tutor", "answer-me-with-html", "book-study")
MANIFESTS = [
    json.loads((ROOT / "starters" / name / "skill.ui.json").read_text(encoding="utf-8"))
    for name in NAMES
]
BY_NAME = {m["name"]: m for m in MANIFESTS}


def _quote(value):
    # Test-only serializer: the parser's grammar, not shell quoting.
    return '"' + str(value).replace('"', '""') + '"'


def _form_text(manifest, form_id, values):
    """Project a fixture form onto the documented typed invocation grammar."""
    form = next(f for f in manifest["forms"] if f["id"] == form_id)
    intent = form["intent"]
    for f in form["inputs"]:
        if f["required"] and f["name"] not in values:
            raise ValueError("Missing fixture input")
    if intent["kind"] == "prompt":
        return " ".join([
            "use", manifest["name"], intent["text"],
            *(str(values[f["name"]]) for f in form["inputs"]
              if f["binding"] == "prompt" and f["name"] in values),
        ])
    parts = ["/" + manifest["name"]]
    if intent["syntax"] == "named":
        parts.append(intent["command"])
    for f in form["inputs"]:
        if f["name"] not in values:
            continue
        value = values[f["name"]]
        if f["binding"] == "argument":
            parts.append(_quote(value))
        elif f["binding"] == "flag":
            parts.append("--" + f["name"] + "=" + _quote(value))
    return " ".join(parts)


def _without_text(result):
    return {k: v for k, v in result.items() if k != "text"}


class StarterManifestsTests(unittest.TestCase):
    def test_schema_version_pins_and_parser_validation(self):
        schema = json.loads((ROOT / "skill.ui.schema.json").read_text(encoding="utf-8"))
        expected = {
            "socratic-tutor": (
                "469868f4489cbdbe178c775a0af05bb6bef63689",
                "socratic-tutor/SKILL.md", "93bb7befeb73c41b4354175f9ef765547d4f3506",
            ),
            "answer-me-with-html": (
                "4ad397361bcb59b0791b84783ed99ef91d4b2f07",
                "skills/answer-me-with-html/SKILL.md", "6a26d9bb98d08fb754e9008a85a0d7cb9bd40a7c",
            ),
            "book-study": (
                "08b6572ef108f22d4e8a3ecf9182a4bbef097744",
                "skills/book-study/SKILL.md", "643977ca2e75527e56c426f6676295a36e649600",
            ),
        }
        self.assertEqual(schema["properties"]["schema_version"]["const"], 1)
        self.assertEqual(len(validate_manifests(MANIFESTS)), 3)
        for m in MANIFESTS:
            with self.subTest(skill=m["name"]):
                self.assertEqual(m["schema_version"], 1)
                self.assertEqual(m["$schema"], "../../skill.ui.schema.json")
                self.assertTrue(set(schema["required"]) <= set(m))
                self.assertTrue(set(m) <= set(schema["properties"]))
                self.assertEqual(tuple(m["source"][k] for k in ("commit", "path", "blob")),
                                 expected[m["name"]])

    def test_forms_only_reference_declared_intents_parameters_and_gates(self):
        for m in MANIFESTS:
            commands = {c["name"]: c for c in m["commands"]}
            gate_ids = {g["id"] for g in m["gates"]}
            form_ids = [f["id"] for f in m["forms"]]
            self.assertEqual(len(form_ids), len(set(form_ids)))
            for f in m["forms"]:
                with self.subTest(skill=m["name"], form=f["id"]):
                    self.assertTrue(set(f.get("gate_ids", [])) <= gate_ids)
                    intent = f["intent"]
                    if intent["kind"] == "command":
                        c = commands[intent["command"]]
                        if intent["syntax"] == "default":
                            self.assertEqual(c["name"], m["default_command"])
                        args = {p["name"]: p for p in c["positionals"]}
                        flags = c["flags"]
                        for field in f["inputs"]:
                            param = (args if field["binding"] == "argument" else flags)[field["name"]]
                            if param.get("required", field["binding"] == "argument"):
                                self.assertTrue(field["required"])
                        bound = {(field["binding"], field["name"]) for field in f["inputs"]}
                        self.assertTrue({("argument", n) for n, p in args.items() if p.get("required", True)} <= bound)
                        self.assertTrue({("flag", n) for n, p in flags.items() if p.get("required", False)} <= bound)
                    else:
                        self.assertEqual(intent["kind"], "prompt")
                        self.assertTrue(all(field["binding"] in ("prompt", "context")
                                            for field in f["inputs"]))

    def test_book_study_all_eight_forms(self):
        m = BY_NAME["book-study"]
        fixtures = [
            ("start-resume", {"book": "Fixture Book", "chapter": 3},
             '/book-study "Fixture Book" --chapter 3', "start"),
            ("ingest", {}, "/book-study ingest", "ingest"),
            ("quiz", {}, "use book-study Quiz me", None),
            ("review", {}, "/book-study review", "review"),
            ("query", {"keyword": "spaced repetition"}, '/book-study query "spaced repetition"', "query"),
            ("compare", {"a": "Fixture A", "b": "Fixture B"}, '/book-study compare "Fixture A" "Fixture B"', "compare"),
            ("questions", {}, "/book-study questions", "questions"),
            ("status", {}, "/book-study status", "status"),
        ]
        self.assertEqual(len(m["forms"]), 8)
        self.assertEqual({f["id"] for f in m["forms"]}, {row[0] for row in fixtures})
        for form, values, typed, operation in fixtures:
            with self.subTest(form=form):
                direct = parse_invocation(typed, MANIFESTS)
                from_form = parse_invocation(_form_text(m, form, values), MANIFESTS)
                self.assertEqual(_without_text(direct), _without_text(from_form))
                self.assertEqual(direct["skill_id"], "book-study")
                self.assertEqual(direct["command"], operation)
                self.assertEqual(direct["mode"], "explicit")
        result = parse_invocation(fixtures[0][2], MANIFESTS)
        self.assertEqual(result["arguments"], {"book": "Fixture Book"})
        self.assertEqual(result["flags"], {"chapter": 3})
        self.assertNotIn("quiz", {c["name"] for c in m["commands"]})

    def test_html_config_forms_equivalence(self):
        m = BY_NAME["answer-me-with-html"]
        fixtures = [
            ("config-list", {}, "/answer-me-with-html config"),
            ("config-set", {"key": "open", "value": "off"}, "/answer-me-with-html config open off"),
            ("config-set", {"key": "update_check", "value": "false"}, "/answer-me-with-html config update_check false"),
            ("config-set", {"key": "theme", "value": "blueprint"}, "/answer-me-with-html config theme blueprint"),
            ("config-set", {"key": "scale", "value": "1.2"}, "/answer-me-with-html config scale 1.2"),
            ("config-reset", {"key": "open"}, "/answer-me-with-html config reset open"),
            ("config-reset", {}, "/answer-me-with-html config reset"),
        ]
        for form, values, typed in fixtures:
            with self.subTest(typed=typed):
                direct = parse_invocation(typed, MANIFESTS)
                from_form = parse_invocation(_form_text(m, form, values), MANIFESTS)
                self.assertEqual(_without_text(direct), _without_text(from_form))
                self.assertEqual(direct["skill_id"], m["id"])
                self.assertEqual(direct["arguments"], values)
        with self.assertRaises(InvocationError):
            parse_invocation("/answer-me-with-html config invented-key off", MANIFESTS)

    def test_html_settings_schema_and_server_defaults(self):
        m = BY_NAME["answer-me-with-html"]
        properties = m["config_schema"]["properties"]
        self.assertEqual(set(properties), {
            "open", "theme", "mode", "style", "scale", "voice", "update_check",
            "close_after_reply", "colophon", "pages_dir",
        })
        self.assertFalse(m["config_schema"]["additionalProperties"])
        for name in ("open", "update_check", "close_after_reply", "colophon"):
            self.assertEqual(properties[name]["type"], "boolean")
        for name in ("open", "update_check"):
            self.assertIs(properties[name]["default"], False)
        self.assertEqual(properties["mode"]["enum"], ["auto", "light", "dark"])
        self.assertEqual(properties["style"]["enum"], ["off", "80", "strict"])
        self.assertEqual(properties["scale"]["minimum"], 0.8)
        self.assertEqual(properties["scale"]["maximum"], 1.5)
        self.assertEqual(properties["scale"]["multipleOf"], 0.05)
        self.assertEqual(set(properties), set(m["commands"][0]["positionals"][0]["choices"]))
        self.assertEqual(set(properties), set(m["commands"][1]["positionals"][0]["choices"]))
        self.assertFalse(m["rules"][0]["default"])

    def test_license_and_video_gates_are_not_permissions(self):
        book = BY_NAME["book-study"]
        html = BY_NAME["answer-me-with-html"]
        self.assertEqual(book["license_evidence"][0]["spdx"], "MIT")
        self.assertEqual(book["gates"][0]["scope"], "install-enable")
        self.assertEqual(book["gates"][0]["status"], "approved-local")
        self.assertEqual(html["gates"][0]["status"], "approved-local")
        self.assertEqual(next(g for g in html["gates"] if g["id"] == "html-video")["status"], "pending-approval")
        video = next(f for f in html["forms"] if f["id"] == "video")
        self.assertEqual(video["intent"]["kind"], "prompt")
        self.assertIn("html-video", video["gate_ids"])
        self.assertIn("video", html["native_cli_operations"])
        self.assertNotIn("video", {c["name"] for c in html["commands"]})
        self.assertNotIn("update", html["native_cli_operations"])
        self.assertIn("update", {c["name"] for c in html["commands"]})
        self.assertFalse(BY_NAME["socratic-tutor"]["commands"])
        self.assertFalse(BY_NAME["socratic-tutor"]["native_cli_operations"])
        self.assertFalse(book["native_cli_operations"])

    def test_socratic_prompt_form(self):
        m = BY_NAME["socratic-tutor"]
        result = parse_invocation(_form_text(m, "learn", {"topic": "fractions"}), MANIFESTS)
        self.assertEqual(result["skill_id"], m["id"])
        self.assertIsNone(result["command"])
        self.assertEqual(result["mode"], "explicit")


if __name__ == "__main__":
    unittest.main()
