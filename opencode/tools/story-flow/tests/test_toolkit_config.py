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

    def test_story_planner_uses_prefetched_jira_context(self) -> None:
        orchestrator = (ROOT / "opencode" / "agents" / "story-flow.md").read_text()
        step = orchestrator.split("### 1. Identify gaps", 1)[1].split("### 2.", 1)[0]
        self.assertIn("$SF jira-context $S", step)
        self.assertIn("jira_context=", step)
        planner = (ROOT / "opencode" / "agents" / "subtask-planner.md").read_text()
        self.assertIn('action: atlassian_*\n    resource: "*"\n    effect: deny', planner)
        self.assertNotIn("action: atlassian_getJiraIssue", planner)
        self.assertIn("never call Atlassian MCP or `acli`", planner)

    def test_story_branch_uses_helper(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-flow.md").read_text()
        step = text.split("### 4. Create feature branch", 1)[1].split("### 5.", 1)[0]
        self.assertIn("$SF create-branch", step)
        self.assertNotIn("action=branch", step)

    def test_story_wrapup_uses_finish(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-flow.md").read_text()
        step = text.split("### 13. Wrap-up report", 1)[1].split("## Final output", 1)[0]
        self.assertIn("$SF finish $S --write", step)
        self.assertNotIn("--kind final", step)

    def test_story_comment_uses_deterministic_draft(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-flow.md").read_text()
        step = text.split("### 12. Comment on the story", 1)[1].split("## Token budget", 1)[0]
        self.assertIn("$SF jira-comment-draft $S", step)
        self.assertIn("$SF approve", step)
        self.assertIn("$SF jira-comment-post $S --token <t>", step)
        self.assertNotIn("launch `story-jira`", step)

    def test_story_git_blocks_force_push_flags(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-git.md").read_text()
        self.assertIn("resource: \"git push -f *\"", text)
        self.assertNotIn("resource: \"git push *-f*\"", text)

    def test_story_jira_prompts_for_link_writes(self) -> None:
        text = (ROOT / "opencode" / "agents" / "story-jira.md").read_text()
        section = text[text.index("- action: atlassian_executeWrite"):text.index("- action: atlassian_addOrEditJiraIssueComment")]
        self.assertIn("effect: ask", section)
        self.assertNotIn("effect: allow", section)
        self.assertIn("never choose or request **Allow always**", text)
        self.assertIn('name: "createJiraIssueLink"', text)


if __name__ == "__main__":
    unittest.main()
