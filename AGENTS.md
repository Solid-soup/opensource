# Repository agent guidance

Follow SS-MDREC-001 in Solid-soup/layer-energy-platform (proposed PR #1678) and local governance. Resolve current HEAD, open PRs and exact-head CI before changes.

## Repository rules
Follow CONTRIBUTING.md, SECURITY.md, docs/governance/IP_BOUNDARY.md, RELEASE_GATES.md, RELEASE_CHECKLIST.md, THIRD_PARTY_LICENSES.md and RELEASE_DECISIONS.md. Apache-2.0 public code only; never import proprietary Solid Soup or SimCell material. Packages independently installable. For energydata-kit: cd packages/energydata-kit; python -m pip install --upgrade 'pip>=25.1'; python -m pip install -e . --group dev; pytest && ruff check . && mypy; from root python tools/check_all.py. Preserve UTC/local-calendar semantics, units and non-destructive flags. README reports GitHub release 0.16.0, not PyPI; verify current tags before claims. No new release or license changes without gates; ownership verification and CLA/DCO remain open.

## Execution and handoff
Recover existing work before rebuilding. Inspect actual manifests and CI, reproduce failures, fix root causes, add relevant regression tests and commit scoped changes. Prefer existing PRs. Verify exact-head CI and independent review before integration. No secrets, destructive operations or unauthorized publication. Record actual tests, SHA, PR, evidence, blockers and next executable action. Continue independent approved work if blocked.
