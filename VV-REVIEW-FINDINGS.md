# Unfixed review findings of the integrate-vv plan

This file lists every review finding of the "integrate-vv" plan that was not fixed: the
findings the per-task fix sessions (Tasks 1–14) deferred as `deferred-minor`, and the findings
of the final whole-branch review (Task 15) that are still unresolved. Deferred findings that a
later task resolved are listed briefly at the end.

- Branch `integrate-scenarios`, plan base `e85b2c957`, HEAD `bf6cf3cab` (the state checked
  here, 2026-12-03).
- Sources, all in the plan folder `/data/jps/integrate-vv/`: the reviews `reviews/task-1.md` …
  `reviews/task-15.md`, the `fixed` and `deferred-minor` lines of `progress.log`, and the
  handover `/data/jps/worktrees/integrate-scenarios-build/vv-port/HANDOVER.md` (sections
  "Open items for the user" and "Deferred minor findings"). "Decision N" and "Risk N" refer to
  `/data/jps/integrate-vv/design.md`; "open item N" refers to the HANDOVER's numbered list.
- `$BD` is the build dir `worktrees/integrate-scenarios-build`; `vv-run/website` there holds
  the Task 15 full V+V run, `website/vv/v2.0.0` the report rendered from it.
- Line numbers are as of HEAD. In notebooks they are lines of the `.ipynb` file. `NB` stands
  for `python_modules/jupedsim/jupedsim/validation_verification/notebooks`.

**Completeness.** All Critical and Important findings of Tasks 1–14 were fixed (Task 4 I1,
Task 5 I1/I2, Task 6 I1, Task 7 I1, Task 12 I1, Task 13 I1, per their `fixed` lines; no review
had a Critical finding). Task 15 I1 was only documented in the HANDOVER (open item 9) and is
listed below. Every numbered finding of every review appears either in its task's `fixed` line
or in a `deferred-minor` line: no finding was silently dropped. The 36 `deferred-minor` lines
plus Task 15 I1 map to 23 open entries (some merged) and 7 resolved ones.

## Summary

| ID | Title | Area | State | Who decides |
|----|-------|------|-------|-------------|
| [T3-M1/M2/M3](#t3-m1--t3-m2--t3-m3-slow-tests-are-never-run-and-assert-little) | Slow tests never run; weak smoke assertions | Tests | open | user |
| [T3-M8](#t3-m8-per-tick-checkpoint-speed-update-costs-a-third-to-two-thirds-of-the-run-time) | Per-tick checkpoint speed update cost | Scenario runner | open | later work |
| [T2-M3](#t2-m3-coveragejson-carries-source-repository-wording) | `coverage.json` source-repo wording | V+V package | open | later work |
| [T2-M4](#t2-m4-api-reference-shows-the-private-module-in-a-return-type) | API reference shows `_outcome.Outcome` | V+V package | open | later work |
| [T5-M5](#t5-m5-non-finite-values-are-written-as-nan--infinity) | NaN/Infinity written to `results.json` | V+V runner | open | user |
| [T5-M9](#t5-m9-the-kernel-is-the-python3-kernelspec-not-the-runners-interpreter) | Kernel is the `python3` kernelspec | V+V runner | open | later work |
| [T5-M12](#t5-m12-path-scrubbing-assumes--as-separator) | Path scrubbing assumes `/` | V+V runner | open | later work |
| [T15-M9](#t15-m9-ipkernelapp-tcp-warning-on-every-kernel-start) | IPKernelApp TCP warning per kernel start | V+V runner | open | later work |
| [T15-I1](#t15-i1-measured-values-were-never-compared-with-jupedsim-14) | Measured values never compared with 1.4 | V+V results | open | user |
| [T9-M2/T10-M6/T12-M1](#t9-m2--t10-m6--t12-m1-recorded-model-name-is-the-14-config-name) | Recorded model name is the 1.4 name | Notebooks + report | open | user |
| [T7-M3](#t7-m3-worker-logging-and-fixed-worker-counts) | Worker logging, fixed worker counts | Notebooks | open | later work |
| [T7-M6/T8-M6/T9-M6/T10-M5](#t7-m6--t8-m6--t9-m6--t10-m5-duplicated-house-style-cell-and-draw_layout) | Duplicated house-style cell, `draw_layout` | Notebooks | open | later work |
| [T9-M4](#t9-m4-iso-15--iso-16-unrecorded-analyses-take-45--of-the-iso-run-time) | iso-15/iso-16 analyses dominate ISO run time | Notebooks | open | notebook author |
| [T12-M7/T15-M4](#t12-m7--t15-m4-report-page-texts-name-things-a-jupedsim-reader-cannot-find) | Report page texts name unreachable things | Report project | open | user |
| [T15-M6](#t15-m6-report-index-names-the-runner-without-the-extra-and---out) | Index page runner command incomplete | Report project | open | user |
| [T15-M8](#t15-m8-full-report-paging-goes-row--notebook--row) | Paging row → notebook → row | Report project | open | user |
| [T13-M6](#t13-m6-previewsrebase_links-rewrites-only-docsversionsjson) | `rebase_links` ignores `vv/` | Website tooling | open | later work |
| [T13-M7](#t13-m7-executed-notebook-pages-dominate-the-search-index) | Notebook pages dominate search index | Website tooling | open | user |
| [T15-M7](#t15-m7-website-vv-passes-no---source-sha) | `website-vv` passes no `--source-sha` | CMake | open | user |
| [T14-M2](#t14-m2-vvstable-is-a-dead-link-until-the-first-vvyml-publish) | Dead `/vv/stable/` link before first publish | CI workflows | open | user |
| [T14-M3](#t14-m3-fast-report-built-in-a-separate-job-pr-previews-lack-it) | Fast report in separate job; previews lack it | CI workflows | open | later work |
| [T14-M5](#t14-m5-vvyml-notebook-jobs-cannot-run-before-the-20-release) | `vv.yml` cannot run before 2.0 | CI workflows | open | user |
| [T14-M6](#t14-m6-concurrency-only-on-the-publish-job) | Concurrency only on `publish` | CI workflows | open | later work |
| T1-M3, T3-M4, T3-M5, T3-M6, T3-M7, T4-M1, T11-M4 | see [Resolved deferred findings](#resolved-deferred-findings) | various | resolved | — |

Counts: 23 open, 0 partly resolved, 7 resolved, 0 silently dropped.

---

## Scenario runner (`jupedsim/internal/scenarios`)

### T3-M8: per-tick checkpoint speed update costs a third to two thirds of the run time

- **Origin:** `reviews/task-3.md` Minor 8 (review range `5ae936f08..25164bd34`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/internal/scenarios/runner.py:2070-2093`
  (`_advance_direct_steering`, calls `update_checkpoint_speed` for every agent each tick),
  `:2149` (second call for path agents in state `done`), called from `step()` at `:2466` and
  `:2472`; `python_modules/jupedsim/jupedsim/internal/scenarios/direct_steering_runtime.py:160-220`
  (`update_checkpoint_speed`) and `:82-115` (`is_inside_polygon` / `body_intersects_polygon`,
  each builds a shapely `Point`). The review's lines (`runner.py:2151-2175`, `:2242-2252`,
  `direct_steering_runtime.py:99-117`, `:178-246`) moved with the Task 4 changes.
- **Problem:** `update_checkpoint_speed` runs up to twice per agent and tick and walks all stage
  and zone configs even when no stage or zone has a speed factor ≠ 1, which is the case in 53
  of the 60 packaged scenario files. The exit check builds a shapely `Point` per agent and
  tick. Measured without a profiler, the Python per-tick helpers take 64 % of the wall time in
  `rimea-09-large-public`, 58 % in `rimea-11-choice-escape` and 36 % in
  `rimea-15-large-crowd-corner-2` (about 16 µs per agent and tick).
- **Why it matters:** these are the files that make full V+V runs and the slow test run long.
- **Suggested fix:** decide once per run whether any speed factor differs from 1 and skip the
  speed update otherwise. Behaviour-neutral; the 1.4-reference test
  (`tests/test_scenarios_steering.py::test_update_checkpoint_speed_matches_1_4`) already covers
  the helper.
- **Why deferred:** performance only, behaviour-neutral; left "for the user/later task".
- **State: open.** No such shortcut exists at HEAD; both call sites run unconditionally.

---

## V+V package, runner and results (`jupedsim/validation_verification`)

### T2-M3: `coverage.json` carries source-repository wording

- **Origin:** `reviews/task-2.md` Minor 3 (range `c394750d2..380bef743`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/validation_verification/coverage.json:8,
  117, 282, 447` (`"verification": "pytest"` for each standard); notes with source-repo wording
  at lines 42, 205, 247, 332, 386, 412, 421, 438, 505, 523, 540 (lines unchanged since Task 2).
- **Problem:** text that is true only in `jupedsim-web-community` ships in the wheel: every
  standard says `"verification": "pytest"`, although Decision 2 makes the notebooks the only
  implementation; notes say "Not run (pytest marker run=False)", "the test forces …",
  "printed by the test", "Scenario built by standards/utils/movement_disability.py",
  "jupedsim-scenarios 0.7.3", "maintainer decision D12". The brief asked for the content
  unchanged, so the task was correct as specified.
- **Why it matters:** readers of the file (or of a report rendering it) are pointed at tests,
  paths and a package that do not exist in jupedsim.
- **Suggested fix:** revise `verification` and the notes once the notebooks exist; do it before
  the report renders `note` or `verification`.
- **Why deferred:** to be revised when the notebooks landed (Tasks 7–10) or before Task 12
  renders those fields; neither happened.
- **State: open.** The file is unchanged. The impact is smaller than feared: the report
  extension reads only slug, standard, id and name from it (`jupedsim.org/vv/_ext/vv_report.py:38`),
  and the rendered report in `$BD/website/vv/v2.0.0` contains none of these notes. The text
  still ships in the package and is read by `_outcome.load_coverage()`.

### T2-M4: API reference shows the private module in a return type

- **Origin:** `reviews/task-2.md` Minor 4 (range `c394750d2..380bef743`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/validation_verification/__init__.py:26`
  (`def expected_outcomes() -> dict[str, Outcome]`, `Outcome` imported from `_outcome`).
- **Problem:** the generated API page renders the return type as
  `dict[str, _outcome.Outcome]`, exposing the private module name.
- **Why it matters:** cosmetic; the page is otherwise correct.
- **Suggested fix:** optional; revisit when the API page is filled (Task 4).
- **Why deferred:** "revisit with Task 4's API page"; not revisited.
- **State: open.** Confirmed in the docs build of 2026-12-03:
  `$BD/website/docs/v2.0.0/api/jupedsim/validation_verification/index.html` still shows
  `dict[str, _outcome.Outcome]` and links `_outcome.html#Outcome`.

### T5-M5: non-finite values are written as `NaN` / `Infinity`

- **Origin:** `reviews/task-5.md` Minor 5 (range `d0020f007..92bdd0c46`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/validation_verification/_records.py:54`
  (`json.dumps(record, allow_nan=True)`), `_runner.py:475-478` (`_write_json`, default
  `allow_nan`).
- **Problem:** a record with `measured=float('nan')` or `upper=math.inf` is written as the
  tokens `NaN` / `Infinity` into the records file and `results.json`. That is not JSON for any
  consumer other than Python's `json` (jq, JavaScript). Failing checks produce such values:
  the Task 9 and Task 10 reviews saw `NaN` in `measured` of mutated iso, imo-5, imo-11 and
  imo-12 runs.
- **Why it matters:** `results.json` is the published data of the report run; other tools
  cannot read it once any check fails with a non-finite value. The report extension itself
  copes (prints `nan` / `inf`, Task 12 review).
- **Suggested fix:** map non-finite values to strings or `null` when recording, or convert and
  write with `allow_nan=False`.
- **Why deferred:** a schema change "for Task 12 to decide"; Task 12 did not change it.
- **State: open.** The current `vv-run/website/results.json` holds no `NaN`/`Infinity` value
  (all rows pass or fail with finite values), so the problem is latent.

### T5-M9: the kernel is the `python3` kernelspec, not the runner's interpreter

- **Origin:** `reviews/task-5.md` Minor 9 (range `d0020f007..92bdd0c46`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/validation_verification/_runner.py:298`
  (`kernel_name="python3"`), module docstring `:5`.
- **Problem:** notebooks run in whatever the kernelspec `python3` resolves to. Inside a venv
  the venv's own spec wins, but with `JUPYTER_PATH` set (the reviewer ran a notebook through a
  substitute launcher this way) or outside a venv with a user-installed `python3` spec, the
  notebooks run in another interpreter while `provenance.jupedsim_version` and the path roots
  describe the runner's.
- **Why it matters:** the published provenance can name a jupedsim version that did not run
  the notebooks.
- **Suggested fix:** start the kernel with `sys.executable` (kernel spec from
  `ipykernel.kernelspec.get_kernel_dict()`), or record the kernel's `jupedsim.__version__` and
  fail with exit 2 when it differs.
- **Why deferred:** the log says "not reproducible inside the shared venv".
- **State: open.**

### T5-M12: path scrubbing assumes `/` as separator

- **Origin:** `reviews/task-5.md` Minor 12 (range `d0020f007..92bdd0c46`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/validation_verification/_runner.py:53-59`
  (`_START`, `_HOME`, `_TEMP`, `_LEAK`) and `:80-92` (root patterns); test
  `python_modules/jupedsim/tests/test_vv_runner.py:173` (`test_executed_copies_are_stripped`,
  fixture at `:28-29`).
- **Problem:** all patterns assume `/`. Fed Windows-style paths (simulated with strings), the
  scrubber returns `file .\scratch.txt` for a file in the scratch dir and neither strips nor
  reports `C:\Users\<name>\…`.
- **Why it matters:** nothing today (CI `pythontests` and the V+V workflow run on Linux only),
  but `test_executed_copies_are_stripped` presumably fails for a developer running
  `ninja tests` on Windows, and a Windows run could publish user paths.
- **Suggested fix:** handle `\`, or skip the runner tests on Windows with a stated reason.
- **Why deferred:** CI and the V+V workflow are Linux only.
- **State: open.** No Windows handling or skip exists in the runner or its tests. Not run on
  Windows (no machine available), so the test failure is still unconfirmed.

### T15-M9: IPKernelApp TCP warning on every kernel start

- **Origin:** `reviews/task-15.md` Minor 9 (range `e85b2c957..e13b94eee`).
- **Files (HEAD):** `python_modules/jupedsim/jupedsim/validation_verification/_runner.py:282-320`
  (`_execute_notebook`; kernels start with jupyter_client's default TCP transport).
- **Problem:** every kernel start prints `[IPKernelApp] WARNING | Kernel is running over TCP
  without encryption…` (ipykernel 7.4) to the runner's stderr: 70 times per full run (in the
  `website-vv` output and CI logs) and in the pytest output of the smoke test. Nothing reaches
  the executed notebooks.
- **Why it matters:** the noise hides real warnings.
- **Suggested fix:** filter that line, or start kernels over IPC on POSIX.
- **Why deferred:** "fine to defer" per the review; listed in the HANDOVER deferred table.
- **State: open.** Confirmed: the Task 15 run log (`/tmp/vv-15-vv.log`) and the review's run
  log each contain the warning 70 times.

### T15-I1: measured values were never compared with jupedsim 1.4

- **Origin:** `reviews/task-15.md` Important 1 (range `e85b2c957..e13b94eee`); HANDOVER open
  item 9. The fix session addressed it only by documenting it in the HANDOVER.
- **Files:** no repository file; the data are `$BD/vv-run/website/results.json`,
  `$BD/vv-port/port-check.md:24`, `$BD/vv-port/port-notes.md` (sections `nist-2-8`, `iso-6`,
  `iso-14`, `imo-11`).
- **Problem:** the port check compared outcomes only ("Measured values of matching rows were
  not compared with the published report"). Several measured values are known to have moved
  (seed 42):
  - nist-2-8 and iso-6 (same scenarios): last room-2 entry at counter-flow 0 / 10 was
    46.6 / 70.0 s under jupedsim 1.4, now 50.6 / 95.0 s (+36 % at 10); at counter-flow 50,
    5 instead of 1 room-1 occupants pass. The 200 s budget still holds both finite levels,
    with the margin halved.
  - rimea-9: locked (2-exit) run 119.55 → 129.55 s.
  - iso-14: Group 1 arrival spread ~4.5 s → 6.5 s (bound ≤ 10 s).
  - imo-11: densities room exit / corridor / stair base 2.67 / 1.68 / 2.12 persons/m² now,
    against 2.72 / 1.66 / 2.02 quoted from 1.4, while imo-7 and imo-12 reproduce theirs.
  - The Task 7 review also lists smaller shifts (rimea-7 88.49 → 87.79 s, rimea-8 at v0
    1.0/1.25/1.5/2.0: 77.45/72.50/67.85/58.15 → 79.4/75.8/69.7/60.4 s, rimea-12b, -12d, -15).

  For rimea-9, nist-2-8 and iso-6 the record has no numeric bounds, so the outcome stays Pass
  whatever the value. No jupedsim 1.4 environment was available, so effects of the engine
  (Tordeux2016 vs the 1.4 `CollisionFreeSpeedModel`), of `steer_to` paths vs the 1.4 waypoints
  and of the `jps.distribute_*` sampler were not separated (Task 3 review, "Not assessed").
- **Why it matters:** the plan's goal is that every V+V result of the 1.4 era still holds for
  2.0; equal outcomes do not show equal results.
- **Suggested fix (review):** an open item in the HANDOVER (done) and a user decision whether a
  jupedsim 1.4.2 reference run of the ported checks, with a value-level comparison against the
  published report, is wanted before the skip flag is removed (open item 3).
- **State: open.** Documented only; no comparison was made.

---

## Notebooks (`jupedsim/validation_verification/notebooks`)

### T9-M2 / T10-M6 / T12-M1: recorded model name is the 1.4 config name

- **Origins:** `reviews/task-9.md` Minor 2 (range `f3d7855b8..e1a4b171e`),
  `reviews/task-10.md` Minor 6 (range `d8ae8e6d8..16b1706de`), `reviews/task-12.md` Minor 1
  (range `35fa4c217..8479de889`). HANDOVER open item 4.
- **Files (HEAD):** 61 notebooks contain `CollisionFreeSpeedModel`; 52 `vv.check` calls pass the
  literal `model="CollisionFreeSpeedModel"` (e.g. `NB/rimea/rimea-1.ipynb:431,461`,
  `NB/nist/nist-2-1.ipynb:590`, `NB/iso/iso-2.ipynb:493`), the IMO notebooks pass a `MODEL`
  constant (e.g. `NB/imo/imo-1.ipynb:77`, used at `:292`, `:320`). The report prints the field
  verbatim: `jupedsim.org/vv/_ext/vv_report.py:568-569`.
- **Problem:** the records carry the 1.4 config name; the runs use
  `CollisionFreeSpeedModelTordeux2016` through `MODEL_CLASSES` (Decision 4). In the 2.0 API
  `jupedsim.CollisionFreeSpeedModel` is a different model (the former V2 with new defaults).
  In `vv-run/website/results.json` 76 records say `CollisionFreeSpeedModel` (RiMEA 22,
  NIST 19, ISO 19, IMO 17 records carrying a model) and 1 says `WarpDriverModel`.
- **Why it matters:** the report (Decision 14) shows the record's model, so a reader of the
  2.0 report would take the results as a verification of a class that was not run.
- **Suggested fix:** one decision for all standards: record the current class name in all
  notebooks, or let the report map the 1.4 name to the class that ran.
- **Why deferred:** a user decision across all standards; must be settled before the first
  publication.
- **State: open.**

### T7-M3: worker logging and fixed worker counts

- **Origin:** `reviews/task-7.md` Minor 3 (range `bf6d4ef52..1852c1f6f`).
- **Files (HEAD):** `NB/rimea/rimea-12a.ipynb:202` (`Parallel(n_jobs=len(A_VALUES))`, 11
  workers) and `:208` (`n_jobs=8`), `NB/rimea/rimea-13.ipynb:168` (`n_jobs=2`),
  `NB/rimea/rimea-16.ipynb:224`, `:452`, `:466` (one worker per case), `NB/rimea/rimea-4.ipynb:371`
  (4 workers); also `workers=4` sweeps in `NB/iso/iso-15.ipynb`, `NB/iso/iso-16.ipynb`,
  `NB/nist/nist-3-2.ipynb:118`, `NB/nist/nist-3-3.ipynb:119`. Review lines 201/207 of rimea-12a
  moved by one.
- **Problem:** the joblib workers log the scenario runner's `INFO - …` lines to the runner's
  stderr (699 lines in one RiMEA pass, between the `[n/19]` progress lines), and in rimea-12a
  some of them land in the notebook output in an order that differs between runs. The worker
  counts are fixed and multiply with the runner's `--jobs`; nothing caps them with
  `os.cpu_count()`, so small machines are oversubscribed.
- **Why it matters:** noisy logs, non-reproducible notebook output, and on small CI runners a
  risk of timeouts (a timeout is an Error row that fails the run, Decision 19).
- **Suggested fix:** silence the scenario logging inside the worker functions (rimea-16's
  `run_loop` already redirects stdout); cap worker counts with `os.cpu_count()`.
- **Why deferred:** touches runtime behaviour of several notebooks; left for Task 14's CI
  `--jobs` choice. Task 14 instead raised the per-notebook timeout to 7200 s in `vv.yml`
  (Task 14 M4), which mitigates the timeout risk but not the cause.
- **State: open.** The Task 15 run log (`/tmp/vv-15-vv.log`) still has 699 `INFO - ` lines.
  Related, found while checking (not raised by any review for RiMEA): the executed RiMEA
  notebooks in `$BD/vv-run/website/notebooks/rimea/` still carry stderr output that the
  Task 8 M5 and Task 10 M2 fixes removed from NIST and IMO (and ISO never had): `INFO` lines in
  9 notebooks (rimea-6, -7, -10, -12a 99 lines, -12b, -12c, -12d, -13 600 lines, -14) and a
  `findfont: Failed to find font weight semibold` warning in 8 (rimea-1, -2, -3, -6, -9, -10,
  -11, -15, from `fontweight="semibold"`). The executed NIST, ISO and IMO notebooks have no
  stderr output. Same fix as there: lower the `jupedsim.internal.scenarios` logger to WARNING
  in the run cell, use `"bold"`.

### T7-M6 / T8-M6 / T9-M6 / T10-M5: duplicated house-style cell and `draw_layout`

- **Origins:** `reviews/task-7.md` Minor 6, `reviews/task-8.md` Minor 6 (range
  `e1460e988..78b4a0273`), `reviews/task-9.md` Minor 6, `reviews/task-10.md` Minor 5.
- **Files (HEAD):** the 134-line "House style for the V&V figures" cell (defining `VV_RC`,
  `vv_polygon_patch`, `vv_draw_scenario`, `vv_agent_count`) is in 31 notebooks: RiMEA 11
  (rimea-1, -2, -3, -4, -5, -6, -7, -9, -10, -11, -15), NIST 11 (nist-1-1, -2-1,
  -2-2-stairs-up, -2-2-stairs-down, -2-3, -2-4, -2-8, -2-9, -3-1, -5-1, -5-2), ISO 9 (iso-2,
  -3, -4, -8, -9, -14, -15, -16, -17); it starts around line 81–109 of each file (e.g.
  `NB/rimea/rimea-1.ipynb:81`). The 44-line `draw_layout` function is repeated byte for byte in
  `NB/imo/imo-1.ipynb:113`, `imo-4.ipynb:116`, `imo-6.ipynb:112`, `imo-8.ipynb:153`,
  `imo-9.ipynb:156`.
- **Problem:** verbatim copies (inherited: 33 notebooks in the source repository carry the
  house-style cell). A change of figure style needs the same edit in every copy.
- **Why it matters:** maintenance; about 1,500 lines in RiMEA alone (Task 7 estimate).
- **Suggested fix:** move `VV_RC`, `vv_polygon_patch`, `vv_draw_scenario`, `vv_agent_count`
  and `draw_layout` into one internal plotting helper under
  `jupedsim/internal/validation_verification`.
- **Why deferred:** each notebook task left it to "a later task"; none was planned.
- **State: open.** No plotting helper exists in `jupedsim/internal`.

### T9-M4: iso-15 / iso-16 unrecorded analyses take ~45 % of the ISO run time

- **Origin:** `reviews/task-9.md` Minor 4 (range `f3d7855b8..e1a4b171e`).
- **Files (HEAD):** `NB/iso/iso-15.ipynb:413-414` (Scenario 1, seeds 1–8000),
  `:488` and `:519` (Scenario 2 "front" and "behind", each seeds 1–4000); `NB/iso/iso-16.ipynb:360-361`
  (seeds 1–8000). The recorded checks use seeds 1–40 (`iso-15.ipynb:559`) and 1–20
  (`iso-16.ipynb:429`).
- **Problem:** the analyses that record nothing run 16,000 (iso-15) and 8,000 (iso-16)
  simulations against 80 and 40 for the checks. In iso-15 the Scenario 2 front and behind
  statistics each run their own sweep over the same 4,000 seeds only to track a different
  agent. In the Task 9 review run they took iso-15 601 s + iso-16 273 s of 1889 s ISO notebook
  time; with the analysis seeds cut to 16 they ran in 12 s and 8 s. In the Task 15 run
  (`vv-run/website/manifest.json`) iso-15 took 603.8 s and iso-16 273.4 s.
- **Why it matters:** every publish reruns all notebooks; on a small CI runner iso-15 is among
  the notebooks closest to the timeout (Task 14 measured 1682 s pinned to 4 CPUs).
- **Suggested fix:** for the author; e.g. compute front and behind from one Scenario 2 sweep
  (saves about a quarter of iso-15).
- **Why deferred:** keeping the analyses follows Decision 11; left to the author / Task 14
  CI runtime work (Task 14 raised the timeout to 7200 s instead).
- **State: open.**

---

## Report Sphinx project (`jupedsim.org/vv`)

### T12-M7 / T15-M4: report page texts name things a jupedsim reader cannot find

- **Origins:** `reviews/task-12.md` Minor 7 (range `35fa4c217..8479de889`);
  `reviews/task-15.md` Minor 4 (range `e85b2c957..e13b94eee`, which completed the list; its fix
  was the completed list in the HANDOVER, the pages are unchanged). HANDOVER open item 5.
- **Files (HEAD), counted in `jupedsim.org/vv/**/*.md` without `_notebooks/`:**
  - `tests/vv/test_*.py`: 14 pages (all 12 IMO rows, `nist/nist-2-5.md`, `nist/nist-2-6.md`).
  - "decision D<n>" of the source repository: 19 pages with the word "decision" and 22 pages
    with a `D<n>` reference (imo-2 … imo-6, iso-3, -4, -6, -7, -11, -14 (D3), nist-2-8,
    -2-10, -5-2, rimea-1, -6, -9, -12a, -12b, -12c, -13, -16); numbers D3, D8, D9, D11–D17,
    D21–D23.
  - "(#165)", an issue of `jupedsim-web-community`: `index.md:5` and the four standard
    `index.md` pages.
  - Scenario ZIP names: `rimea/rimea-9.md`, `rimea/rimea-15.md`, `imo/imo-10.md:17`
    (`standards/rimea/scenario_files/Rimea-10.zip`).
  - `standards/utils/movement_disability.py`: `iso/iso-7.md:18`, `nist/nist-2-10.md:19`.
  - "jupedsim-scenarios" / "0.7.3": `iso/iso-9.md`, `nist/nist-2-10.md`, `nist/nist-4-1.md`,
    `nist/nist-5-2.md`.
  - "the suite" for the pytest suite that was not ported: 56 pages.
  - Found while checking, not named in any review or the HANDOVER: builder paths of the source
    repository in `iso/iso-12.md:20`, `iso/iso-13.md:20`, `iso/iso-17.md:20`,
    `rimea/rimea-13.md:19` (`standards/<std>/scenario_builders/…py`), and
    `rimea/rimea-16.md:20` (`standards/rimea/scenario_files/rimea16_percentile_reference.csv`;
    the CSV ships as `validation_verification/scenarios/rimea/rimea16_percentile_reference.csv`).
- **Problem:** the page texts were taken verbatim from `definitions.json` as the brief
  required; on jupedsim.org they point at files, packages, decisions and issues a reader
  cannot find, and the "#165" banner reads as a jupedsim issue.
- **Why it matters:** the report is the published face of V+V for 2.0.
- **Suggested fix:** reword the pages (current file names, "the notebook"/"the check" instead
  of "the test"/"the suite", drop or explain decision numbers, link the issue with its
  repository), or keep them deliberately.
- **Why deferred:** the user decides whether to reword.
- **State: open.** Some notebooks' title cells were reworded in Tasks 7–10 ("the test" →
  "the notebook", decision numbers dropped); the report pages were not.

### T15-M6: report index names the runner without the extra and `--out`

- **Origin:** `reviews/task-15.md` Minor 6 (range `e85b2c957..e13b94eee`). HANDOVER open item 5.
- **Files (HEAD):** `jupedsim.org/vv/index.md:3`.
- **Problem:** "run them with `python -m jupedsim.validation_verification`" names neither the
  extra nor the required option. The bare command ends with `error: the following arguments
  are required: --out`; with `--out` but without the extra it ends with the
  `pip install "jupedsim[vv]"` hint (exit 2; both checked by the reviewer).
- **Why it matters:** the published page is the only user-facing place that mentions the
  runner.
- **Suggested fix:** write `pip install "jupedsim[vv]"` and
  `python -m jupedsim.validation_verification --out DIR`.
- **Why deferred:** a repository change in a task whose fixes were limited to the HANDOVER;
  listed under open item 5.
- **State: open.**

### T15-M8: full-report paging goes row → notebook → row

- **Origin:** `reviews/task-15.md` Minor 8 (range `e85b2c957..e13b94eee`).
- **Files (HEAD):** `jupedsim.org/vv/_ext/vv_report.py:961-985` (`VVRowDirective.run`, the
  hidden toctree per row at `:971-979`).
- **Problem:** in a full build each executed notebook hangs below its row page, so the page
  order is row → its notebook → next row. On `nist/nist-2-9.html` "Previous" leads to
  `_notebooks/nist/nist-2-8.html` and "Next" to `_notebooks/nist/nist-2-9.html`, both titled
  like row pages. A fast build pages row → row.
- **Why it matters:** slightly confusing navigation in the published report.
- **Suggested fix:** accept, or label the notebook pages ("Executed notebook: …").
- **Why deferred:** listed in the HANDOVER deferred table.
- **State: open.** Confirmed in `$BD/website/vv/v2.0.0/nist/nist-2-9.html` (`book-pagenav-prev`
  → `../_notebooks/nist/nist-2-8.html`, `book-pagenav-next` → `../_notebooks/nist/nist-2-9.html`).

---

## Website tooling and CMake

### T13-M6: `previews.rebase_links` rewrites only `docs/versions.json`

- **Origin:** `reviews/task-13.md` Minor 6 (range `8f3f27c14..dc7b9acef`).
- **Files (HEAD):** `jupedsim.org/tools/jps_website_tooling/previews.py:149-175`
  (`rebase_links`; `:173` takes only `tree / "docs" / "versions.json"`).
- **Problem:** in a PR preview, `docs` URLs in `versions.json` get the preview prefix
  (`/pull-requests/42/docs/stable/`), `vv` URLs stay `/vv/stable/` (reproduced on a synthetic
  tree).
- **Why it matters:** once a preview contains the report, its version switcher leads to the
  live site.
- **Suggested fix:** loop over both kinds (with a test), or keep the report out of previews.
- **Why deferred:** belongs with putting the report into PR previews (Task 14), which Task 14
  did not do (see T14-M3).
- **State: open.** Latent while previews carry no report.

### T13-M7: executed-notebook pages dominate the search index

- **Origin:** `reviews/task-13.md` Minor 7 (range `8f3f27c14..dc7b9acef`); design-level
  (Decision 15, markup from Task 12).
- **Files (HEAD):** `jupedsim.org/theme/jupedsim_book/__init__.py:396-400` (`pagefind_index`
  is true for every page without `nosearch` meta) and `layout.html:40`
  (`data-pagefind-body`); the report sets no `nosearch` on `_notebooks/` pages.
- **Problem:** after publishing the real report next to www and docs, the index held 145
  `vv/stable` pages (70 of them executed notebooks) against 26 docs and 8 www pages.
- **Why it matters:** site search results will be mostly V+V pages.
- **Suggested fix:** leave `_notebooks/` pages out of the index (no `data-pagefind-body`), or
  check that the search UI's section filter separates them.
- **Why deferred:** design-level, for the user.
- **State: open.** All 70 notebook pages in `$BD/website/vv/v2.0.0/_notebooks/` carry
  `data-pagefind-body`.

### T15-M7: `website-vv` passes no `--source-sha`

- **Origin:** `reviews/task-15.md` Minor 7 (range `e85b2c957..e13b94eee`). HANDOVER open
  item 10.
- **Files (HEAD):** `CMakeLists.txt:327-337` (`website-vv`; the runner call at `:329-332`).
- **Problem:** the target passes `--version` but no `--source-sha`, so the provenance of a
  locally built report reads "Run with jupedsim 2.0.0 · Version v2.0.0 · Started …" without a
  commit (`provenance.source_sha` is `null` in `$BD/vv-run/website/results.json`). CI
  (`vv.yml`) passes it.
- **Why it matters:** the local report is what the user looks at before the first CI publish.
- **Suggested fix:** pass `git rev-parse HEAD` when the source is a git checkout, or leave as
  is and say so.
- **Why deferred:** left as is and stated in the HANDOVER.
- **State: open.**

---

## CI workflows (`.github/`)

### T14-M2: `/vv/stable/` is a dead link until the first `vv.yml` publish

- **Origin:** `reviews/task-14.md` Minor 2 (range `8820b702a..b8ef3aabf`). HANDOVER open item 6.
- **Files (HEAD):** `jupedsim.org/www/conf.py:86`, `jupedsim.org/docs/conf.py:234` (nav item
  `{"title": "V+V", "url": "/vv/stable/"}`); `.github/workflows/vv.yml:21` (`PAGES_BRANCH:
  gh-pages-new`).
- **Problem:** nothing exists at `/vv/stable/` until `vv.yml` has published once, and
  `resolve` allows that only when a `v2.x.y` tag is reachable. On the public site the top-bar
  link on every page is dead between the release-day switch of `PAGES_BRANCH` and the end of
  the first successful `vv.yml` run (about an hour; open-ended if it fails). The docs link has
  a pre-2.0 fallback; the report link has none.
- **Why it matters:** every page carries the link on the day with the most visitors.
- **Suggested fix:** no code change if the order is known: publish the report before
  switching `PAGES_BRANCH`, or put a placeholder `vv/stable/` on the Pages branch by hand.
- **Why deferred:** recorded for the handover.
- **State: open.** No local Pages ref (`gh-pages`, `gh-pages-new`, their remotes as last
  fetched) has a `vv/` directory; the remote state was not fetched.

### T14-M3: fast report built in a separate job; PR previews lack it

- **Origin:** `reviews/task-14.md` Minor 3 (range `8820b702a..b8ef3aabf`).
- **Files (HEAD):** `.github/workflows/build-documentation.yml:41-59` (job `report`, artifact
  `website-vv`), `.github/actions/build-website/action.yml:55-58` (installs `".[vv]"` unless
  `jupedsim-installed` is `"true"`, which the `report` job does not set),
  `.github/workflows/deploy-previews.yml:131-132` (comment).
- **Problem:** (a) the fast report is uploaded as `website-vv`, which nothing consumes, so the
  PR preview has no report: `[V+V]` (rebased to `/pull-requests/<N>/vv/stable/`) is a dead link
  on every preview page, and a PR that edits `jupedsim.org/vv/` cannot be previewed. The
  comment in `deploy-previews.yml` still names `[DOCS V1]` as the only link that 404s.
  (b) The job runs `pip install ".[vv]"`, compiling jupedsim a second time on every PR push,
  push to master/`rls-*` and weekly run, to render pages on which every row says "Not run";
  the fast report needs only `import jupedsim.validation_verification` and Sphinx.
- **Why it matters:** no preview for report changes; a second full build per CI run.
- **Suggested fix:** build the fast report into the same tree in the `build` job (e.g. an
  action input that adds it to `target: all`), which fixes both; at least extend the comment
  in `deploy-previews.yml`.
- **Why deferred:** restructuring the action and previews was out of scope.
- **State: open.** Neither the restructuring nor the comment change was made.

### T14-M5: `vv.yml` notebook jobs cannot run before the 2.0 release

- **Origin:** `reviews/task-14.md` Minor 5 (range `8820b702a..b8ef3aabf`). HANDOVER open item 7.
- **Files (HEAD):** `.github/workflows/vv.yml:3-9` (triggers `release` and
  `workflow_dispatch`), `:24-50` (`resolve`).
- **Problem:** `workflow_dispatch` goes through the same `resolve`, which refuses every ref
  without a reachable `v2.x.y` tag. The first execution of `run`/`report` on a hosted runner is
  therefore the 2.0.0 release event itself; `pip install ".[vv]"` on the runner, kernel start
  and the path-leak check with runner paths have only been exercised locally.
- **Why it matters:** a failure means no report on release day and debugging under time
  pressure. Recovery exists (commit the fix on `rls-2.0`, dispatch with `commits_since` > 0).
- **Suggested fix:** a dispatch input (e.g. `publish: false`) that runs `run` and `report` for
  any ref with a placeholder version and skips `publish`; otherwise name the risk in the
  handover (done).
- **Why deferred:** named in the HANDOVER; a dry-run input "could be added later".
- **State: open.**

### T14-M6: concurrency only on the `publish` job

- **Origin:** `reviews/task-14.md` Minor 6 (range `8820b702a..b8ef3aabf`).
- **Files (HEAD):** `.github/workflows/vv.yml:52-56` (`run`, no concurrency),
  `:160-162` (`publish`: `group: pages-vv`, `cancel-in-progress: false`).
- **Problem:** as in `docs.yml`, only `publish` is serialised, but the phase before it now
  takes about an hour. Two runs for the same version (the release event and a dispatch after a
  fix, or a re-run of a failed leg) publish in the order they finish, so the older source
  commit can replace the newer report (`vv/<version>/` is replaced with `rsync --delete`; the
  page's provenance then shows the older sha).
- **Why it matters:** rare but silent.
- **Suggested fix:** job-level concurrency on `run` keyed by the resolved version, e.g.
  `group: vv-run-${{ needs.resolve.outputs.version }}-${{ matrix.standard }}` with
  `cancel-in-progress: true`.
- **Why deferred:** rare; "consider job-level concurrency on run".
- **State: open.**

---

## Tests

### T3-M1 / T3-M2 / T3-M3: slow tests are never run, and assert little

- **Origins:** `reviews/task-3.md` Minors 1, 2, 3 (range `5ae936f08..25164bd34`). HANDOVER open
  item 8. Related: `reviews/task-6.md` Minor 1 (range `a23337058..8f4a660e5`), fixed only in
  part (see below).
- **Files (HEAD):** `python_modules/jupedsim/tests/test_scenarios_all_vv_files.py:53-70`
  (`@pytest.mark.slow` on the whole parametrisation, assertions at `:61-68`);
  `pyproject.toml:129-132` (`addopts = "--import-mode=importlib -m 'not slow'"`, marker
  documented only in a comment); `CLAUDE.md` "Tests" section (no mention of the marker);
  `python_modules/jupedsim/tests/test_vv_helpers.py` (8 slow builder tests);
  `python_modules/jupedsim/tests/test_scenarios_quickstart_placement_regression.py` (2 slow);
  flow spawning swallows exceptions at
  `python_modules/jupedsim/jupedsim/internal/scenarios/runner.py:2030` (review: `:2111`).
- **Problem:**
  - **M1:** all 60 packaged scenario files are marked `slow`, so `ninja pythontests` and CI
    run none of them. In the Task 3 review 22 files ran in ≤ 2 s each (8.6 s together) and 25
    in ≤ 5 s (18 s together); only 10 RiMEA files take 60–398 s.
  - **M2:** with `-m 'not slow'` in `addopts`, selecting a slow test by node id runs nothing
    (`pytest "…::test_scenario_file_runs[iso-02-corridor]"` → `1 deselected`, exit code 5),
    and nothing tells the maintainer why.
  - **M3:** for evacuating files the test asserts only `result.success`
    (`agents_remaining == 0`), which also holds when agents were never added, because flow
    spawning swallows every exception. `rimea-14` passes with 98 of 100 agents spawned and
    `evacuation_time == 500.0` (the horizon; the last agent leaves at 259.1 s). For the five
    `_NO_EVACUATION` files the assertions (`status == "timeout"`, `agents_remaining > 0`,
    `total_agents > 0`) hold for any run that adds agents and does not crash, also when
    nobody moves.
  - Task 6 M1 (related): seven of the eight slow `test_vv_helpers.py` tests take only 5–32 s;
    the fix moved the parts without simulation into default tests but kept the slow marks.
  - At HEAD 70 tests are deselected by default (60 scenario files, 8 helper/builder tests,
    2 quickstart tests); `pytest -m slow` ran 70 passed in about 41 min in Task 15. Nothing
    (no ninja target, no workflow) runs them.
- **Why it matters:** a change that breaks the runner on the packaged scenarios, or a pandas or
  packaging regression in the builders, is seen only in a manual slow run or at release time
  in the V+V workflow; a run that silently drops or freezes agents passes.
- **Suggested fix:** M1: mark only the expensive files slow (`pytest.param(p, id=p.stem,
  marks=pytest.mark.slow)` for a set of slow stems). M2: one line in the `CLAUDE.md` Tests
  section (`-m slow`, `-m "slow or not slow"`), or a `conftest.py` hook that skips slow tests
  with a reason unless `-m`/`--runslow` asks for them. M3: assert `total_agents > 0` (for static
  files the configured count) for every file, and for the 30 s runs that agents moved (e.g.
  `agents_evacuated > 0` or a displacement check). Task 6 M1: consider unmarking the short
  helper tests.
- **Why deferred:** changes the `pythontests` runtime (already ~100 s at HEAD against a 28 s
  baseline); for the user.
- **State: open.** The test file, `addopts` and `CLAUDE.md` are as described; only Task 3's
  own `total_agents > 0` assertion for the five non-evacuating files exists (present before
  the review).

---

## Resolved deferred findings

| ID | Finding | Resolved by |
|----|---------|-------------|
| T1-M3 | Stale source wording in the vendored runner (`runner.py` module docstring about the web runtime, `scripts/run_scenario.py`, PR #1565, `from scenarios import …`; `_quiet.py` with CLI/`--verbose`, `request_quiet`, `JPS_SCENARIOS_QUIET`) | Task 4 trim, `71109082b` (removed `_quiet.py`, rewrote the module docstring). Checked: no match at HEAD. |
| T3-M4 | Flow-spawned agents seeded their target draws with the process-global agent id (runs not reproducible within one process) | Task 4, `f9e048534`: per-run spawn index `_FLOW_SPAWN_INDEX_OFFSET` + n (`runner.py:1982-2006`); test `test_flow_runs_are_reproducible_in_one_process`. |
| T3-M5 | `result()` docstring promised a usable trajectory while the runner is open; `close()` swallowed writer errors (HANDOVER: "not re-checked") | Task 4: `f9e048534` (docstring `runner.py:2504-2513`; `close()` at `:2589-2609` re-raises the writer error, test `test_close_reraises_writer_error`) and `d0020f007` (Task 4 M2: `trajectory_dataframe()` / `as_pedpy_trajectory()` raise `RuntimeError` while the runner is open, `runner.py:1561-1562`, test `test_trajectory_readers_raise_while_runner_open`). Re-checked at HEAD. Only `_close_partial_init` (`:2563-2587`) still suppresses writer errors, on the `__init__` failure path, where an exception is already propagating. |
| T3-M6 | Leftover journey/stage emulation (`extract_agent_xy`, `restore_agent_speed`, `_journey_ids`, `global_ds_*` ids, "Build JuPedSim journeys") | Task 4 trim, `71109082b`. `restore_agent_speed` survives only as the 1.4 reference in `tests/test_scenarios_steering.py:136`. |
| T3-M7 | Dead premovement xfail branch in `test_scenarios_all_vv_files.py` | Task 6, `a037de9ea` (`_NEEDS_PREMOVEMENT` / `_premovement_available` removed); the Task 6 review ran `-m slow -k premovement`: 3 passed. |
| T4-M1 | Task 4 log note said only `rimea-14` uses flow spawning; `rimea-7` does too (all 50 agents), so the seeding change alters its exit targets | Correcting `deferred-minor` line in `progress.log` (Task 4) and the `rimea-7` section of `$BD/vv-port/port-notes.md` (Task 7), outside the repository. Row check unaffected. |
| T11-M4 | Overlapping size figures in the Task 11 log (public package and `internal/validation_verification` counted twice) | Restated in the HANDOVER (Task 15): 164 files, 2.03 MB uncompressed / 0.49 MB compressed, ≈ 11 % of the 4.43 MB wheel. Outside the repository. |
