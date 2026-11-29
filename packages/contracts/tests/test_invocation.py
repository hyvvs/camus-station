"""Contracts use synthetic metadata; no third-party content or execution."""
import copy
import unittest

from merge_contracts import (
    InvocationError,
    complete_invocation,
    invocation_help,
    parse_invocation,
    validate_manifests,
)


SKILLS = [
    {
        "id": "book-id",
        "name": "book-study",
        "description": "Read books with spaced repetition and chapter review.",
        "commands": [
            {
                "name": "start",
                "positionals": [{"name": "book"}],
                "flags": {
                    "chapter": {"type": "integer"},
                    "path": {"type": "string"},
                    "review": {"type": "boolean", "default": False},
                    "ratio": {"type": "number"},
                },
            },
            {"name": "ingest"},
            {"name": "compare", "positionals": [{"name": "a"}, {"name": "b"}]},
            {"name": "query", "positionals": [{"name": "keyword"}]},
            {"name": "config", "positionals": [{"name": "key"}]},
            {
                "name": "config open",
                "positionals": [{"name": "value", "choices": ["on", "off"]}],
            },
            {
                "name": "review",
                "flags": {
                    "format": {"choices": ["short", "long"], "default": "short"},
                    "topic": {"required": True},
                },
            },
        ],
        "default_command": "start",
    },
    {"id": "tutor", "description": "Teach mathematics through Socratic questions."},
    {
        "id": "page",
        "description": "Visualize concepts in HTML diagrams.",
        "auto_activate": False,
    },
]


class InvocationTests(unittest.TestCase):
    def parse(self, message, **kwargs):
        return parse_invocation(message, SKILLS, **kwargs)

    def test_quoted_book_and_typed_flags(self):
        message = '/book-study "The Art of Learning" --chapter 3 --ratio=.5 --review'
        self.assertEqual(self.parse(message), {
            "skill_id": "book-id", "command": "start",
            "arguments": {"book": "The Art of Learning"},
            "flags": {"chapter": 3, "ratio": 0.5, "review": True},
            "mode": "explicit", "text": message,
        })

    def test_windows_paths_are_literal_even_at_closing_quote(self):
        result = self.parse(r'/book-study "C:\My Books\A.epub" --path="C:\Output Folder\"')
        self.assertEqual(result["arguments"]["book"], r"C:\My Books\A.epub")
        self.assertEqual(result["flags"]["path"], "C:\\Output Folder\\")
        result = self.parse(r"/book-study C:\Books\A.epub --path '\\server\share\output folder'")
        self.assertEqual(result["arguments"]["book"], r"C:\Books\A.epub")
        self.assertEqual(result["flags"]["path"], r"\\server\share\output folder")

    def test_literal_apostrophes_and_doubled_quotes(self):
        result = self.parse("""/book-study compare O'Reilly "He said ""hello""." """)
        self.assertEqual(result["arguments"], {"a": "O'Reilly", "b": 'He said "hello".'})
        self.assertEqual(self.parse("/book-study query 'reader''s notes'")["arguments"]["keyword"],
                         "reader's notes")

    def test_no_shell_expansion(self):
        message = r'/book-study query "$(whoami); $HOME | %USERPROFILE% & *"'
        self.assertEqual(self.parse(message)["arguments"]["keyword"],
                         "$(whoami); $HOME | %USERPROFILE% & *")

    def test_longest_declared_subcommand_and_choice(self):
        result = self.parse("/book-study config open off")
        self.assertEqual(result["command"], "config open")
        self.assertEqual(result["arguments"], {"value": "off"})
        self.assertEqual(self.parse("/book-study config theme")["command"], "config")
        with self.assertRaises(InvocationError):
            self.parse("/book-study config open maybe")

    def test_subcommand_without_default(self):
        manifest = [{"id": "example", "description": "Sample",
                     "commands": [{"name": "known"}]}]
        self.assertIsNone(parse_invocation("/example", manifest)["command"])
        with self.assertRaises(InvocationError):
            parse_invocation("/example invented", manifest)

    def test_no_invented_prompt_skill_commands(self):
        result = self.parse("/tutor make a question --anything")
        self.assertIsNone(result["command"])
        self.assertEqual(result["arguments"], {})
        self.assertEqual(result["flags"], {})

    def test_explicit_use_selects_guidance(self):
        result = self.parse("Use BOOK-STUDY to study today")
        self.assertEqual((result["skill_id"], result["mode"], result["command"]),
                         ("book-id", "explicit", None))

    def test_boolean_defaults_and_explicit_false(self):
        self.assertEqual(self.parse("/book-study Book")["flags"], {"review": False})
        self.assertEqual(self.parse("/book-study Book --review=false")["flags"], {"review": False})
        with self.assertRaises(InvocationError):
            self.parse("/book-study Book --review=yes")

    def test_flag_terminator_and_quoted_flag_like_value(self):
        self.assertEqual(self.parse('/book-study query "--chapter"')["arguments"]["keyword"],
                         "--chapter")
        self.assertEqual(self.parse("/book-study query -- --chapter")["arguments"]["keyword"],
                         "--chapter")
        self.assertEqual(self.parse('/book-study Book --path "--folder"')["flags"]["path"],
                         "--folder")
        self.assertEqual(self.parse('/book-study query ""')["arguments"]["keyword"], "")

    def test_missing_unknown_duplicate_and_invalid_values(self):
        invalid = [
            "/book-study",
            "/book-study compare A",
            "/book-study compare A B C",
            "/book-study Book --unknown 1",
            "/book-study Book --chapter",
            "/book-study Book --chapter --review",
            "/book-study Book --chapter 1.5",
            "/book-study Book --chapter=1 --chapter=2",
            "/book-study Book --ratio=NaN",
            "/book-study Book --ratio=1e999",
            '/book-study "unfinished',
            "/book-study review",
            "/book-study review --topic test --format huge",
            "/book-study query \0",
        ]
        for message in invalid:
            with self.subTest(message=message), self.assertRaises(InvocationError):
                self.parse(message)

    def test_required_flag_and_choice_default(self):
        result = self.parse("/book-study review --topic spaced")
        self.assertEqual(result["flags"], {"topic": "spaced", "format": "short"})

    def test_reserved_slash_and_caller_extensions(self):
        manifests = [{"id": "config", "description": "Configuration"},
                     {"id": "special", "description": "Special operations"}]
        self.assertIsNone(parse_invocation("/CONFIG help", manifests))
        self.assertIsNone(parse_invocation("/special", manifests, reserved=["/special"]))
        self.assertEqual(parse_invocation("use config", manifests)["skill_id"], "config")
        self.assertNotIn("/config", complete_invocation("/", manifests))
        self.assertIn("/special", complete_invocation("/", manifests))
        self.assertEqual(complete_invocation("/", manifests, reserved=["special"]), [])

    def test_unknown_slash_does_not_trigger_description_matching(self):
        for text in ["/unknown chapter review", "/tmp/chapter", "/book-study@bot chapter",
                     "/book-study@otherbot chapter"]:
            with self.subTest(text=text):
                self.assertIsNone(self.parse(text, auto_activate=True))

    def test_unknown_explicit_use_does_not_trigger_description_matching(self):
        for text in ["use unknown chapter review", "Use UNKNOWN mathematics",
                     "use unknown@bot chapter review", "use unknown: chapter review"]:
            for enabled in (False, True):
                with self.subTest(text=text, auto_activate=enabled):
                    self.assertIsNone(self.parse(text, auto_activate=enabled))

    def test_description_matching_only_suggests_by_default(self):
        text = "Teach me mathematics"
        result = self.parse(text)
        self.assertEqual((result["skill_id"], result["mode"], result["command"]),
                         ("tutor", "suggest", None))
        self.assertEqual(self.parse(text, auto_activate=True)["mode"], "auto")
        self.assertIsNone(self.parse("Hello!"))
        self.assertIsNone(self.parse("teach books"))
        self.assertEqual(self.parse("chapter review")["skill_id"], "book-id")

    def test_manual_only_skill_requires_explicit_selection_or_per_skill_opt_in(self):
        for enabled in (False, True):
            with self.subTest(auto_activate=enabled):
                self.assertIsNone(self.parse("HTML diagrams", auto_activate=enabled))
                self.assertEqual(self.parse("use page HTML diagrams", auto_activate=enabled)["mode"], "explicit")
                self.assertEqual(self.parse("/page HTML diagrams", auto_activate=enabled)["mode"], "explicit")
        opted_in = copy.deepcopy(SKILLS)
        opted_in[2]["auto_activate"] = True
        self.assertEqual(parse_invocation("HTML diagrams", opted_in)["mode"], "suggest")
        self.assertEqual(parse_invocation("HTML diagrams", opted_in, auto_activate=True)["mode"], "auto")
        self.assertEqual(complete_invocation("/pa", SKILLS), ["/page"])

    def test_completion_uses_declared_names_and_available_flags(self):
        self.assertEqual(complete_invocation("/bo", SKILLS), ["/book-study"])
        self.assertEqual(complete_invocation("use ", SKILLS),
                         ["use book-study", "use tutor", "use page"])
        self.assertEqual(complete_invocation("/book-study conf", SKILLS),
                         ["/book-study config", "/book-study config open"])
        self.assertEqual(complete_invocation("/book-study Book --ch", SKILLS),
                         ["/book-study Book --chapter"])
        self.assertNotIn("/book-study Book --chapter 3 --chapter",
                         complete_invocation("/book-study Book --chapter 3 ", SKILLS))
        self.assertEqual(complete_invocation("/book-study Book --chapter ", SKILLS), [])
        self.assertEqual(complete_invocation("/book-study query -- ", SKILLS), [])
        self.assertEqual(complete_invocation("/tutor ", SKILLS), [])

    def test_help_reflects_schema(self):
        help_text = invocation_help(SKILLS, "book-id")
        self.assertIn("/book-study config open <value:string>", help_text)
        self.assertIn("Choices: on, off.", help_text)
        self.assertIn("--chapter <integer>", help_text)
        self.assertIn("(default)", help_text)
        self.assertNotIn("/tutor", help_text)
        self.assertNotIn("invented", help_text)
        with self.assertRaises(InvocationError):
            invocation_help(SKILLS, "missing")


class ManifestTests(unittest.TestCase):
    def test_detached_and_idempotent_normalization(self):
        source = copy.deepcopy(SKILLS)
        normalized = validate_manifests(source)
        self.assertEqual(normalized, validate_manifests(normalized))
        normalized[0]["commands"][0]["flags"]["chapter"]["type"] = "number"
        self.assertEqual(source, SKILLS)

    def test_reject_invalid_manifest_fields(self):
        invalid = [
            [{"id": "x", "description": ""}],
            [{"id": "x", "name": "../x", "description": "x"}],
            [{"id": "x", "description": "x", "auto_activate": "false"}],
            [{"id": "x", "description": "x", "commands": {}}],
            [{"id": "x", "description": "x", "default_command": "missing"}],
            [{"id": "x", "description": "x", "commands": [{"name": "a  b"}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a"}, {"name": "a"}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "flags": {"--bad": {}}}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "flags": {"bad": {"type": "array"}}}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "flags": {"bad": {"type": "integer", "default": True}}}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "flags": {"bad": {"default": "x", "choices": ["y"]}}}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "flags": {"bad": {"required": True, "default": "x"}}}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "positionals": [{"name": "optional", "required": False}, {"name": "required"}]}]}],
            [{"id": "x", "description": "x", "commands": [{"name": "a", "positionals": [{"name": "same"}], "flags": {"same": {}}}]}],
            [{"id": "x", "description": "x"}, {"id": "x", "name": "y", "description": "y"}],
            [{"id": "x", "description": "x"}, {"id": "y", "name": "x", "description": "y"}],
            [{"id": "x", "name": "a", "description": "x"}, {"id": "a", "name": "y", "description": "y"}],
        ]
        for manifest in invalid:
            with self.subTest(manifest=manifest), self.assertRaises(InvocationError):
                validate_manifests(manifest)

    def test_invalid_reserved_configuration(self):
        for reserved in ["foo", [None], ["../foo"]]:
            with self.subTest(reserved=reserved), self.assertRaises(InvocationError):
                parse_invocation("hello", SKILLS, reserved=reserved)


if __name__ == "__main__":
    unittest.main()
