import unittest

from skill_sources import SkillSource, parse_skill_source


class SourceTests(unittest.TestCase):
    def test_github_repo_and_pin(self):
        self.assertEqual(parse_skill_source("https://github.com/Owner/Repo.git"), SkillSource("owner", "repo"))
        pin = "a" * 40
        self.assertEqual(
            parse_skill_source(f"https://github.com/Owner/Repo/tree/{pin}/skills/my-skill"),
            SkillSource("owner", "repo", ref=pin, path="skills/my-skill"),
        )

    def test_blob_and_skills_sh(self):
        self.assertEqual(
            parse_skill_source("https://github.com/o/r/blob/main/skills/sample/SKILL.md"),
            SkillSource("o", "r", ref="main", path="skills/sample", exact_file=True),
        )
        self.assertEqual(
            parse_skill_source("https://skills.sh/sanyuan0704/sanyuan-skills/book-study"),
            SkillSource("sanyuan0704", "sanyuan-skills", skill="book-study"),
        )

        self.assertEqual(parse_skill_source("https://www.skills.sh/Owner/Repo/sample"),
                         SkillSource("owner", "repo", skill="sample"))
        with self.assertRaises(ValueError):
            parse_skill_source("https://www.skills.sh.example/o/r/sample")

    def test_pasted_installer_is_only_parsed(self):
        for repo in ("o/r", '"https://github.com/o/r"'):
            self.assertEqual(
                parse_skill_source(f"npx skills add {repo} --skill sample"),
                SkillSource("o", "r", skill="sample"),
            )

    def test_reject_untrusted_hosts_and_shell_syntax(self):
        for value in (
            "http://github.com/o/r",
            "https://github.com.evil.example/o/r",
            "https://github.com@evil.example/o/r",
            "https://github.com:443/o/r",
            "https://github.com/o/r?token=secret",
            "https://github.com/o/r/tree/main/../secret",
            "https://github.com/o/r/tree/main/%2e%2e/secret",
            "https://github.com/o/r/tree/main/%2fetc",
            "https://github.com/o/r/tree/main/%5csecret",
            "npx skills add o/r --skill x;whoami",
            "npx skills add o/r --skill x ; whoami",
            "npx skills add o/r --skill $(whoami)",
            "npx skills add o/r --skill x\nwhoami",
            "npx skills add o/r --skill x --yes",
            "npx skills add https://skills.sh/o/r/a --skill b",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_skill_source(value)


if __name__ == "__main__":
    unittest.main()
