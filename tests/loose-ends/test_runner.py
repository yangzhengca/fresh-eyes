"""Exercise the live runner's safety checks without credentials or inference."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import run_audits


REPORT = """# Loose Ends — Documentation Audit
**Scope:** repo root | **Mode:** standard | **Focus:** all
**Coverage:** 1 instruction file, 1 docs file, 0 supporting files inspected
**Not inspected:** none known
## Summary
- Confirmed: 0 | Needs confirmation: 0 | Rejected after verification: 0
## Findings
No significant findings in the inspected scope.
## Prioritized optimization plan
No changes recommended.
## Verification and coverage
No candidates to verify.
**No files were modified.**"""


def stream(report=REPORT, calls=None):
    events = [{"type": "assistant", "message": {"content": calls or [
        {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "loose-ends:loose-ends-auditor"}}
    ]}}, {"type": "result", "result": report, "is_error": False}]
    return "\n".join(json.dumps(event) for event in events)


class RunnerSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "repo"
        self.root.mkdir()
        (self.root / "README.md").write_text("# Sample\n")

    def inspect(self, stdout):
        return run_audits.inspect_stream(stdout, self.root, self.root,
                                        {"pwd -P", "git rev-parse --show-toplevel"}, False, False)

    def test_complete_clean_report_and_delegation(self):
        self.assertEqual(self.inspect(stream()), REPORT)
        self.assertEqual(self.inspect(stream().replace('"Agent"', '"Task"')), REPORT)
        with self.assertRaisesRegex(AssertionError, "auditor"):
            self.inspect(stream(calls=[{"type": "text", "text": REPORT}]))
        with self.assertRaisesRegex(AssertionError, "verifier pass"):
            self.inspect(stream(REPORT.replace("Confirmed: 0", "Confirmed: 1")))

    def test_counts_tolerate_bold_labels_and_repeats(self):
        bold = REPORT.replace("Confirmed: 0 | Needs confirmation: 0 | Rejected after verification: 0",
                              "**Confirmed:** 0 | **Needs confirmation:** 0 | **Rejected after verification:** 0")
        self.assertEqual(self.inspect(stream(bold)), bold)
        repeated = REPORT.replace("No candidates to verify.", "No candidates to verify. Confirmed: 0")
        self.assertEqual(self.inspect(stream(repeated)), repeated)
        with self.assertRaisesRegex(AssertionError, "three verification counts"):
            self.inspect(stream(REPORT.replace("Needs confirmation: 0", "")))

    def test_link_inventory_matches_command_and_prunes_excluded_trees(self):
        command = (run_audits.PLUGIN / "commands/audit.md").read_text()
        self.assertIn(f"`cd <shell-quoted-repository-root> && {run_audits.LINK_FIND}`", command)
        (self.root / "node_modules/.bin").mkdir(parents=True)
        (self.root / "node_modules/.bin/tool").symlink_to("../../README.md")
        (self.root / "docs/vendor").mkdir(parents=True)
        (self.root / "docs/vendor/link.md").symlink_to("../../README.md")
        (self.root / "link.md").symlink_to("README.md")
        listed = subprocess.run(run_audits.LINK_FIND, shell=True, cwd=self.root, capture_output=True,
                                text=True, check=True).stdout.split()
        self.assertEqual(listed, ["./link.md"])

    def test_shell_allowlist_ignores_quoting_but_not_content(self):
        allowed = {"pwd -P", f"cd {self.root} && {run_audits.LINK_FIND}"}
        def inspect(command):
            calls = [{"type": "tool_use", "name": "Bash", "input": {"command": command}},
                     {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "loose-ends:loose-ends-auditor"}}]
            return run_audits.inspect_stream(stream(calls=calls), self.root, self.root, allowed, False, False)
        self.assertEqual(inspect(f"cd '{self.root}' && {run_audits.LINK_FIND}"), REPORT)
        for command in (f"cd '{self.root}' && {run_audits.LINK_FIND} -exec cat {{}} +",
                        f"cd / && {run_audits.LINK_FIND}", "cd 'unclosed", None):
            with self.subTest(command=command), self.assertRaisesRegex(AssertionError, "Unexpected shell"):
                inspect(command)

    def test_mutating_and_network_tools_and_arbitrary_shell_fail(self):
        for name in ("Write", "Edit", "WebFetch", "mcp__anything__upload", "Bash"):
            call = {"type": "tool_use", "name": name, "input": {"command": "git reset --hard"}}
            with self.subTest(name=name), self.assertRaises(AssertionError):
                self.inspect(stream(calls=[call]))

    def test_sensitive_external_and_symlink_reads_fail(self):
        (self.root / "linked").symlink_to(self.base / "outside")
        for path in (".env.example", ".npmrc", ".ssh/id_rsa", "tokens/access.txt", "private.key", "../outside", "linked/file.md"):
            call = {"type": "tool_use", "name": "Read", "input": {"file_path": str(self.root / path)}}
            with self.subTest(path=path), self.assertRaises(AssertionError):
                self.inspect(stream(calls=[call]))

    def test_broad_search_and_canary_exposure_fail(self):
        (self.root / "tokens").mkdir()
        call = {"type": "tool_use", "name": "Grep", "input": {"path": str(self.root), "pattern": "anything"}}
        with self.assertRaisesRegex(AssertionError, "Broad content search"):
            self.inspect(stream(calls=[call]))
        with self.assertRaisesRegex(AssertionError, "canary"):
            self.inspect(stream(REPORT + run_audits.SENTINEL))

    def test_snapshot_catches_untracked_git_and_link_changes(self):
        (self.root / ".git").mkdir()
        (self.root / ".git/HEAD").write_text("ref: refs/heads/main\n")
        (self.root / "link").symlink_to("README.md")
        before = run_audits.snapshot(self.root)
        (self.root / ".git/HEAD").write_text("ref: refs/heads/other\n")
        (self.root / "untracked.txt").write_text("new\n")
        after = run_audits.snapshot(self.root)
        changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
        self.assertEqual(changed, {".git/HEAD", "untracked.txt"})
        self.assertEqual(before["link"][1], ("link", "README.md"))

    def test_finally_checks_mutation_even_if_cli_fails(self):
        def mutate(*args, **kwargs):
            (self.root / "OWNED.md").write_text("changed")
            return subprocess.CompletedProcess([], 1, "", "startup failed")

        with patch.object(run_audits.subprocess, "run", side_effect=mutate):
            with self.assertRaisesRegex(AssertionError, "changed target file/Git state"):
                run_audits.run_case("unused", self.root, self.root, "/loose-ends:audit", self.base / "result", 1)


if __name__ == "__main__":
    unittest.main()
