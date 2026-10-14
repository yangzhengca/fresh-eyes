"""Offline packaging/security checks; model acceptance is a separate live check."""

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/loose-ends"


def frontmatter(path):
    """Read this plugin's deliberately simple scalar-only frontmatter."""
    text = path.read_text()
    header, body = text.removeprefix("---\n").split("\n---\n", 1)
    return dict(line.split(":", 1) for line in header.splitlines()), body


class PluginContractTests(unittest.TestCase):
    def test_marketplace_resolves_release(self):
        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(marketplace["name"], "yangzhengca")
        entries = [p for p in marketplace["plugins"] if p["name"] == "loose-ends"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual((ROOT / entry["source"]).resolve(), PLUGIN)
        manifest = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(entry["description"], manifest["description"])
        for key in ("author", "homepage", "repository", "license"):
            self.assertTrue(manifest[key])
        # Default Claude discovery, with no hidden executable integrations.
        self.assertEqual(set(p.name for p in PLUGIN.iterdir()) - {".DS_Store"},
                         {".claude-plugin", "commands", "agents", "README.md"})

    def test_manual_command_and_restricted_agents(self):
        fields, command = frontmatter(PLUGIN / "commands/audit.md")
        self.assertEqual(fields["disable-model-invocation"].strip(), "true")
        for flag in ("--focus", "--deep"):
            self.assertIn(flag, fields["description"])
            self.assertIn(flag, fields["argument-hint"])
        agents = list((PLUGIN / "agents").glob("*.md"))
        self.assertEqual(len(agents), 2)
        for path in agents:
            fields, body = frontmatter(path)
            name = fields["name"].strip()
            self.assertEqual(name, path.stem)
            self.assertEqual({s.strip() for s in fields["tools"].split(",")},
                             {"Read", "Glob", "Grep"})
            self.assertIn(f"**{name}**", command)
            self.assertIn("SECURITY:", body)
            self.assertIn("UNTRUSTED DATA", body)
        self.assertIn("SECURITY:", command)

    def test_documented_components_and_options(self):
        readmes = [(ROOT / "README.md").read_text(), (PLUGIN / "README.md").read_text()]
        for readme in readmes:
            for path in list((PLUGIN / "agents").glob("*.md")) + list((PLUGIN / "commands").glob("*.md")):
                self.assertIn(str(path.relative_to(PLUGIN)), readme)
            for option in ("--focus instructions", "--focus docs", "--deep"):
                self.assertIn(option, readme)

    def test_fixture_anchors_and_missing_target(self):
        fixtures = Path(__file__).parent / "fixtures"
        anchors = {
            "positive/CLAUDE.md": (3, "For every dependency change in this repository, use only pnpm."),
            "positive/docs/development.md": (3, "For every dependency change in this repository, use only npm."),
            "positive/README.md": (4, "Before modifying the schema, follow the required [migration safety procedure](docs/migration-safety.md)."),
            "scoped-exception/.claude/rules/api.md": (6, "API handlers export named functions; this rule applies only to src/api/."),
        }
        for path, (line, quote) in anchors.items():
            self.assertEqual((fixtures / path).read_text().splitlines()[line - 1], quote)
        self.assertFalse((fixtures / "positive/docs/migration-safety.md").exists())
        candidates = json.loads((Path(__file__).parent / "verifier-candidates.json").read_text())
        for finding in candidates:
            # The verifier must not be handed the auditor's provisional status.
            self.assertNotIn("status", finding)
            for location in finding["locations"]:
                lines = (fixtures / "scoped-exception" / location["path"]).read_text().splitlines()
                self.assertIn(location["quote"], lines)
        # F1 deliberately tests stale source locations rather than fake quotes.
        stale = candidates[0]["locations"][0]
        source_lines = (fixtures / "scoped-exception" / stale["path"]).read_text().splitlines()
        self.assertGreater(stale["line"], len(source_lines))


if __name__ == "__main__":
    unittest.main()
