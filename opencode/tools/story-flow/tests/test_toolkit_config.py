import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[4]


class ToolkitConfigTests(unittest.TestCase):
    def test_phase_commands_exist(self) -> None:
        for name in ("story-plan.md", "story-build.md", "story-ship.md"):
            self.assertTrue((ROOT / "opencode" / "commands" / name).is_file())

    def test_lambda_check_uses_sonnet_low(self) -> None:
        text = (ROOT / "opencode" / "agents" / "lambda-check.md").read_text()
        self.assertIn("model: github-copilot/claude-sonnet-5.5#low", text)

    def test_story_checks_use_cli_and_implementer(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-flow.md").read_text()
        self.assertIn("$SF checks $S run", text)
        self.assertIn("never launch `lambda-check` in Story Flow", text)
        self.assertIn("`story-implementer` session (`sessionID`) in `mode=fix`", text)
        self.assertNotIn("resource: lambda-check", text)
        self.assertIn("`$SF checks $S needed`", text)

    def test_story_git_blocks_force_push_flags(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-git.md").read_text()
        self.assertIn("resource: \"git push -f *\"", text)
        self.assertNotIn("resource: \"git push *-f*\"", text)

    def test_story_jira_denies_execute_write(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-jira.md").read_text()
        section = text[text.index("- action: atlassian_executeWrite"):text.index("- action: atlassian_addOrEditJiraIssueComment")]
        self.assertIn("effect: deny", section)


if __name__ == "__main__":
    unittest.main()
