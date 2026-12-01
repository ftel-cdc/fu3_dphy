# Differential comparison of Block No. 8: the flow unit against the hand-written version (S5)

Step S5 of `verification/PLAN_CFG_STATUS.md` (section 9, rules Q1 to Q9). Two independent implementations of
Block No. 8 run side by side under one stimulus:
- side A, the unit `cfg_status` of the in-house RTL flow (`digital/logical/`, HAS v0.21);
- side B, the version written by hand on 2026-11-26 against HAS v0.19.

The hand-written version is outside the repository, in `$FTEL_RTL_WORK/_handwritten/`.

Every difference that the change from HAS v0.19 to v0.21 does not explain is a finding. Findings are judged
against the text of HAS v0.21 only.

## Files

| File | What |
|---|---|
| `tb_hand_compare.sv` | Testbench. One sequencer applies each operation to both sides through one APB3 manager per side, which waits for `pready`. The next operation starts after both sides finish and 12 cycles settle. Reads, `pslverr`, every `cfg_*` port and register snapshots are compared bit for bit. It prints `HC MISMATCH`, `HC COV` and `HC DONE` lines. |
| `hand_adapter.sv` | Side B = the hand-written version, renamed by `prep.py`. Wires only, no width conversion. |
| `b_unit.sv` | Side B = the unit itself (negative control) or a mutant copy (positive control). |
| `expected_diff.json`, `EXPECTED_DIFF.md` | The pre-registered list: each of the 59 requirements of Block No. 8 in one category (S, C, U, T, X), with quotes of both HAS versions and, for C and U, the observables at bit level. Written blind from the specification texts alone. |
| `expected_diff.sha256` | Written by `compare.py freeze` once the list is approved at Gate S5-A. Without it, `run.sh hand` refuses to run. |
| `compare.py` | Rebuilds the inputs of the classification from git, checks the form of the list, freezes it, and classifies the runs. Has its own selftest. |
| `prep.py` | Builds the renamed hand side (with the proof that the rename is mechanical), the package copy, the mutants of Gate 5 (each one line from the unit) and the manifest. Has its own selftest. |
| `run.sh` | The steps below. |
| `REPORT.md` | Results and judgement, in Vietnamese, written after the run on the hand version. |

## Running

```
hand_compare/run.sh all                       # prepare selftest control mutant check-after
python3 hand_compare/compare.py check-expected --inputs work/hand_compare/inputs
python3 hand_compare/compare.py freeze --inputs work/hand_compare/inputs     # after Gate S5-A only
hand_compare/run.sh hand check-after
```

The hand-written files were archived after the report (step S5.5) and deleted from `$FTEL_RTL_WORK/_handwritten/`.
To run again, extract `$FTEL_RTL_WORK/_archive/handwritten_cfg_status_2026-11-26.tar.gz` in `$FTEL_RTL_WORK`
first (its sha256 files sit beside it); without them, `run.sh` stops with exit status 2.

Run from `verification/`. Settings, read from the environment:
- `SEEDS`: default `1 2 3 4 5 6 7 8 9 10`;
- `OPS`: operations per run, default 5000;
- `VCS`: the simulator command;
- `FTEL_RTL_WORK`: taken from `.env` when not set.

Output goes to `verification/work/hand_compare/`:
- `manifest.json`: steps, settings, VCS version, and the sha256 of every input;
- `summary_<mode>.md` and `summary_<mode>.json`;
- one folder per build.

| Step | Passes when |
|---|---|
| `prepare` | The import check passes before the run. The rename of the hand-written file is mechanical: the reverse rename gives the source back byte for byte. The package hunks of the S2 patch apply to a copy without fuzz. The three inputs of the classification are rebuilt from git. |
| `selftest` | Both selftests pass, including a planted difference on an S observable. |
| `control` | Unit against itself at configurations (4,8), (2,3) and (1,1), every seed: 0 differences, and every coverage bin hit. |
| `mutant` | Unit against each mutant that Gate 5 killed, at (4,8): each mutant gives a difference. |
| `hand-compile` | The hand side compiles at the three configurations with no warning, lint or error message. A port-width message would mean the adapter converts. |
| `hand` | Only with the frozen list. Verdict CLEAN means: no unexplained difference, every C observable seen, every coverage bin hit. |
| `check-after` | The import check passes after the run, and git shows no change in `digital/logical` or `verification/cfg_status`. |

## Stimulus

Each step below follows §4.10 of both HAS versions:

- `phy_core_rst` clears every source toggle at once.
- A disabled lane has the three toggles of its Block No. 4 cleared 6 cycles after the enable falls. By then the
  destination clear holds.
- No toggle moves on a disabled lane or while `phy_core_rst` is High.
- Toggles move one at a time, 12 cycles apart.
- One toggle operation in five flips a toggle 2^W + 2 times, so every counter saturates.
- After each release of `presetn`, the testbench takes a snapshot, then writes 0xFFFF_FFFF to `STS_STICKY`.

Context tags of an observation:
- `reset_value`: not written since the last release of `presetn`; `written`: written since then;
- `after_presetn`: the snapshot right after that release;
- `presetn_toggle_high`: that snapshot, when `phy_core_rst` was Low and a source toggle was 1 at the release
  (revision r1 of the list);
- `unaligned`: `paddr[1:0]` is not 0 (information only).

Not compared, by construction (class X):
- cycle timing of APB;
- two events in the same or adjacent cycles;
- elaboration of illegal parameters;
- module and port names.
