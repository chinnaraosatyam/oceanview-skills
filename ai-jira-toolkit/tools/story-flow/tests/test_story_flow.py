"""Tests for story_flow.py. Run: python3 -m unittest discover -s opencode/tools/story-flow/tests"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import story_flow as sf  # noqa: E402

KEY = "OCEAN-1234"
HAS_GIT = shutil.which("git") is not None


def cli(*argv: str, stdin: bytes | None = None) -> tuple[int, dict]:
    out = io.StringIO()
    old_stdin = sys.stdin
    if stdin is not None:
        sys.stdin = io.TextIOWrapper(io.BytesIO(stdin))
    try:
        with contextlib.redirect_stdout(out):
            code = sf.main(list(argv))
    finally:
        sys.stdin = old_stdin
    return code, json.loads(out.getvalue())


def sh(cwd: Path, *cmd: str) -> str:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class ParseTests(unittest.TestCase):
    def test_split_helpers_remain_available_via_entrypoint(self) -> None:
        from story_flow_functions.branch_name import branch_name
        from story_flow_functions.normalize_key import normalize_key
        from story_flow_functions.render_jira_comment import render_jira_comment

        self.assertIs(sf.branch_name, branch_name)
        self.assertIs(sf.normalize_key, normalize_key)
        self.assertIs(sf.render_jira_comment, render_jira_comment)

    def test_parse_normalises_key_and_flags(self) -> None:
        r = sf.parse_command("/story OCEAN -1234 lite from=5 release=7 review-rounds=4")
        self.assertEqual(r["key"], KEY)
        self.assertTrue(r["lite"])
        self.assertEqual(r["from"], 5)
        self.assertEqual(r["release"], "v7")
        self.assertEqual(r["review_rounds"], 2)

    def test_parse_defaults_to_two_review_rounds(self) -> None:
        r = sf.parse_command("/story OCEAN-1234")
        self.assertEqual(r["review_rounds"], 2)

    def test_parse_url(self) -> None:
        self.assertEqual(sf.parse_command("https://otto-eg.atlassian.net/browse/OCEAN-77")["key"], "OCEAN-77")

    def test_parse_missing_key_needs_question(self) -> None:
        with self.assertRaises(sf.CliError) as ctx:
            sf.parse_command("lite")
        self.assertEqual(ctx.exception.code, 3)

    def test_parse_rejects_from_and_only(self) -> None:
        with self.assertRaises(sf.CliError):
            sf.parse_command("OCEAN-1 from=2 only=3")

    def test_parse_accepts_inclusive_phase_bounds(self) -> None:
        plan = sf.parse_command("/story OCEAN-1234 until=6")
        build = sf.parse_command("/story OCEAN-1234 from=7 until=10")
        ship = sf.parse_command("/story OCEAN-1234 from=11 until=13")
        self.assertEqual((plan["from"], plan["until"]), (None, 6))
        self.assertEqual((build["from"], build["until"]), (7, 10))
        self.assertEqual((ship["from"], ship["until"]), (11, 13))

    def test_parse_rejects_invalid_phase_bounds(self) -> None:
        for raw in ("OCEAN-1 from=10 until=7", "OCEAN-1 only=6 until=6", "OCEAN-1 until=14"):
            with self.subTest(raw=raw), self.assertRaises(sf.CliError):
                sf.parse_command(raw)

    def test_next_step_phase_bounds_and_prerequisites(self) -> None:
        state = sf.new_state(sf.Story(Path.cwd(), KEY), False, None)
        self.assertEqual(sf.next_step(state, None, None, False, 6)["step"], 1)
        with self.assertRaises(sf.CliError) as error:
            sf.next_step(state, 7, None, False, 10)
        self.assertEqual(error.exception.extra["incomplete_steps"], list(range(1, 7)))
        for n in range(1, 7):
            state["steps"][str(n)]["status"] = "done"
        self.assertEqual(sf.next_step(state, None, None, False, 6)["mode"], "phase-complete")
        self.assertEqual(sf.next_step(state, 7, None, False, 10)["step"], 7)
        for n in (7, 9, 10):
            state["steps"][str(n)]["status"] = "done"
        self.assertEqual(sf.next_step(state, 7, None, False, 10)["mode"], "phase-complete")
        self.assertEqual(sf.next_step(state, 11, None, False, 13)["step"], 11)
        with self.assertRaises(sf.CliError):
            sf.next_step(state, 11, None, True, 13)  # deep review is not complete

    def test_only_does_not_bypass_failure_cap(self) -> None:
        state = sf.new_state(sf.Story(Path.cwd(), KEY), False, None)
        state["failures"]["publish.pr"] = {"count": sf.FAILURE_CAP}
        self.assertEqual(sf.next_step(state, None, 11, False)["mode"], "blocked")

    def test_remote_parsing(self) -> None:
        self.assertEqual(sf.parse_remote("git@github.com:otto-ec/oceanview_amazonconnect.git"), "otto-ec/oceanview_amazonconnect")
        self.assertEqual(sf.parse_remote("https://github.com/o/n"), "o/n")

    def test_branch_name(self) -> None:
        name = sf.branch_name(KEY, "Add callback option to the queue flow")
        self.assertEqual(name, "feature/OCEAN-1234-add-callback-option-queue-flow")
        self.assertLessEqual(len(name), 50)
        self.assertRegex(name, r"^feature/OCEAN-1234-[a-z0-9-]+[a-z0-9]$")


class FailureTests(unittest.TestCase):
    def test_classification(self) -> None:
        self.assertEqual(sf.classify_failure("HTTP 401 Unauthorized"), "auth")
        self.assertEqual(sf.classify_failure("! [rejected] (non-fast-forward)"), "conflict")
        self.assertEqual(sf.classify_failure("Connection reset by peer"), "transient")
        self.assertEqual(sf.classify_failure("field summary is required"), "validation")
        self.assertEqual(sf.classify_failure("boom"), "unknown")

    def test_two_identical_failures_block(self) -> None:
        state = {"failures": {}}
        first = sf.record_failure(state, "publish.push", "timeout after 30s at 10:01")
        self.assertTrue(first["retry_allowed"])
        second = sf.record_failure(state, "publish.push", "timeout after 31s at 10:02")
        self.assertTrue(second["blocked"])
        self.assertFalse(second["retry_allowed"])

    def test_different_failure_resets_count(self) -> None:
        state = {"failures": {}}
        sf.record_failure(state, "x", "timeout")
        self.assertEqual(sf.record_failure(state, "x", "connection refused")["identical_count"], 1)


@unittest.skipUnless(HAS_GIT, "git required")
class StoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "remote.git"
        self.repo = self.tmp / "oceanview_amazonconnect"
        sh(self.tmp, "git", "init", "-q", "--bare", str(self.remote))
        self.repo.mkdir()
        sh(self.repo, "git", "init", "-q", "-b", "main")
        sh(self.repo, "git", "config", "user.email", "t@example.com")
        sh(self.repo, "git", "config", "user.name", "Test")
        sh(self.repo, "git", "remote", "add", "origin", str(self.remote))
        pkg = self.repo / "lambdas" / "packages" / "demo" / "src"
        pkg.mkdir(parents=True)
        (pkg / "app.py").write_text("x = 1\n")
        sh(self.repo, "git", "add", ".")
        sh(self.repo, "git", "commit", "-q", "-m", "init")
        sh(self.repo, "git", "push", "-q", "origin", "main")
        sh(self.repo, "git", "checkout", "-q", "-b", "feature/OCEAN-1234-demo")
        self.base = ("--repo", str(self.repo), "--key", KEY)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def prepare_releases(self) -> None:
        sh(self.repo, "git", "push", "-q", "origin", "HEAD:refs/heads/release/v9")
        sh(self.repo, "git", "push", "-q", "origin", "HEAD:refs/heads/release/v10")
        cli("init", *self.base)

    def test_create_branch_selects_numeric_latest_and_records_state(self) -> None:
        self.prepare_releases()
        code, result = cli("create-branch", *self.base, "--summary", "Add callback option")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["branch"], "feature/OCEAN-1234-add-callback-option")
        self.assertEqual(result["base"], "release/v10")
        self.assertEqual(result["base_sha"], sh(self.repo, "git", "rev-parse", "origin/release/v10"))
        self.assertEqual(sh(self.repo, "git", "branch", "--show-current"), result["branch"])
        state = json.loads((self.repo / "docs" / KEY / "workflow-state.json").read_text())
        self.assertEqual(state["feature_branch"], result["branch"])
        self.assertEqual(state["release"], "v10")

    def test_create_branch_explicit_release(self) -> None:
        self.prepare_releases()
        code, result = cli("create-branch", *self.base, "--summary", "Add callback", "--release", "v9")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["base"], "release/v9")

    def test_create_branch_rejects_dirty_tree(self) -> None:
        self.prepare_releases()
        (self.repo / "lambdas/packages/demo/src/app.py").write_text("changed\n")
        before = sh(self.repo, "git", "branch", "--show-current")
        code, result = cli("create-branch", *self.base, "--summary", "Add callback")
        self.assertEqual(code, 3, result)
        self.assertEqual(sh(self.repo, "git", "branch", "--show-current"), before)
        self.assertEqual((self.repo / "lambdas/packages/demo/src/app.py").read_text(), "changed\n")

    def test_create_branch_rejects_local_or_remote_duplicate(self) -> None:
        self.prepare_releases()
        branch = "feature/OCEAN-1234-add-callback"
        sh(self.repo, "git", "branch", branch)
        code, result = cli("create-branch", *self.base, "--summary", "Add callback")
        self.assertEqual(code, 3, result)
        self.assertTrue(result["local"])
        sh(self.repo, "git", "push", "-q", "origin", f"{branch}:refs/heads/{branch}")
        sh(self.repo, "git", "branch", "-D", branch)
        code, result = cli("create-branch", *self.base, "--summary", "Add callback")
        self.assertEqual(code, 3, result)
        self.assertTrue(result["remote"])

    def test_create_branch_rejects_missing_release_and_bad_summary(self) -> None:
        self.prepare_releases()
        code, _ = cli("create-branch", *self.base, "--summary", "Add callback", "--release", "v11")
        self.assertEqual(code, 3)
        code, _ = cli("create-branch", *self.base, "--summary", "the and")
        self.assertEqual(code, 3)

    def test_create_branch_rejects_no_release_branches(self) -> None:
        cli("init", *self.base)
        code, result = cli("create-branch", *self.base, "--summary", "Add callback")
        self.assertEqual(code, 3, result)
        self.assertIn("no release", result["error"])

    def test_create_branch_rejects_detached_head(self) -> None:
        self.prepare_releases()
        sh(self.repo, "git", "switch", "--detach")
        code, result = cli("create-branch", *self.base, "--summary", "Add callback")
        self.assertEqual(code, 4, result)
        self.assertIn("detached HEAD", result["error"])

    def test_init_creates_gitignore_state_and_log(self) -> None:
        code, r = cli("init", *self.base, "--lite")
        self.assertEqual(code, 0)
        story_dir = self.repo / "docs" / KEY
        self.assertEqual((story_dir / ".gitignore").read_text(), "*\n")
        state = json.loads((story_dir / "workflow-state.json").read_text())
        self.assertEqual(state["steps"]["1"]["status"], "skipped")
        self.assertIn("| 4 | Feature branch | ⚪ To do |", (story_dir / "workflow-state.md").read_text())
        self.assertTrue((story_dir / "execution-log.jsonl").exists())
        code, r = cli("init", *self.base)
        self.assertEqual(r["state"], "existing")

    def test_init_preserves_existing_markdown_without_json(self) -> None:
        story_dir = self.repo / "docs" / KEY
        story_dir.mkdir(parents=True)
        state_md = story_dir / "workflow-state.md"
        state_md.write_text("Existing story state\n")
        code, result = cli("init", *self.base)
        self.assertEqual(code, 3)
        self.assertIn("refusing to overwrite", result["error"])
        self.assertEqual(state_md.read_text(), "Existing story state\n")
        self.assertFalse((story_dir / "workflow-state.json").exists())

    def test_existing_gitignore_left_unchanged(self) -> None:
        story_dir = self.repo / "docs" / KEY
        story_dir.mkdir(parents=True)
        (story_dir / ".gitignore").write_text("custom\n")
        _, r = cli("init", *self.base)
        self.assertEqual(r["gitignore"], "unexpected-content-left-unchanged")
        self.assertEqual((story_dir / ".gitignore").read_text(), "custom\n")

    def test_next_step_and_set_step(self) -> None:
        cli("init", *self.base)
        _, r = cli("next", *self.base)
        self.assertEqual(r["step"], 1)
        for n in range(1, 8):
            cli("state", *self.base, "set-step", "--step", str(n), "--status", "done")
        _, r = cli("next", *self.base)
        self.assertEqual(r["step"], 9)  # step 8 skipped without deep-review
        _, r = cli("next", *self.base, "--deep-review")
        self.assertEqual(r["step"], 8)

    def test_next_cli_honors_phase_boundaries(self) -> None:
        cli("init", *self.base)
        code, result = cli("next", *self.base, "--until", "6")
        self.assertEqual((code, result["step"]), (0, 1))
        code, result = cli("next", *self.base, "--from", "7", "--until", "10")
        self.assertEqual(code, 4, result)
        self.assertEqual(result["incomplete_steps"], list(range(1, 7)))
        for n in range(1, 7):
            cli("state", *self.base, "set-step", "--step", str(n), "--status", "done")
        self.assertEqual(cli("next", *self.base, "--until", "6")[1]["mode"], "phase-complete")
        code, result = cli("next", *self.base, "--from", "7", "--until", "10")
        self.assertEqual((code, result["step"]), (0, 7))
        self.assertEqual(cli("next", *self.base, "--from", "7", "--only", "10")[0], 2)

    def test_status_dashboard_reflects_progress_and_blockers(self) -> None:
        cli("init", *self.base)
        cli("state", *self.base, "set", "--field", "summary=Add callback")
        cli("state", *self.base, "set-step", "--step", "1", "--status", "done")
        cli("state", *self.base, "set-step", "--step", "2", "--status", "failed", "--output", "Needs review")
        text = (self.repo / "docs" / KEY / "workflow-state.md").read_text()
        self.assertIn("# Story status · OCEAN-1234", text)
        self.assertIn("| Summary | Add callback |", text)
        self.assertIn("1 done · 0 skipped · 0 in progress · 1 failed", text)
        self.assertIn("| 1 | Identify gaps | ✅ Done |", text)
        self.assertIn("| 2 | Plan subtasks | ❌ Failed |", text)
        self.assertIn("Step 2: Plan subtasks (default review mode)", text)

    def test_status_dashboard_escapes_table_values(self) -> None:
        cli("init", *self.base)
        cli("state", *self.base, "set", "--field", "summary=First | second")
        text = (self.repo / "docs" / KEY / "workflow-state.md").read_text()
        self.assertIn(r"First \| second", text)

    def test_invalid_state_rejected(self) -> None:
        cli("init", *self.base)
        path = self.repo / "docs" / KEY / "workflow-state.json"
        data = json.loads(path.read_text())
        data["steps"]["3"]["status"] = "bogus"
        path.write_text(json.dumps(data))
        code, r = cli("state", *self.base, "validate")
        self.assertEqual(code, 2)
        self.assertIn("errors", r)

    def test_checks_needed_follows_fingerprint(self) -> None:
        cli("init", *self.base)
        cli("state", *self.base, "set", "--field", "packages=demo")
        _, r = cli("checks", *self.base, "needed")
        self.assertEqual(r["needed"], ["demo"])
        before = sf.fingerprint_package(self.repo, "demo")
        cli("checks", *self.base, "record", "--result", "pass", "--before", before)
        _, r = cli("checks", *self.base, "needed")
        self.assertEqual(r["needed"], [])
        (self.repo / "lambdas/packages/demo/src/__pycache__").mkdir()
        (self.repo / "lambdas/packages/demo/src/__pycache__/a.pyc").write_bytes(b"x")
        _, r = cli("checks", *self.base, "needed")
        self.assertEqual(r["needed"], [])
        (self.repo / "lambdas/packages/demo/src/app.py").write_text("x = 2\n")
        _, r = cli("checks", *self.base, "needed")
        self.assertEqual(r["needed"], ["demo"])

    def test_check_fingerprint_covers_shared_terraform_and_config(self) -> None:
        initial = sf.fingerprint_package(self.repo, "demo")
        shared = self.repo / "lambdas/packages/common_test"
        shared.mkdir()
        (shared / "lib.py").write_text("x = 1\n")
        shared_hash = sf.fingerprint_package(self.repo, "demo")
        self.assertNotEqual(initial, shared_hash)
        tf = self.repo / "terraform/resources/lambdas/demo"
        tf.mkdir(parents=True)
        (tf / "main.tf").write_text("resource {}\n")
        tf_hash = sf.fingerprint_package(self.repo, "demo")
        self.assertNotEqual(shared_hash, tf_hash)
        (self.repo / "ruff.toml").write_text("line-length = 100\n")
        self.assertNotEqual(tf_hash, sf.fingerprint_package(self.repo, "demo"))

    def test_check_pass_requires_stable_precheck_fingerprint(self) -> None:
        cli("init", *self.base)
        code, _ = cli("checks", *self.base, "record", "--package", "demo", "--result", "pass")
        self.assertEqual(code, 2)
        before = sf.fingerprint_package(self.repo, "demo")
        (self.repo / "lambdas/packages/demo/src/app.py").write_text("x = 3\n")
        code, _ = cli("checks", *self.base, "record", "--package", "demo", "--result", "pass", "--before", before)
        self.assertEqual(code, 4)
        cli("checks", *self.base, "record", "--package", "demo", "--result", "accepted")
        self.assertEqual(cli("checks", *self.base, "needed", "--package", "demo")[1]["needed"], ["demo"])

    def test_scripted_checks_record_success_and_failure(self) -> None:
        cli("init", *self.base)
        (self.repo / "lambdas/packages/demo/Taskfile.yaml").write_text('version: "3"\n')
        tf = self.repo / "terraform/resources/lambdas/demo"
        tf.mkdir(parents=True)
        calls = []

        def fake_run(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            calls.append(command)
            return subprocess.CompletedProcess(command, 0, "passed", "")

        with patch.object(sf, "run", side_effect=fake_run):
            code, result = cli("checks", *self.base, "run", "--package", "demo")
        self.assertEqual(code, 0)
        self.assertEqual([row["check"] for row in result["packages"][0]["checks"]],
                         ["lint", "type-check", "test", "terraform-fmt"])
        self.assertEqual(len(calls), 4)
        self.assertEqual(cli("checks", *self.base, "needed", "--package", "demo")[1]["needed"], [])

        def fail_run(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(command, 1, "test failed", "")

        with patch.object(sf, "run", side_effect=fail_run):
            code, result = cli("checks", *self.base, "run", "--package", "demo")
        self.assertEqual(code, 1)
        self.assertIn("test failed", result["packages"][0]["checks"][0]["output"])
        self.assertEqual(cli("checks", *self.base, "needed", "--package", "demo")[1]["needed"], ["demo"])

    def test_scripted_checks_continue_after_check_failure(self) -> None:
        cli("init", *self.base)
        (self.repo / "lambdas/packages/demo/Taskfile.yaml").write_text('version: "3"\n')
        calls = []

        def fail_lint(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            calls.append(command)
            return subprocess.CompletedProcess(command, 1 if command[-1] == "lint" else 0, "diagnostic", "")

        with patch.object(sf, "run", side_effect=fail_lint):
            code, result = cli("checks", *self.base, "run", "--package", "demo")
        self.assertEqual(code, 1)
        self.assertEqual([row["result"] for row in result["packages"][0]["checks"]], ["fail", "pass", "pass"])
        self.assertEqual(len(calls), 3)

    def test_scripted_checks_stop_when_command_cannot_start(self) -> None:
        cli("init", *self.base)
        (self.repo / "lambdas/packages/demo/Taskfile.yaml").write_text('version: "3"\n')
        terraform = self.repo / "terraform/resources/lambdas/demo"
        terraform.mkdir(parents=True)

        def missing_task(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(command, 127, "", "task: command not found")

        with patch.object(sf, "run", side_effect=missing_task) as runner:
            code, result = cli("checks", *self.base, "run", "--package", "demo")
        self.assertEqual(code, 1)
        checks = result["packages"][0]["checks"]
        self.assertEqual([row["result"] for row in checks], ["fail", "skipped", "skipped", "skipped"])
        self.assertIn("task: command not found", checks[0]["output"])
        self.assertEqual(runner.call_count, 1)
        self.assertEqual(cli("checks", *self.base, "needed", "--package", "demo")[1]["needed"], ["demo"])

    def test_scripted_checks_handle_startup_os_error(self) -> None:
        cli("init", *self.base)
        (self.repo / "lambdas/packages/demo/Taskfile.yaml").write_text('version: "3"\n')
        with patch.object(sf, "run", side_effect=PermissionError("permission denied")) as runner:
            code, result = cli("checks", *self.base, "run", "--package", "demo")
        self.assertEqual(code, 1)
        checks = result["packages"][0]["checks"]
        self.assertEqual([row["result"] for row in checks], ["fail", "skipped", "skipped"])
        self.assertIn("permission denied", checks[0]["output"])
        self.assertEqual(runner.call_count, 1)
        self.assertEqual(cli("checks", *self.base, "needed", "--package", "demo")[1]["needed"], ["demo"])

    def test_scripted_checks_detect_changes_during_run(self) -> None:
        cli("init", *self.base)
        (self.repo / "lambdas/packages/demo/Taskfile.yaml").write_text('version: "3"\n')

        def change_during_check(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            (self.repo / "lambdas/packages/demo/src/app.py").write_text("changed\n")
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch.object(sf, "run", side_effect=change_during_check):
            code, result = cli("checks", *self.base, "run", "--package", "demo")
        self.assertEqual(code, 1)
        self.assertFalse(result["packages"][0]["stable"])

    def test_cache_freshness(self) -> None:
        cache = self.tmp / "cache"
        cli_out = cli("cache", "stamp", "--repo", str(self.repo), "--cache", str(cache), "--package", "demo")
        self.assertEqual(cli_out[0], 0)
        self.assertTrue(cli("cache", "check", "--repo", str(self.repo), "--cache", str(cache))[1]["fresh"])
        (self.repo / "lambdas/packages/demo/src/app.py").write_text("x = 3\n")
        self.assertEqual(cli("cache", "check", "--repo", str(self.repo), "--cache", str(cache))[1]["stale"], ["demo"])

    def test_cache_is_stale_when_head_changes(self) -> None:
        cache = self.tmp / "cache"
        cli("cache", "stamp", "--repo", str(self.repo), "--cache", str(cache), "--package", "demo")
        sh(self.repo, "git", "commit", "-q", "--allow-empty", "-m", "new head")
        _, result = cli("cache", "check", "--repo", str(self.repo), "--cache", str(cache))
        self.assertFalse(result["fresh"])
        self.assertTrue(result["head_changed"])

    def test_checks_reject_empty_or_invalid_packages(self) -> None:
        cli("init", *self.base)
        self.assertEqual(cli("checks", *self.base, "run")[0], 2)
        self.assertEqual(cli("checks", *self.base, "run", "--package", "../demo")[0], 2)
        self.assertEqual(cli("checks", *self.base, "run", "--package", "demo")[0], 2)

    def _approved_publish(self) -> tuple[str, str]:
        cli("init", *self.base)
        (self.repo / "lambdas/packages/demo/src/app.py").write_text("x = 5\n")
        payload = json.dumps({
            "commit": {"message": f"{KEY}: demo change", "files": ["lambdas/packages/demo/src/app.py"]},
            "push": {"branch": "feature/OCEAN-1234-demo"},
            "pr": {"title": f"{KEY}: demo", "base": "main", "body": "body"},
        }).encode()
        _, saved = cli("payload", *self.base, "save", "--kind", "publish", stdin=payload)
        _, appr = cli("approve", *self.base, "--kind", "publish", "--sha256", saved["sha256"])
        return saved["sha256"], appr["token"]

    def test_publish_requires_approval(self) -> None:
        cli("init", *self.base)
        cli("payload", *self.base, "save", "--kind", "publish", stdin=b'{"x":1}')
        code, r = cli("publish", *self.base, "commit", "--token", "nope")
        self.assertEqual(code, 4)
        self.assertIn("no approval", r["error"])

    def test_approval_rejects_wrong_hash_and_tampering(self) -> None:
        digest, token = self._approved_publish()
        code, _ = cli("approve", *self.base, "--kind", "publish", "--sha256", "0" * 64)
        self.assertEqual(code, 4)
        path = self.repo / "docs" / KEY / "payloads" / "publish.payload"
        path.write_bytes(path.read_bytes() + b" ")
        code, r = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual(code, 4)
        self.assertIn("hash mismatch", r["error"])

    def test_resaving_payload_resets_approval(self) -> None:
        _, token = self._approved_publish()
        _, r = cli("payload", *self.base, "save", "--kind", "publish", stdin=b'{"other":1}')
        self.assertTrue(r["approval_reset"])
        code, _ = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual(code, 4)

    def test_publish_commit_push_pr_idempotent(self) -> None:
        _, token = self._approved_publish()
        code, r = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual((code, r["action"]), (0, "done"))
        _, again = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual(again["action"], "skip")
        self.assertEqual(sh(self.repo, "git", "rev-list", "--count", "HEAD"), "2")
        code, r = cli("op", *self.base, "begin", "--kind", "publish", "--op", "pr", "--token", token)
        self.assertEqual(code, 4)  # push must be done first
        code, r = cli("publish", *self.base, "push", "--token", token)
        self.assertEqual((code, r["action"]), (0, "done"))
        self.assertEqual(cli("publish", *self.base, "push", "--token", token)[1]["action"], "skip")
        code, r = cli("op", *self.base, "begin", "--kind", "publish", "--op", "pr", "--token", token)
        self.assertEqual(r["action"], "run")
        cli("op", *self.base, "done", "--kind", "publish", "--op", "pr", "--ref", "https://github.com/o/n/pull/1")
        state = json.loads((self.repo / "docs" / KEY / "workflow-state.json").read_text())
        self.assertEqual(state["pr_url"], "https://github.com/o/n/pull/1")
        self.assertEqual(cli("op", *self.base, "begin", "--kind", "publish", "--op", "pr", "--token", token)[1]["action"], "skip")

    def test_commit_checks_staged_content_as_exact_bytes(self) -> None:
        cli("init", *self.base)
        content = b"\x00\xff\xfe\r\n"
        path = self.repo / "lambdas/packages/demo/src/binary.dat"
        path.write_bytes(content)
        payload = json.dumps({"commit": {"message": "binary", "files": ["lambdas/packages/demo/src/binary.dat"]},
                              "push": {"branch": "feature/OCEAN-1234-demo"}}).encode()
        _, saved = cli("payload", *self.base, "save", "--kind", "publish", stdin=payload)
        _, approval = cli("approve", *self.base, "--kind", "publish", "--sha256", saved["sha256"])
        code, result = cli("publish", *self.base, "commit", "--token", approval["token"])
        self.assertEqual(code, 0, result)
        committed = subprocess.run(["git", "show", "HEAD:lambdas/packages/demo/src/binary.dat"],
                                   cwd=self.repo, check=True, capture_output=True).stdout
        self.assertEqual(committed, content)

    def test_commit_adopts_existing_commit_after_partial_run(self) -> None:
        _, token = self._approved_publish()
        sh(self.repo, "git", "commit", "-q", "-am", f"{KEY}: demo change")
        _, r = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual(r["action"], "adopted-existing")

    def test_commit_rejects_unrelated_already_staged_file(self) -> None:
        _, token = self._approved_publish()
        unrelated = self.repo / "lambdas/packages/demo/src/other.py"
        unrelated.write_text("x = 99\n")
        sh(self.repo, "git", "add", "lambdas/packages/demo/src/other.py")
        code, r = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual(code, 4)
        self.assertIn("unexpected files", r["error"])

    def test_commit_rejects_file_changed_after_approval(self) -> None:
        _, token = self._approved_publish()
        (self.repo / "lambdas/packages/demo/src/app.py").write_text("x = 6\n")
        code, r = cli("publish", *self.base, "commit", "--token", token)
        self.assertEqual(code, 4)
        self.assertIn("changed after approval", r["error"])

    def test_commit_refuses_story_dir_and_wrong_branch(self) -> None:
        cli("init", *self.base)
        payload = json.dumps({"commit": {"message": "m", "files": [f"docs/{KEY}/plan.md"]},
                              "push": {"branch": "feature/OCEAN-1234-demo"}}).encode()
        _, saved = cli("payload", *self.base, "save", "--kind", "publish", stdin=payload)
        _, appr = cli("approve", *self.base, "--kind", "publish", "--sha256", saved["sha256"])
        code, r = cli("publish", *self.base, "commit", "--token", appr["token"])
        self.assertEqual(code, 4)
        self.assertIn("not allowed", r["error"])

    def test_push_never_forces_on_divergence(self) -> None:
        _, token = self._approved_publish()
        cli("publish", *self.base, "commit", "--token", token)
        other = self.tmp / "other"
        sh(self.tmp, "git", "clone", "-q", str(self.remote), str(other))
        sh(other, "git", "checkout", "-q", "-b", "feature/OCEAN-1234-demo")
        sh(other, "git", "-c", "user.email=o@x", "-c", "user.name=o", "commit", "-q", "--allow-empty", "-m", "theirs")
        sh(other, "git", "push", "-q", "origin", "feature/OCEAN-1234-demo")
        code, r = cli("publish", *self.base, "push", "--token", token)
        self.assertEqual((code, r["class"]), (1, "conflict"))
        cli("publish", *self.base, "push", "--token", token)
        code, r = cli("publish", *self.base, "push", "--token", token)
        self.assertEqual(code, 4)
        self.assertIn("blocked", r["error"])
        _, nxt = cli("next", *self.base)
        self.assertEqual(nxt["mode"], "blocked")

    def test_op_fail_cap_via_cli(self) -> None:
        cli("init", *self.base)
        _, saved = cli("payload", *self.base, "save", "--kind", "jira-comment", stdin=b"PR: https://x\n")
        _, appr = cli("approve", *self.base, "--kind", "jira-comment", "--sha256", saved["sha256"])
        args = ("op", *self.base)
        cli(*args, "begin", "--kind", "jira-comment", "--op", "comment", "--token", appr["token"])
        _, r = cli(*args, "fail", "--kind", "jira-comment", "--op", "comment", "--error", "HTTP 503")
        self.assertTrue(r["retry_allowed"])
        cli(*args, "begin", "--kind", "jira-comment", "--op", "comment", "--token", appr["token"])
        _, r = cli(*args, "fail", "--kind", "jira-comment", "--op", "comment", "--error", "HTTP 503")
        self.assertTrue(r["blocked"])

    def test_dup_check_branch_and_preflight(self) -> None:
        cli("init", *self.base)
        _, r = cli("dup-check", *self.base, "--kind", "branch", "--branch", "feature/OCEAN-1234-demo")
        self.assertTrue(r["local"])
        self.assertFalse(r["remote"])
        code, r = cli("preflight", *self.base, "--check", "git", "--write")
        self.assertEqual(code, 0, r)
        sh(self.repo, "git", "checkout", "-q", "main")
        code, r = cli("preflight", *self.base, "--check", "git", "--write")
        self.assertEqual(code, 4)

    def test_dup_check_subtasks_is_local_only(self) -> None:
        cli("init", *self.base)
        _, r = cli("dup-check", *self.base, "--kind", "subtasks")
        self.assertEqual(r["scope"], "local-ledger-only")
        self.assertFalse(r["remote_checked"])

    def test_report_and_review_rows(self) -> None:
        cli("init", *self.base)
        cli("state", *self.base, "add-review", "--round", "1", "--findings", "1/2/0", "--fixed", "3", "--checks", "pass")
        cli("state", *self.base, "add-open-item", "--text", "Follow-up X")
        _, r = cli("report", *self.base, "--kind", "handoff", "--write")
        self.assertIn("| 1 | 1/2/0 | 3 | pass | — |", r["markdown"])
        self.assertIn(f"/story {KEY} from=1", r["markdown"])
        self.assertTrue((self.repo / "docs" / KEY / "handoff.md").exists())

    def test_finish_prints_final_markdown_and_optionally_saves_it(self) -> None:
        cli("init", *self.base)
        cli("state", *self.base, "add-review", "--round", "1", "--findings", "1/2/0", "--fixed", "3", "--checks", "pass")
        cli("state", *self.base, "add-open-item", "--text", "Follow-up X")
        _, report = cli("report", *self.base, "--kind", "final")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sf.main(["finish", *self.base, "--write"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), report["markdown"])
        self.assertIn("| 1 | 1/2/0 | 3 | pass | — |", out.getvalue())
        self.assertIn("Follow-up X", out.getvalue())
        self.assertEqual((self.repo / "docs" / KEY / "final.md").read_text(), out.getvalue())

    def test_finish_without_write_and_missing_state(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sf.main(["finish", *self.base])
        self.assertEqual(code, 2)
        self.assertIn("not initialised", json.loads(out.getvalue())["error"])
        cli("init", *self.base)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sf.main(["finish", *self.base])
        self.assertEqual(code, 0)
        self.assertTrue(out.getvalue().startswith(f"# Story Flow report: {KEY}\n"))
        self.assertFalse((self.repo / "docs" / KEY / "final.md").exists())

    def _approved_jira_comment(self) -> tuple[str, bytes]:
        cli("init", *self.base)
        body = b"PR: https://github.com/o/n/pull/42\nCheck: pass\n"
        _, saved = cli("payload", *self.base, "save", "--kind", "jira-comment", stdin=body)
        _, approval = cli("approve", *self.base, "--kind", "jira-comment", "--sha256", saved["sha256"])
        return approval["token"], body

    def test_jira_comment_post_uses_exact_approved_bytes_and_is_idempotent(self) -> None:
        token, body = self._approved_jira_comment()
        calls = []

        def runner(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            calls.append(command)
            if "list" in command:
                self.assertIn("--paginate", command)
                return subprocess.CompletedProcess(command, 0, "[]", "")
            self.assertEqual(Path(command[command.index("--body-file") + 1]).read_bytes(), body)
            return subprocess.CompletedProcess(command, 0, "created", "")

        with patch.object(sf, "run", side_effect=runner):
            code, result = cli("jira-comment-post", *self.base, "--token", token)
            self.assertEqual((code, result["action"]), (0, "done"))
            code, result = cli("jira-comment-post", *self.base, "--token", token)
            self.assertEqual((code, result["action"]), (0, "skip"))
        self.assertEqual(len(calls), 2)

    def test_jira_comment_post_adopts_exact_existing_comment(self) -> None:
        token, body = self._approved_jira_comment()
        listing = json.dumps([{"body": body.decode()}])
        with patch.object(sf, "run", return_value=subprocess.CompletedProcess([], 0, listing, "")) as runner:
            code, result = cli("jira-comment-post", *self.base, "--token", token)
        self.assertEqual((code, result["action"]), (0, "adopted-existing"))
        self.assertEqual(runner.call_count, 1)

    def test_jira_comment_post_rejects_tampered_payload_before_lookup(self) -> None:
        token, _ = self._approved_jira_comment()
        path = self.repo / "docs" / KEY / "payloads" / "jira-comment.payload"
        path.write_text("changed")
        with patch.object(sf, "run") as runner:
            code, result = cli("jira-comment-post", *self.base, "--token", token)
        self.assertEqual(code, 4, result)
        self.assertIn("hash mismatch", result["error"])
        runner.assert_not_called()

    def test_jira_comment_post_fails_closed_when_lookup_fails(self) -> None:
        token, _ = self._approved_jira_comment()
        with patch.object(sf, "run", return_value=subprocess.CompletedProcess([], 1, "", "offline")) as runner:
            code, result = cli("jira-comment-post", *self.base, "--token", token)
        self.assertEqual(code, 4, result)
        self.assertEqual(runner.call_count, 1)

    def test_jira_comment_post_timeout_is_not_blindly_retried(self) -> None:
        token, _ = self._approved_jira_comment()

        def runner(command: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(command, 0 if "list" in command else 124, "[]", "")

        with patch.object(sf, "run", side_effect=runner) as mock_run:
            code, result = cli("jira-comment-post", *self.base, "--token", token)
            self.assertEqual((code, result["action"]), (4, "uncertain"))
            code, result = cli("jira-comment-post", *self.base, "--token", token)
            self.assertEqual(code, 4, result)
            self.assertIn("uncertain", result["error"])
        self.assertEqual(mock_run.call_count, 3)  # two lookups, one attempted create

    def test_jira_context_fetches_parent_links_and_preserves_descriptions(self) -> None:
        cli("init", *self.base)
        issues = {
            KEY: {"key": KEY, "fields": {"summary": "Add login", "status": {"name": "Open"},
                "description": {"type": "doc", "content": [{"type": "paragraph", "content": [
                    {"type": "text", "text": "See spec", "marks": [{"type": "link", "attrs": {"href": "https://example.com/spec"}}]}]}]},
                "parent": {"key": "OCEAN-1"}, "issuelinks": [{"type": {"inward": "is blocked by", "outward": "blocks"},
                    "inwardIssue": {"key": "OCEAN-2"}}],
                "subtasks": [{"key": "OCEAN-3", "fields": {"summary": "Existing", "issuetype": {"name": "Sub-task"}}}],
                "customfield_12345": "Login succeeds"}},
            "OCEAN-1": {"key": "OCEAN-1", "fields": {"summary": "Epic", "status": {"name": "In Progress"}, "parent": None, "description": "Epic details"}},
            "OCEAN-2": {"key": "OCEAN-2", "fields": {"summary": "Blocker", "status": {"name": "Open"}, "description": "Blocker details"}},
        }
        with patch.object(sf, "fetch_jira_issue", side_effect=lambda story, key, field: issues[key]) as fetch:
            code, result = cli("jira-context", *self.base, "--acceptance-field", "customfield_12345")
        self.assertEqual(code, 0, result)
        self.assertEqual(fetch.call_count, 3)
        text = (self.repo / "docs" / KEY / "jira-context.md").read_text()
        for expected in ("OCEAN-1: Epic", "OCEAN-2: Blocker", "is blocked by OCEAN-2", "OCEAN-3: Existing", "https://example.com/spec", "Login succeeds"):
            self.assertIn(expected, text)
        self.assertFalse(result["comments_included"])
        self.assertNotIn("fields", result)

    def test_jira_context_missing_relations_are_reported_unknown(self) -> None:
        cli("init", *self.base)
        issue = {"key": KEY, "fields": {"summary": "Example", "status": {"name": "Open"}}}
        with patch.object(sf, "fetch_jira_issue", return_value=issue):
            code, result = cli("jira-context", *self.base)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["missing_fields"], ["parent", "issuelinks", "subtasks", f"description of {KEY}"])
        text = (self.repo / "docs" / KEY / "jira-context.md").read_text()
        self.assertIn("issuelinks: not returned by Jira; unknown", text)
        self.assertIn("Description\n\nNot returned by Jira; unknown", text)

    def test_jira_context_rejects_bad_link_without_writing(self) -> None:
        cli("init", *self.base)
        issue = {"key": KEY, "fields": {"summary": "Example", "status": {"name": "Open"},
                 "issuelinks": [{"type": {"name": "Blocks"}, "outwardIssue": {"key": "bad/key"}}]}}
        with patch.object(sf, "fetch_jira_issue", return_value=issue):
            code, result = cli("jira-context", *self.base)
        self.assertEqual(code, 1, result)
        self.assertFalse((self.repo / "docs" / KEY / "jira-context.md").exists())

    def test_jira_context_failure_preserves_existing_file(self) -> None:
        cli("init", *self.base)
        path = self.repo / "docs" / KEY / "jira-context.md"
        path.write_text(sf.JIRA_CONTEXT_MARKER + "\nold context\n")
        with patch.object(sf, "fetch_jira_issue", side_effect=sf.CliError("offline", 1)):
            code, result = cli("jira-context", *self.base)
        self.assertEqual(code, 1, result)
        self.assertEqual(path.read_text(), sf.JIRA_CONTEXT_MARKER + "\nold context\n")

    def test_jira_context_preserves_unmanaged_file(self) -> None:
        cli("init", *self.base)
        path = self.repo / "docs" / KEY / "jira-context.md"
        path.write_text("user content\n")
        with patch.object(sf, "fetch_jira_issue") as fetch:
            code, result = cli("jira-context", *self.base)
        self.assertEqual(code, 4, result)
        self.assertEqual(path.read_text(), "user content\n")
        fetch.assert_not_called()

    def test_jira_context_rejects_symlinked_destination(self) -> None:
        cli("init", *self.base)
        target = self.tmp / "user-file"
        target.write_text("keep\n")
        path = self.repo / "docs" / KEY / "jira-context.md"
        path.symlink_to(target)
        with patch.object(sf, "fetch_jira_issue") as fetch:
            code, result = cli("jira-context", *self.base)
        self.assertEqual(code, 4, result)
        self.assertEqual(target.read_text(), "keep\n")
        fetch.assert_not_called()

    def test_jira_context_invalid_field_is_rejected(self) -> None:
        cli("init", *self.base)
        code, result = cli("jira-context", *self.base, "--acceptance-field", "not-a-custom-field")
        self.assertEqual(code, 2, result)

    def test_acli_jira_fetch_requests_required_fields(self) -> None:
        issue = {"key": KEY, "fields": {"summary": "Example", "status": {"name": "Open"}}}
        with patch.object(sf, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(issue), "")) as runner:
            result = sf.fetch_jira_issue(sf.Story(self.repo, KEY), KEY, "customfield_12345")
        self.assertEqual(result, issue)
        command = runner.call_args.args[0]
        self.assertIn("--json", command)
        fields = command[command.index("--fields") + 1]
        self.assertIn("issuelinks", fields)
        self.assertIn("parent", fields)
        self.assertIn("customfield_12345", fields)

    def test_jira_comment_draft_saves_exact_text_and_resets_changed_approval(self) -> None:
        cli("init", *self.base)
        cli("state", *self.base, "set", "--field", "pr_url=https://github.com/o/n/pull/42",
            "--field", "feature_branch=feature/OCEAN-1234-demo")
        cli("checks", *self.base, "record", "--package", "demo", "--result", "accepted")
        cli("state", *self.base, "add-review", "--round", "1", "--findings", "1/2/0", "--fixed", "3", "--checks", "pass")
        cli("state", *self.base, "add-open-item", "--text", "Follow-up X")
        code, result = cli("jira-comment-draft", *self.base)
        self.assertEqual(code, 0, result)
        body = result["body"]
        self.assertIn("PR: https://github.com/o/n/pull/42", body)
        self.assertIn("demo: accepted", body)
        self.assertIn("Round 1: findings 1/2/0", body)
        self.assertIn("Follow-up X", body)
        self.assertEqual(Path(result["path"]).read_bytes(), body.encode("utf-8"))
        self.assertEqual(result["sha256"], sf.sha256_bytes(body.encode("utf-8")))
        _, approval = cli("approve", *self.base, "--kind", "jira-comment", "--sha256", result["sha256"])
        self.assertTrue(approval["token"])
        cli("state", *self.base, "add-open-item", "--text", "New follow-up")
        _, changed = cli("jira-comment-draft", *self.base)
        self.assertTrue(changed["approval_reset"])
        self.assertFalse((self.repo / "docs" / KEY / "approvals" / "jira-comment.json").exists())

    def test_jira_comment_draft_requires_recorded_pr(self) -> None:
        cli("init", *self.base)
        code, result = cli("jira-comment-draft", *self.base)
        self.assertEqual(code, 3)
        self.assertIn("PR URL", result["error"])
        self.assertFalse((self.repo / "docs" / KEY / "payloads" / "jira-comment.payload").exists())

    def test_log_excludes_tokens(self) -> None:
        _, token = self._approved_publish()
        cli("publish", *self.base, "commit", "--token", token)
        self.assertNotIn(token, (self.repo / "docs" / KEY / "execution-log.jsonl").read_text())


@unittest.skipUnless(HAS_GIT and shutil.which("bash"), "git and bash required")
class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.tmp = Path(self.tmpdir.name)
        self.repo = self.tmp / "oceanview_amazonconnect"
        self.repo.mkdir()
        sh(self.repo, "git", "init", "-q")
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.log = self.tmp / "graphify.log"
        graphify = self.bin / "graphify"
        graphify.write_text(
            '#!/usr/bin/env bash\n'
            'printf "%s\\n" "$*" >> "$GRAPH_TEST_LOG"\n'
            '[[ "${GRAPH_TEST_FAIL:-0}" == 1 ]] && exit 1\n'
            'while [[ $# -gt 0 ]]; do\n'
            '  if [[ "$1" == --out ]]; then out="$2"; shift 2; else shift; fi\n'
            'done\n'
            'mkdir -p "$out/graphify-out"\n'
            'printf "{}\\n" > "$out/graphify-out/graph.json"\n'
        )
        graphify.chmod(0o755)
        opencode = self.bin / "opencode"
        opencode.write_text('#!/usr/bin/env bash\nprintf "  x atlassian\\n  x github\\n"\n')
        opencode.chmod(0o755)
        self.env = {**os.environ, "PATH": f"{self.bin}:{os.environ.get('PATH', '')}",
                    "XDG_CONFIG_HOME": str(self.tmp / "config"), "GRAPH_TEST_LOG": str(self.log)}
        self.installer = Path(__file__).resolve().parents[3] / "install.sh"

    def install(self, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["bash", str(self.installer), *args], cwd=cwd, env=self.env,
                              capture_output=True, text=True, check=False)

    def test_repo_install_builds_code_only_graph(self) -> None:
        result = self.install(self.tmp, "--repo", str(self.repo))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue((self.repo / ".git/graphify/graphify-out/graph.json").is_file())
        self.assertIn("--code-only", self.log.read_text())
        self.assertIn("Code graph ready", result.stdout)

    def test_installed_helper_imports_split_functions(self) -> None:
        result = self.install(self.tmp, "--repo", str(self.repo), "--no-graphify")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        helper = self.repo / ".opencode/tools/story-flow/story_flow.py"
        self.assertTrue((helper.parent / "story_flow_functions/normalize_key.py").is_file())
        call = subprocess.run([sys.executable, str(helper), "parse", "/story", KEY],
                              cwd=self.tmp, capture_output=True, text=True, check=False)
        self.assertEqual(call.returncode, 0, call.stderr)
        self.assertEqual(json.loads(call.stdout)["key"], KEY)

    def test_repo_install_supports_git_worktree(self) -> None:
        sh(self.repo, "git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
           "commit", "-q", "--allow-empty", "-m", "initial")
        worktree = self.tmp / "worktree_demo"
        sh(self.repo, "git", "worktree", "add", "-q", "-b", "test-branch", str(worktree))
        gitdir = Path(sh(worktree, "git", "rev-parse", "--absolute-git-dir"))
        result = self.install(self.tmp, "--repo", str(worktree))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue((gitdir / "graphify/graphify-out/graph.json").is_file())

    def test_global_install_builds_from_checkout_only(self) -> None:
        result = self.install(self.repo, "--global")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue((self.repo / ".git/graphify/graphify-out/graph.json").is_file())

    def test_global_install_elsewhere_does_not_pick_a_checkout(self) -> None:
        result = self.install(self.tmp, "--global")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertFalse(self.log.exists())
        self.assertIn("Not inside an oceanview_amazonconnect checkout", result.stdout)

    def test_no_graphify_and_check_do_not_build(self) -> None:
        self.assertEqual(self.install(self.tmp, "--repo", str(self.repo), "--no-graphify").returncode, 0)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.install(self.repo, "--check").returncode, 0)
        self.assertFalse(self.log.exists())

    def test_graph_failure_warns_without_failing_install(self) -> None:
        self.env["GRAPH_TEST_FAIL"] = "1"
        result = self.install(self.tmp, "--repo", str(self.repo))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("Code graph build failed", result.stdout)


if __name__ == "__main__":
    unittest.main()
