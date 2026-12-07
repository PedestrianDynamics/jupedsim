# V+V integration: design and tasks

How the verification and validation (V+V) suite of `jupedsim-web-community` became part of
jupedsim on the branch `integrate-scenarios` (PR #1781), with the parts of
`jupedsim-scenarios` it needs. The work ran as a 15-task plan (2026-12-01 to 2026-12-03),
each task implemented, reviewed and fixed in turn, followed by changes on the PR. Findings
that are still open are listed in [`VV-REVIEW-FINDINGS.md`](VV-REVIEW-FINDINGS.md).

## Goal

1. **`jupedsim.validation_verification`**: a public submodule shipped in the wheel. One
   Jupyter notebook per V+V row (70 rows: IMO 12, RiMEA 19, NIST 18, ISO 21), the scenario
   files, `coverage.json`, the expected outcomes, a small API to record and check results,
   and a runner (`python -m jupedsim.validation_verification`) that executes the notebooks,
   collects the results and compares them with the expected outcomes.
2. **Internal supporting code**: the scenario runner from `jupedsim-scenarios`, V+V helpers,
   scenario builders, premovement and movement-disability helpers, in
   `jupedsim.internal.scenarios` and `jupedsim.internal.validation_verification`. No API
   guarantees.
3. **The V+V report**: a third Sphinx project (`jupedsim.org/vv/`), versioned per release
   like the docs (`/vv/<version>/`). Every publish reruns all notebooks.

For the 2.0 release every V+V result of the 1.4 era must still hold. The expected outcomes
encode that. *On the PR:* the comparison is an internal regression check that reports and
never fails (Decision 10); the report shows only the current results.

## Result

A full run of all 70 notebooks gives **Pass 54, Fail 3, Scripted 4, Not supported 9, Error
0**. Against the published 1.4.2 report (2026-11-19: Pass 52, Fail 3, Scripted 6, Pending 9)
57 rows keep their outcome and 13 differ. All 13 differences follow from status changes in
the source repository's `coverage.json` after the published run, none from the port or from
jupedsim. No row went from Pass to Fail. Measured values were compared with 1.4 only where a
1.4 number was at hand; several crowd scenarios shifted while still passing (see
`VV-REVIEW-FINDINGS.md`, T15-I1).

Verification at the end of the plan: all test suites pass (unit 394, `pythontests` 1279,
`websitetoolingtests` 192, Rust 70), plus the 70 slow tests (41 min); `pre-commit
--all-files` passes; `ninja website-vv` builds the report from the full run. After the
upstream merge: unit 409, `pythontests` 1339, `websitetoolingtests` 193; CI on the PR is
green.

## Where things are

| Path | Contents |
|------|----------|
| `python_modules/jupedsim/jupedsim/validation_verification/` | public API (`__init__.py`), CLI (`__main__.py`), `_runner.py`, `_records.py`, `_outcome.py`, `_expected.py`, `coverage.json`, `notebooks/<std>/<slug>.ipynb` (70, no outputs), `scenarios/<std>/<name>.json` (60) |
| `python_modules/jupedsim/jupedsim/internal/scenarios/` | scenario runner ported from `jupedsim-scenarios` `d922baa` |
| `python_modules/jupedsim/jupedsim/internal/validation_verification/` | V+V helpers, scenario builders, premovement, movement disability, exit steering |
| `python_modules/jupedsim/tests/test_scenarios_*.py`, `test_vv_*.py` | unit tests of the runner, the API, the CLI, the helpers and the report extension; smoke test of three notebooks |
| `jupedsim.org/vv/` | report project: `conf.py`, `_ext/vv_report.py`, `index.md`, 4 standard pages, 70 row pages |
| `jupedsim.org/tools/jps_website_tooling/` | target `vv`, `publish vv`, `tag vv`, `versions --kind`, search index over `vv/<version>` |
| `.github/workflows/vv.yml` | release workflow: run, merge, build, publish and tag the report |
| `.github/workflows/build-documentation.yml` | PR previews and pushes: the report in fast mode (every row "Not run") |
| `.github/workflows/nightly.yml` | nightly on master: all notebooks, `vv-compare`, the whole website published to testing.jupedsim.org |

## Design decisions

Numbered as in the plan; changes made on the PR after the plan are marked.

1. **Module layout.** Public `jupedsim.validation_verification`; supporting code internal.
   `import jupedsim` imports none of it and none of its dependencies.
2. **Notebooks only.** The pytest V+V suite is not ported as tests: each row's checks live
   in exactly one notebook. pytest covers the internal code, the API, the runner and the
   report extension.
3. **Runner port.** `jupedsim-scenarios` ported and trimmed to what the notebooks use. Removed:
   CLI, HTML report, local sweep layout, ZIP and directory loading (only self-contained JSON
   with `walkable_area_wkt`), the runtime pip installer, unused plotting. Direct steering
   maps to `add_agent(…, steer_to=…)` and `agent.reroute(steer_to=…)`; trajectories are HDF5.
4. **Model names.** Scenarios keep their 1.4 model names; the runner maps them to the classes
   that implement the 1.4 model: `CollisionFreeSpeedModel` →
   `CollisionFreeSpeedModelTordeux2016`, `CollisionFreeSpeedModelV2` →
   `CollisionFreeSpeedModel`, `CollisionFreeSpeedModelV3` →
   `MotivationCollisionFreeSpeedModel`.
5. **Scenario files.** One self-contained JSON per scenario, converted once from the 60 ZIPs;
   notebooks load them through `importlib.resources`.
6. **Outcomes.** `Outcome`: Pass, Fail, Scripted, Pending, Not supported, Error. Per row, in
   precedence order: Error (notebook crashed, or no record) > declared Not supported >
   declared Pending > Fail (a check not passed) > Scripted (all checks passed, one with
   `scripted=`) > Pass. "Not run" is only a display state of report builds without results.
7. **Recording API.** `check(row, *, passed, quantity, measured, lower, upper, unit, n, seed,
   premovement_seed, model, scenario_file, rule, scripted, note)`, `pending(row, reason)`,
   `not_supported(row, reason)`, `outcome(row)`, `expected_outcomes()`. Records go to the file
   named by `JUPEDSIM_VV_RESULTS` when the runner sets it. Each notebook ends by printing its
   outcome. *On the PR:* the notebooks no longer print the expected outcome.
8. **Expected outcomes.** `_expected.py`: slug → `Outcome`, generated once from the published
   2026-11-19 report. Outcome only; changed by maintainers only.
9. **Runner and CLI.** `--standard`, `--notebook`, `--jobs`, `--timeout`, `--out`,
   `--source-sha`, `--version`, `--merge`, `--compare`. Each notebook runs in a fresh kernel;
   output `results.json`, executed notebooks (machine paths stripped) and `manifest.json`.
   *On the PR:* `run` and `--merge` no longer compare and `results.json` carries no expected
   outcome; exit 0 ok (Error rows included), 2 runner failure. `--compare DIR` compares
   `DIR/results.json` with the expected outcomes: `MISMATCH <slug>: expected <E>, actual <A>`
   per mismatch, a table of every row (mismatches first), the Error rows' errors and a
   summary line; in GitHub Actions also one warning annotation listing every mismatch and the same
   report in the step summary. It exits 0 also with mismatches (2 when it cannot read the
   results). `--skip-comparison-with-expected` is gone.
10. **Comparison.** *Since the nightly (follow-up to the PR):* the comparison
    with the expected outcomes is an internal regression check, not part of the report. In
    `nightly.yml` the job `vv-compare` runs after the `vv-run` matrix, in parallel to the
    build; it merges the four runs, runs `--compare` and never fails, so the build and the
    publish, which help to find out why a row changed, never depend on it. PR previews and
    `vv.yml` do not compare.
11. **Porting rule.** Where test and notebook differed (34 rows), the notebook now implements
    the test's check; its other analyses and figures stay as long as they record nothing.
12. **New notebooks.** 17 rows with a test but no notebook were written from the test; 5 rows
    with neither are description-only and record Not supported. Rows whose source status is
    not-supported keep their runnable code as unrecorded analysis; test-local rows record
    with `scripted=`.
13. **Dependencies.** Extra `jupedsim[vv]`: pandas, pedpy, matplotlib, scipy, joblib, nbclient,
    nbformat, ipykernel. The recording API needs none of them.
14. **Report project.** Pages converted once from `definitions.json`; the extension reads
    `results.json` and renders each row's outcome, records and figures, the per-standard
    tables and the summary. *On the PR:* the report shows only the current results: no
    expected outcome, mismatch marker or mismatch count. Executed notebooks are rendered
    without execution. *On the PR:* every row page offers its notebook for download, the
    executed one where the build has results, else the shipped one (not executed).
15. **Website tooling and CI.** `build-website --target vv [--vv-results DIR]`, `publish vv`,
    `tag vv`, `vv/stable`, `vv/versions.json`, `/vv/` redirect, generalised from the docs
    code; CMake `website-vv` and `website-vv-fast`; `vv.yml` on a release. *On the PR:* the
    www landing page has a V+V section next to Docs; PR previews carry the report. *Since the
    nightly:* PR previews and pushes build the report without results (fast mode): running
    all notebooks for every PR took too long. `nightly.yml` runs all notebooks on master every
    night (skipped Monday–Saturday when master is unchanged) and publishes the whole website
    to testing.jupedsim.org.
16. **Smoke test.** `pythontests` runs three cheap notebooks and compares their outcomes.
17. **Packaging.** Notebooks and JSON files ship in the wheel: 164 files, 2.03 MB uncompressed,
    0.49 MB compressed (≈ 11 % of the wheel).
18. **License and style.** All ported code relicensed to LGPL-3.0-or-later with the
    contributors' consent; ruff and Google docstrings as in the rest of jupedsim.
19. **Fail is published.** *On the PR:* only runner failures fail a run; Fail and Error rows
    are published like any other outcome (`vv.yml` included).
20. **Port check.** A full run after porting compared every row's outcome with the expected
    one and traced each mismatch to its cause.

## Non-goals

- Changing `jupedsim-web-community` or `jupedsim-scenarios`.
- Resolving test/notebook differences beyond Decision 11 (the notebook author addresses them).
- Making the comparison pass, or changing the expected outcomes.
- ZIP or directory scenario inputs, SQLite, a public scenarios API.
- The pytest V+V tests that map to no row (IMO single agent, room evacuation, behaviour,
  desired-speed regression): dropped for now.

## Risks and how they were checked

1. **Outcome drift through the port**: each reviewer compared the ported `check(...)` calls
   with the pytest test; the port check traced all 13 mismatches to source status changes.
2. **Model mapping**: one mapping (`MODEL_CLASSES`) used by the runner, the builders and the
   notebooks that build models directly.
3. **Direct steering semantics**: waiting, checkpoint and zone speed logic unit-tested against
   the 1.4 behaviour.
4. **Outcome logic**: precedence, Error on missing records and `--compare` unit-tested;
   runner and `outcome()` share one implementation.
5. **Expected outcomes untouched**: `_expected.py` equals the published outcomes at every
   commit.
6. **Nothing public leaks**: a subprocess test checks that `import jupedsim` loads no V+V
   module or dependency.
7. **Tooling generalisation**: every pre-existing website tooling test passes unchanged.
8. **Shipping**: wheel contents and sizes checked (Decision 17).
9. **Path stripping**: no build-machine path in the executed notebooks or the report
   (`theme/check.sh`).

## Tasks

| Task | What it did | Final commit |
|------|-------------|--------------|
| 1 Vendor the runner | `jupedsim-scenarios` `d922baa` copied into `jupedsim.internal.scenarios`, relicensed, ZIP/directory loading and pip installer removed, `[vv]` extra | `c394750d2` |
| 2 V+V data | package skeleton, `_expected.py`, `coverage.json`, 60 converted scenario JSONs | `5ae936f08` |
| 3 Runner core | port to the current API: model mapping, `steer_to` steering, geometry, zones and waiting, HDF5 output; `slow` test marker | `25164bd34` |
| 4 Runner rest | results and pedpy adapter, sweeps, population; trim of unused code; reproducible flow spawning | `d0020f007` |
| 5 API and runner | recording API, outcome logic, runner and CLI with merge and comparison | `a23337058` |
| 6 Internal helpers | V+V helpers, scenario builders, premovement, movement disability, exit steering | `bf6d4ef52` |
| 7 RiMEA notebooks | 19 notebooks; 18 Pass, 1 Scripted | `e1460e988` |
| 8 NIST notebooks | 18 notebooks; 11 Pass, 2 Fail, 1 Scripted, 4 Not supported | `f3d7855b8` |
| 9 ISO notebooks | 21 notebooks; 14 Pass, 1 Fail, 1 Scripted, 5 Not supported | `d8ae8e6d8` |
| 10 IMO notebooks | 12 notebooks, all new from the tests; 11 Pass, 1 Scripted | `be57d12bd` |
| 11 Port check | full merged run, outcome comparison with cause per mismatch; smoke test | `35fa4c217` |
| 12 Report project | `jupedsim.org/vv/` with its extension, 75 pages, strict builds with and without results | `8f3f27c14` |
| 13 Website tooling | target `vv`, `publish vv`, `tag vv`, search index, CMake targets, `check.sh` | `8820b702a` |
| 14 CI | `vv.yml`, action target `vv`, report in documentation CI, V+V navigation link | `1929d3c4b` |
| 15 Final verification | whole-branch build, tests, lint, full report; handover | `bf6cf3cab` |

Each task ended with a review (Critical / Important / Minor findings); every Critical and
Important finding was fixed, except the final review's note that measured values were never
compared with a 1.4 run, which remains open. Deferred minor findings are in
`VV-REVIEW-FINDINGS.md`.

### After the plan, on the PR

| Commit | Change |
|--------|--------|
| `57769d190` | `VV-REVIEW-FINDINGS.md`: every unfixed review finding with its current state |
| `7b88a787e` | merge of `upstream/master` (7 commits, no conflicts; all tests and the slow tests pass) |
| `3798cd737` | PR previews carry the report; V+V section on the landing page; previews rebase `vv/versions.json` |
| `d385dff87` | all notebooks ran on each PR push and the preview showed the results (until the nightly moved the run to master, Decision 15); notebook downloads on every row page |

## Open items

The decisions still open before 2.0, in short (details and the full list in
`VV-REVIEW-FINDINGS.md`):

1. The 13 outcome mismatches: update the expected outcomes or the notebooks; imo-7 went
   from Pass to Scripted. `vv-compare` lists them in every nightly run.
2. Measured values: decide whether a jupedsim 1.4.2 reference run should compare them row by
   row.
3. The recorded model name `CollisionFreeSpeedModel` is the 1.4 name of what now runs as
   `CollisionFreeSpeedModelTordeux2016`.
4. The test/notebook differences list goes to the notebook author.
5. 70 slow tests are deselected by default and run in no CI job.
