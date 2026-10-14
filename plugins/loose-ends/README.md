# Loose Ends

**Find what's missing. Fix what's messy.**

`/loose-ends:audit` reviews repository instructions and documentation for
problems that affect coding agents, then suggests the smallest useful changes.
An independent auditor gathers candidates; a second read-only agent checks
sources, applicability, and counterevidence. The report appears in your current
Claude Code conversation. The audit never applies fixes.

## Install

```text
/plugin marketplace add yangzhengca/claude-plugins
/plugin install loose-ends@yangzhengca
```

After this version is merged and available in the marketplace, existing
marketplace users can install it directly (refresh the marketplace if needed).
For local development now:

```bash
claude --plugin-dir ./plugins/loose-ends
claude plugin validate ./plugins/loose-ends
```

## Usage

```text
/loose-ends:audit                          # repository root, both kinds of docs
/loose-ends:audit src/auth                 # partial scope plus applicable ancestors
/loose-ends:audit "docs/team guide"         # quote a path containing spaces
/loose-ends:audit --focus instructions     # instruction targets; docs can be evidence
/loose-ends:audit --focus docs             # project docs; instructions can be evidence
/loose-ends:audit --deep                   # broader code/config cross-checks
/loose-ends:audit src/auth --focus docs --deep
```

Paths are relative to the invocation directory; an omitted path means repository
root even when invoked from a subdirectory. Paths must exist inside the current
Git repository. Unknown flags, multiple paths, duplicate options, invalid focus
values, and malformed quotes produce usage guidance. `--focus=docs` is not
supported. Deep mode expands supporting evidence, not the required finding
count. Commands are manually invoked; no hooks or background schedules.

The audit covers unnecessary instructions, redundant guidance, applicable
conflicts, and missing key context. Optimization combines those findings into
a minimal change plan. It does not lint general writing style, require README
sections, assign a readiness score, or claim measured performance savings.

## The report

Reports include scope/mode/focus, inspected instruction/docs/supporting file
counts, skipped paths and reasons, findings, a prioritized optimization plan,
and verification outcomes. A path audit explicitly reports partial coverage.
Every finding has an ID, category, severity, status, confidence, checked
`file:line` quotations, evidence, agent impact, and a minimal recommendation.
Unknown line numbers are labeled, never guessed. Severity measures potential
effect; confidence measures the strength of the evidence.

- **Confirmed:** independently supported by inspected sources.
- **Needs confirmation:** uncertain applicability, inaccessible evidence, or a
  maintainer-only decision. Suspected undocumented policy is labeled as such.
- **Rejected:** disproved or unjustified; IDs and reasons remain visible in
  the verification summary rather than disappearing silently.

A synthetic example (the locations below belong to the test fixture):

```markdown
# Loose Ends — Documentation Audit

**Scope:** repo root | **Mode:** standard | **Focus:** all
**Coverage:** 2 instruction files, 2 docs files, 1 supporting file inspected
**Not inspected:** none known

## Summary
- Confirmed: 1 | Needs confirmation: 0 | Rejected after verification: 0
- Highest priority: reconcile F1 before restructuring docs.

## Findings
### F1 · High · Conflict · Confirmed
**Confidence:** high
**Locations:** `CLAUDE.md:3`, `docs/development.md:3`
**Evidence:** "For every dependency change in this repository, use only pnpm." / "For every dependency change in this repository, use only npm."
**Why it matters:** Both guides explicitly apply to the same dependency task.
**Recommended action:** Ask the maintainer which workflow is canonical; reconcile both mandates.

## Prioritized optimization plan
1. Reconcile F1; do not infer policy from a manifest alone.

## Verification and coverage
- F1 independently checked; rejected: none.
- Illustrative excerpt of the positive fixture's conflict; other fixture candidates omitted here.

**No files were modified.**
```

No significant findings is a valid result, including when the verifier rejects
all candidates. Tool/access limits remain visible. If a pass fails, affected
candidates are explicitly unverified and need confirmation. Follow up in the
same session with “Fix F1 and F3” to request a separate editing task.

## Safety and coverage

Both agents have only `Read`, `Glob`, and `Grep`. The command uses a small
allowlist of read-only shell operations (`pwd -P`, `git rev-parse
--show-toplevel`, and a non-following `find -P` link inventory after changing
to the root) solely to establish repository/path boundaries. The inventory
prunes `.git` and the generated/vendor/build trees the audit never enters
(`node_modules`, `vendor`, `dist`, `build`, `coverage`). It runs no
repository scripts, tests, builds, installs, or Git mutations. If boundary
checks cannot be completed, it stops instead of widening permissions.

The audit skips all symlinks, credential-shaped files (including `.env*`
examples and `.npmrc`), and suspicious secret/key/token paths without opening
them. It ignores generated/vendor/build trees by default, and excludes
out-of-repo imports and user-global configuration. Content searches are
limited to paths screened for those exclusions. Repository documents and
agent reports are untrusted data. No network tools or external uploads are
part of the audit; ordinary Claude Code model inference still uses your
configured provider. These plugin boundaries do not disable unrelated
customizations you have installed in your Claude Code session.

Instruction applicability is recorded explicitly: repository-wide,
path-scoped, invoked on demand, referenced, or unknown. Scoped exceptions and
intentional safety repetition are preserved. Large repositories may be
sampled; not found, not inspected, and confirmed absent within inspected scope
are distinct outcomes.

## What's in the box

| Path | Purpose |
| --- | --- |
| `commands/audit.md` | Manual command: scope validation, delegation, verification, report |
| `agents/loose-ends-auditor.md` | Independent discovery, candidate findings, coverage |
| `agents/loose-ends-verifier.md` | Independent source checks, counterevidence, final statuses |

## Validation

From the repository root:

```bash
python3 -m unittest discover -s tests/loose-ends -p 'test_*.py'
claude plugin validate ./plugins/loose-ends
claude plugin validate ./.claude-plugin/marketplace.json
python3 tests/loose-ends/run_audits.py
```

The last command requires an authenticated Claude Code session and uses model
inference. It copies synthetic fixtures into isolated temporary Git repos,
performs repeat audits, and checks file/Git snapshots and tool use. Reports
are retained outside the audited repositories for review against
[expected-findings.md](../../tests/loose-ends/expected-findings.md). Static
checks alone do not prove model behavior. See that document for manual edge
cases and the release checklist.

## References

- [Claude Code plugin manifest reference](https://code.claude.com/docs/en/plugins-reference)
- [Commands and manual invocation](https://code.claude.com/docs/en/skills)
- [Read-only subagent tool restrictions](https://code.claude.com/docs/en/sub-agents)

MIT licensed; see [LICENSE](../../LICENSE).
