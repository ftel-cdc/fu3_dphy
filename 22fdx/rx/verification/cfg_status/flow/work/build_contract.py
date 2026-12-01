"""Phase 3a records of the unit cfg_status (Block No. 8 of the D-PHY receiver): schemas/verification_contract.json and
schemas/selected_testplan.json.

Written from the specification of the unit (spec/), schemas/structured_spec.json (Phase 1) and
schemas/final_config.json (Phase 2) only, never from the RTL. One contract row per requirement of Phase 1, in its
order: the tests and the properties that check it, its coverage points, what is observed at the ports and when, the
assumptions (every rule the HAS marks with the warning sign is verified as written), and for the rows checked on the
RTL text the inspection of unit.json. Every test runs at the three configurations of Gate 2
(verification_configurations of final_config.json). Validated against the schema of the flow.
"""
import json
import os
import re

import jsonschema

ROOT = os.environ["FTEL_RTL_ROOT"]
SCH = os.path.join(ROOT, ".claude", "skills", "rtl-flow-maintainer", "schemas", "verification_contract_schema.json")
GATE = ("approved", "2026-12-01")  # Gate 3a: approved by the user on 2026-12-01

# ---- tests: id -> (file stem, stimulus and what is checked) ----
TESTS = {
    "TC-001": ("tc_001", "reset: every word address 0x00 to 0x7C read after the release of presetn; cfg_* outputs at "
                         "the reset values of Table 6-1 for the configuration"),
    "TC-002": ("tc_002", "read-write registers: all-ones, all-zeros, walking-one and random writes to the seven RW "
                         "registers, each read back; cfg_* outputs follow at the end of the first access cycle; bits "
                         "not listed in Table 6-2 read 0"),
    "TC-003": ("tc_003", "lane map and polarity: CFG_LANE written with every value of bits 11:0 and random upper bits; "
                         "the read value masked for the configuration; cfg_lane_map and cfg_lane_pol per the "
                         "parameters"),
    "TC-004": ("tc_004", "APB timing: reads and writes back to back and with idle cycles between them; pready Low in "
                         "the first and High in the second access cycle; a write takes effect at the end of the first "
                         "access cycle; a read returns the first access cycle; paddr bits 1:0 at 0, 1, 2 and 3"),
    "TC-005": ("tc_005", "address map: a read and a write at every byte address 0x00 to 0x7F; an address without a "
                         "register reads 0 and ignores the write; a write to a read-only register changes nothing"),
    "TC-006": ("tc_006", "lane states: every code of Table 6-3 and every other value of the state inputs on the clock "
                         "lane and on each data lane, read in STS_STATE; a state change in the first access cycle "
                         "of the read; fields of lanes at or above PARA_NUM_LANES read 0"),
    "TC-007": ("tc_007", "single events: each of the 6 x PARA_NUM_LANES + 1 status toggles changed once in each "
                         "direction: only its own flag and counter move; flag 1, counter 1, then 2"),
    "TC-008": ("tc_008", "saturation: 2^PARA_CNT_WIDTH + 3 events on every channel, three cycles apart: each counter "
                         "stops at all ones, the bits above PARA_CNT_WIDTH read 0, the flags stay set"),
    "TC-009": ("tc_009", "sticky clear: writes of 1 to single flags, to groups and to every flag, and writes of 0; "
                         "each flag and its counter clear alone at the end of the first access cycle; the other flags "
                         "and counters keep their values; a write of 1 to a flag of a lane at or above "
                         "PARA_NUM_LANES changes nothing"),
    "TC-010": ("tc_010", "clear against event: an event on a channel at every cycle offset from -4 to +4 around the "
                         "cycle where a clear of its flag takes effect, on every channel kind: the event in that "
                         "cycle wins (flag 1, counter 1), an earlier one is cleared, a later one counts from 0"),
    "TC-011": ("tc_011", "destination clears: phy_core_rst pulses and lane disables (dl_enable_x Low, cl_enable Low) "
                         "while the source toggles are cleared to 0 at the time the receiver core clears them (at the "
                         "assertion of phy_core_rst; for the three Block No. 4 toggles of a lane, in the cycle where "
                         "the lane clear starts); no event counted; events of the other channels during a lane "
                         "disable count; the flags and the counters keep their values; events after the release "
                         "count; enables changed at random times"),
    "TC-012": ("tc_012", "resets: presetn asserted at random times, also between clock edges and during an access; "
                         "presetn released with a source toggle at 1 and phy_core_rst Low (counted once) and with "
                         "phy_core_rst High (nothing counted); phy_core_rst and lane disables during traffic never "
                         "reset the configuration, the flags or the counters"),
    "TC-013": ("tc_013", "random: 50000 cycles of random APB accesses at random byte addresses, random events on "
                         "every channel at least three cycles apart, random clears, state changes, phy_core_rst "
                         "pulses and lane enables, one presetn; every read and every cfg_* output checked against "
                         "the reference model of the bench"),
}
ALL_EVENT_TESTS = ["TC-007", "TC-008", "TC-009", "TC-010", "TC-011", "TC-012", "TC-013"]

# ---- properties of the checker on the ports: id -> what it checks ----
PROPS = {
    "SVA-001": "an APB access is a setup cycle, a first access cycle with pready Low and a second with pready High",
    "SVA-002": "pslverr is Low at every cycle",
    "SVA-003": "a cfg_* output changes only at the edge that ends the first access cycle of a write to its register, "
               "or while presetn is Low",
    "SVA-004": "while presetn is Low and at the first edge after its release, the cfg_* outputs hold the reset "
               "values of Table 6-1 for the configuration",
    "SVA-005": "after the edge that ends the first access cycle of a write, the cfg_* outputs of that register hold "
               "its written fields, the lane fields masked for the configuration",
    "SVA-006": "a read of an address without a register returns 0",
    "SVA-007": "a read returns 0 in every bit not listed in Table 6-2 and in the lane and counter bits outside the "
               "configuration",
    "SVA-008": "a read of STS_STATE returns in each field the state input of the first access cycle or of the cycle "
               "before it",
    "SVA-009": "a read of a read-write register returns its last written value, masked, or its reset value",
    "SVA-010": "a read of STS_STICKY or of a counter register equals the model of the checker, built from the "
               "toggles, the clears of the destination halves and the writes with the timing of Part 4",
    "SVA-011": "a flag that reads 1 reads 1 at every later read until a write of 1 to its bit or presetn; a counter "
               "never reads less than before without a clear of its flag or presetn",
    "SVA-012": "no output is X or Z after the release of presetn",
    "SVA-013": "environment: two changes of one status toggle are at least three cycles apart (reported as a fault "
               "of the bench, not of the design)",
}

COMMON_PRE = ["presetn released synchronously to pclk after at least two rising edges of pclk (§5.3)",
              "each test runs at the three configurations of Gate 2: (PARA_NUM_LANES, PARA_CNT_WIDTH) = (4, 8), "
              "(2, 3), (1, 1), PARA_LANE_SEL_W derived",
              "the APB manager follows AMBA APB version 3: psel, paddr, pwrite and pwdata stable during an access"]
EVENT_PRE = ["two changes of one status toggle at least three pclk cycles apart (§4.1, REQ-061)",
             "a source toggle is cleared to 0 only when the receiver core clears it: with phy_core_rst, and for the "
             "three Block No. 4 toggles of a lane also while the lane is disabled (§4.10)"]
ASSUMED = "the HAS marks this rule as a proposal (warning sign); it is verified as written"
INSPECT = "inspection: verification/flow/inspect_rtl.py, the checks of unit.json for this requirement"
NEG_ELAB = ("negative elaboration in Phase 5 (a script of work/explore of the root): an illegal value of the "
            "parameter must make elaboration fail")

# requirement -> (tests, properties, coverage points, observable behaviour, timing, extra preconditions,
#                 assumptions, disposition)
ROWS = {
    "REQ-029": ([*TESTS], ["SVA-001", "SVA-012"], ["COVBIN every test at the three configurations"],
                "every output changes only after a rising edge of pclk (i_clk_apb), or with presetn",
                "rising edges of pclk", [], [], INSPECT),
    "REQ-030": ([*TESTS], ["SVA-007"], ["COVBIN PARA_NUM_LANES 1, 2 and 4"],
                "the lane fields and the lane ports follow PARA_NUM_LANES; fields of absent lanes read 0",
                "after elaboration", [], [], NEG_ELAB),
    "REQ-393": (["TC-007", "TC-008", "TC-013"], ["SVA-007", "SVA-010"],
                ["COVBIN PARA_CNT_WIDTH 1, 3 and 8", "COVBIN counter saturated on every channel kind"],
                "a counter has PARA_CNT_WIDTH bits, saturates at all ones, and the bits above read 0",
                "at the reads", [], [ASSUMED], NEG_ELAB),
    "REQ-419": (["TC-003"], ["SVA-005"], ["COVBIN PARA_LANE_SEL_W 1 and 2"],
                "cfg_lane_map has PARA_LANE_SEL_W bits per field, 1 at 1 or 2 lanes, 2 at 4 lanes",
                "after elaboration", [], [], NEG_ELAB),
    "REQ-054": (ALL_EVENT_TESTS, ["SVA-010"], ["COVBIN event on every channel"],
                "each change of a status toggle sets its flag and adds one to its counter, exactly once",
                "the flag and the counter change at the fixed latency of the 2-flop synchronizer and the edge "
                "register (Part 4 §3)", EVENT_PRE, [ASSUMED], None),
    "REQ-055": (["TC-006", "TC-013"], ["SVA-008"], ["COVBIN state change in the first access cycle of a read"],
                "STS_STATE shows the state inputs without synchronizer delay", "the first access cycle of a read",
                [], [ASSUMED, "the state inputs are driven in pclk by the bench, as the receiver core drives them "
                              "in core_clk"], None),
    "REQ-394": (["TC-011", "TC-012", "TC-013"], ["SVA-010"],
                ["COVBIN phy_core_rst with source toggles at 1", "COVBIN lane disable with Block No. 4 toggles at 1"],
                "no change of a source toggle cleared by phy_core_rst or by a lane disable is counted",
                "clear asserted at once; released on the second pclk edge after phy_core_rst falls and the enables "
                "are back, through the 2-flop synchronizers and the register of their AND",
                EVENT_PRE, [ASSUMED], None),
    "REQ-057": (["TC-002", "TC-013"], ["SVA-003"], ["COVBIN write of every RW register"],
                "the cfg_* outputs change only by a write; their use while lanes are disabled is a rule for the "
                "software and the receiver core, outside this block",
                "the edge that ends the first access cycle of the write", [], [], None),
    "REQ-059": (ALL_EVENT_TESTS, ["SVA-010"], ["COVBIN lane enable changed close to an event"],
                "the enables and the toggles cross with 2-flop synchronizers: the latency of the model holds",
                "two pclk edges of synchronizer", EVENT_PRE, [], INSPECT),
    "REQ-060": (ALL_EVENT_TESTS, ["SVA-010"], ["COVBIN rising and falling toggle"],
                "each change of a toggle gives one event of one cycle: one flag set, one count",
                "event two edges after the change, as the 2-flop synchronizer and the edge register give",
                EVENT_PRE, [], INSPECT),
    "REQ-061": (ALL_EVENT_TESTS, ["SVA-013"], ["COVBIN two events of one channel exactly three cycles apart"],
                "with events three cycles apart, each is counted",
                "three pclk cycles between two changes of one toggle", EVENT_PRE,
                [ASSUMED, "a constraint of the environment: the bench keeps it, SVA-013 reports a violation"], None),
    "REQ-395": ([*TESTS], ["SVA-001"], [], "the design under test is the module m_ftel_dphy_rx_cfg_status with the "
                "APB of Table 5-3 and the ports of Table 5-4", None, [], [], INSPECT),
    "REQ-210": (["TC-001", "TC-002", "TC-003"], ["SVA-005", "SVA-009"], ["COVBIN write of every RW register"],
                "the timer fields, lane_map and lane_pol are written and read back and drive cfg_*",
                "the end of the first access cycle", [], [], None),
    "REQ-420": (["TC-002", "TC-005"], ["SVA-007"], ["COVBIN all-ones write to every register"],
                "no register bit for a deskew bypass: every bit outside Table 6-2 reads 0 and ignores writes",
                "at the reads", [], [ASSUMED], None),
    "REQ-212": (["TC-006", "TC-007", "TC-008", "TC-013"], ["SVA-008", "SVA-010"],
                ["COVBIN event on every channel", "COVBIN every state code read"],
                "STS_STATE shows the lane states; each of the seven event kinds has its flag and counter per lane",
                "at the reads", EVENT_PRE, [ASSUMED], None),
    "REQ-214": (["TC-002", "TC-013"], ["SVA-003", "SVA-005"], ["COVBIN write of every RW register"],
                "the cfg_* outputs are registers of pclk: stable between writes", "rising edges of pclk", [], [],
                None),
    "REQ-215": (["TC-007", "TC-008", "TC-013"], ["SVA-010", "SVA-011"],
                ["COVBIN counter saturated on every channel kind"],
                "each event sets its flag and adds one to its counter, which saturates at all ones",
                "fixed latency after the change of the toggle", EVENT_PRE, [], None),
    "REQ-396": (["TC-011", "TC-013"], ["SVA-010"],
                ["COVBIN lane disable with Block No. 4 toggles at 1", "COVBIN cl_enable Low with toggles at 1"],
                "while phy_core_rst is High or lane x is disabled, the three Block No. 4 channels of lane x count "
                "nothing, also when their toggles are cleared",
                "the lane clear starts in the cycle of the register of the AND of the synchronized enables",
                EVENT_PRE, [ASSUMED], None),
    "REQ-397": (["TC-011", "TC-013"], ["SVA-010"],
                ["COVBIN phy_core_rst with source toggles at 1",
                 "COVBIN event on a core-clear channel during a lane disable"],
                "while phy_core_rst is High the other channels count nothing; a lane disable does not stop them",
                "core clear asserted at once with phy_core_rst", EVENT_PRE, [], None),
    "REQ-398": (["TC-011", "TC-012", "TC-013"], ["SVA-010", "SVA-011"],
                ["COVBIN phy_core_rst with flags and counters not 0"],
                "a clear is never counted; flags and counters keep their values through it",
                "asserted at once, released on the second pclk edge", EVENT_PRE, [], None),
    "REQ-399": (["TC-009", "TC-010", "TC-013"], ["SVA-010", "SVA-011"],
                ["COVBIN event in the same cycle as the clear of its flag",
                 "COVBIN event one cycle before and after the clear of its flag"],
                "a write of 1 clears the flag and the counter; an event in the same cycle wins: flag 1, counter 1",
                "the edge that ends the first access cycle of the write", EVENT_PRE, [ASSUMED], None),
    "REQ-421": (["TC-009", "TC-013"], ["SVA-010", "SVA-011"], ["COVBIN clear of one flag while other lanes hold flags"],
                "a clear of one flag leaves every other flag and counter as it was",
                "the edge that ends the first access cycle of the write", EVENT_PRE, [ASSUMED], None),
    "REQ-216": (["TC-006", "TC-013"], ["SVA-008"], ["COVBIN state change in the first access cycle of a read"],
                "a read during a state change returns the old or the new state",
                "the first access cycle of the read", [], [], None),
    "REQ-400": (["TC-011", "TC-012", "TC-013"], ["SVA-003", "SVA-011"],
                ["COVBIN phy_core_rst with flags and counters not 0", "COVBIN lane disable with a configuration "
                 "not at reset"],
                "phy_core_rst and lane disables leave the configuration, the flags and the counters as they are; "
                "presetn resets them", "at any time", EVENT_PRE, [ASSUMED], None),
    "REQ-441": (["TC-012"], ["SVA-010"],
                ["COVBIN presetn release with a toggle at 1 and phy_core_rst Low",
                 "COVBIN presetn release with phy_core_rst High"],
                "a toggle at 1 at the release of presetn with phy_core_rst Low counts once; with phy_core_rst High "
                "it counts nothing", "the edges after the release of presetn", EVENT_PRE, [ASSUMED], None),
    "REQ-401": (["TC-004", "TC-005", "TC-013"], ["SVA-001", "SVA-006"], ["COVBIN read of every unmapped word"],
                "an APB3 subordinate over 128 bytes of 32-bit registers", "three pclk cycles per access", [],
                [ASSUMED], None),
    "REQ-402": (["TC-012"], ["SVA-004", "SVA-012"], ["COVBIN presetn asserted between clock edges during an access"],
                "presetn Low resets the block at once; the block runs again after its synchronous release",
                "asynchronous assertion, synchronous release", [], [], None),
    "REQ-403": (["TC-004", "TC-005"], ["SVA-006", "SVA-009"], ["COVBIN access with paddr bits 1:0 at 1, 2 and 3"],
                "paddr bits 1:0 do not change the register accessed", "every access", [], [], None),
    "REQ-422": (["TC-004", "TC-013"], ["SVA-001", "SVA-002"], ["COVBIN back-to-back accesses without idle cycle"],
                "three pclk cycles per access, pready Low then High, pslverr Low",
                "setup cycle, first access cycle, second access cycle", [], [], None),
    "REQ-423": (["TC-004", "TC-010", "TC-013"], ["SVA-003", "SVA-005", "SVA-009", "SVA-010"],
                ["COVBIN counter change in the second access cycle of a read"],
                "a write takes effect at the end of the first access cycle; a read returns the first access cycle",
                "the edge that ends the first access cycle", [], [], None),
    "REQ-406": (["TC-005", "TC-013"], ["SVA-006"], ["COVBIN read of every unmapped word", "COVBIN write to every "
                "unmapped word"], "an address without a register reads 0 and ignores the write", "at the access",
                [], [ASSUMED], None),
    "REQ-407": ([*TESTS], ["SVA-005", "SVA-008", "SVA-010"], ["COVBIN event on every lane"],
                "bit x or field x of every lane signal belongs to lane x", None, [], [], None),
    "REQ-424": (["TC-001", "TC-002"], ["SVA-004", "SVA-005"], [], "cfg_hs_settle_cyc and cfg_clk_settle_cyc are the "
                "fields hs_settle_cyc and clk_settle_cyc", "after the write", [], [], None),
    "REQ-425": (["TC-001", "TC-002"], ["SVA-004", "SVA-005"], [], "cfg_tinit_cyc is the field tinit_cyc",
                "after the write", [], [], None),
    "REQ-426": (["TC-001", "TC-002"], ["SVA-004", "SVA-005"], [], "cfg_hs_rx_timeout_cyc and cfg_esc_timeout_cyc are "
                "the fields hs_rx_timeout_cyc and esc_timeout_cyc", "after the write", [], [], None),
    "REQ-427": (["TC-001", "TC-002"], ["SVA-004", "SVA-005"], [], "cfg_eot_skip_bytes is the field eot_skip_bytes",
                "after the write", [], [], None),
    "REQ-428": (["TC-001", "TC-003"], ["SVA-004", "SVA-005"], ["COVBIN every value of lane_map"],
                "field x of cfg_lane_map is the low PARA_LANE_SEL_W bits of lane_map field x, the bits chapter 6 "
                "does not keep at 0; 0 at 1 lane", "after the write", [], [], None),
    "REQ-429": (["TC-001", "TC-003"], ["SVA-004", "SVA-005"], ["COVBIN every value of lane_pol"],
                "cfg_lane_pol is the low PARA_NUM_LANES bits of lane_pol", "after the write", [], [], None),
    "REQ-430": (["TC-006"], ["SVA-008"], ["COVBIN every clock-lane state code read"],
                "STS_STATE bits 3:0 show sts_cl_state", "the first access cycle of the read", [], [], None),
    "REQ-431": (["TC-006"], ["SVA-008"], ["COVBIN every data-lane state code read on every lane"],
                "STS_STATE field x shows field x of sts_dl_state", "the first access cycle of the read", [], [], None),
    "REQ-432": (["TC-007", "TC-011", "TC-013"], ["SVA-010"], ["COVBIN event on every Block No. 4 channel"],
                "sts_errsoths_tgl, sts_errsotsynchs_tgl and sts_erreotsync_tgl bit x count on lane x",
                "fixed latency after the change", EVENT_PRE, [], None),
    "REQ-433": (["TC-007", "TC-013"], ["SVA-010"], ["COVBIN event on every HS timeout channel"],
                "sts_hs_rx_timeout_tgl bit x counts on lane x", "fixed latency after the change", EVENT_PRE, [], None),
    "REQ-434": (["TC-007", "TC-013"], ["SVA-010"], ["COVBIN event on every escape channel"],
                "sts_erresc_tgl and sts_esc_timeout_tgl bit x count on lane x", "fixed latency after the change",
                EVENT_PRE, [], None),
    "REQ-435": (["TC-007", "TC-013"], ["SVA-010"], ["COVBIN event on the clock-lane channel"],
                "sts_cl_abort_tgl counts in cl_abort and CNT_CL_ABORT", "fixed latency after the change", EVENT_PRE,
                [], None),
    "REQ-436": (["TC-011", "TC-012", "TC-013"], ["SVA-010"], ["COVBIN phy_core_rst pulse of one cycle"],
                "phy_core_rst High clears every destination half at once", "asynchronous assertion", EVENT_PRE, [],
                None),
    "REQ-437": (["TC-011", "TC-013"], ["SVA-010"], ["COVBIN cl_enable Low with toggles at 1"],
                "cl_enable Low clears the Block No. 4 destination halves of every lane", "after the 2-flop "
                "synchronizer and the register", EVENT_PRE, [], None),
    "REQ-438": (["TC-011", "TC-013"], ["SVA-010"], ["COVBIN dl_enable_x Low on every lane"],
                "dl_enable bit x Low clears the Block No. 4 destination halves of lane x only",
                "after the 2-flop synchronizer and the register", EVENT_PRE, [], None),
    "REQ-408": (["TC-001", "TC-002", "TC-005", "TC-009"], ["SVA-007"],
                ["COVBIN all-ones write to every register", "COVBIN write of 1 to a flag of an absent lane"],
                "32-bit registers; unlisted bits and fields of absent lanes read 0 and ignore writes, after reset too",
                "at the reads", [], [], None),
    "REQ-409": (["TC-001", "TC-002"], ["SVA-004", "SVA-009"], ["COVBIN reset with every RW register not at reset"],
                "the seven RW registers at their offsets with their reset values", "at the reads", [], [], None),
    "REQ-410": (["TC-007", "TC-009", "TC-013"], ["SVA-010"], ["COVBIN every flag bit set"],
                "STS_STICKY holds the flags at their bits, bit x for lane x, cl_abort at bit 24",
                "at the reads", EVENT_PRE, [], None),
    "REQ-411": (["TC-001", "TC-007", "TC-008", "TC-013"], ["SVA-007", "SVA-010"], ["COVBIN every counter field read"],
                "the counter registers at 0x24 to 0x3C, reset 0, read-only, PARA_CNT_WIDTH bits per lane",
                "at the reads", EVENT_PRE, [], None),
    "REQ-412": (["TC-002"], ["SVA-005", "SVA-009"], [], "the configuration fields at their bits", "at the reads", [],
                [], None),
    "REQ-413": (["TC-001", "TC-003"], ["SVA-004", "SVA-009"], ["COVBIN every value of CFG_LANE bits 11:0"],
                "CFG_LANE lane_map masked to log2(PARA_NUM_LANES) bits per field, identity map at reset; lane_pol",
                "at the reads", [], [], None),
    "REQ-414": (["TC-006"], ["SVA-008"], [], "STS_STATE cl_state at 3:0, dl_state_x at 5x+12 to 5x+8",
                "the first access cycle of the read", [], [], None),
    "REQ-439": (["TC-007", "TC-008", "TC-013"], ["SVA-007", "SVA-010"], ["COVBIN counter saturated on every channel "
                "kind"], "cnt_x at bits 8x+7 to 8x; the low PARA_CNT_WIDTH bits count and saturate, the others 0",
                "at the reads", EVENT_PRE, [], None),
    "REQ-440": (["TC-007", "TC-008", "TC-013"], ["SVA-007", "SVA-010"], ["COVBIN clock-lane counter saturated"],
                "CNT_CL_ABORT cnt at 7:0, the low PARA_CNT_WIDTH bits count and saturate", "at the reads",
                EVENT_PRE, [], None),
    "REQ-415": (["TC-006"], ["SVA-008"], ["COVBIN every state code read"],
                "STS_STATE shows the codes of Table 6-3 as the inputs carry them", "at the reads", [], [], None),
}

ss = json.load(open(os.path.join(ROOT, "schemas", "structured_spec.json"), encoding="utf-8"))
fc = json.load(open(os.path.join(ROOT, "schemas", "final_config.json"), encoding="utf-8"))
if ss["metadata"]["gate_status"] != "approved" or fc["metadata"]["gate_status"] != "approved":
    raise SystemExit("build_contract.py: Gate 1 and Gate 2 must be approved first")
spec = ss["source_spec"]
ids = [r["req_id"] for r in ss["requirements"]]
if sorted(ids) != sorted(ROWS):
    raise SystemExit(f"build_contract.py: Phase 1 has {sorted(set(ids) - set(ROWS))} without a row, rows "
                     f"{sorted(set(ROWS) - set(ids))} without a requirement")
for rid, row in ROWS.items():
    bad = [t for t in row[0] if t not in TESTS] + [p for p in row[1] if p not in PROPS]
    if bad:
        raise SystemExit(f"build_contract.py: {rid} names {bad}")

reqs = []
for r in ss["requirements"]:
    tcs, props, cov, obs, timing, pre, assume, disp = ROWS[r["req_id"]]
    reqs.append({"req_id": r["req_id"], "sources": [f"{spec['file']}, {r['source_section']}"],
                 "preconditions": COMMON_PRE + pre, "stimulus": [f"{t}: {TESTS[t][1]}" for t in tcs],
                 "observable_behavior": obs, "timing": timing, "error_recovery": [], "test_ids": tcs,
                 "property_ids": props, "coverage_points": cov, "assumptions": assume, "status": "reviewed",
                 "disposition": disp})

text = open(os.path.join(ROOT, spec["file"]), encoding="utf-8").read()
ports = re.findall(r"^\| `(\w+)` \| (input|output) \| ([^|]+?) \| ([^|]+?) \|", text[text.index("### Ports of the block"):],
                   re.M)
clk = [p for p in ports if p[0] == "i_clk_apb"]
rst = [p for p in ports if p[0] == "i_rst_n_apb"]
if len(ports) != 30 or not clk or not rst:
    raise SystemExit(f"build_contract.py: {len(ports)} ports in the table 'Ports of the block', expected 30")
src_ports = ["Part 3, Ports of the block"]
params = [{"name": p["name"], "value": p["default"], "sources": ["Part 5, Table 3-1", "schemas/final_config.json"]}
          for p in ss["parameters"]]
draft = GATE[0] != "approved"
record = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "contract_revision": "0.1",
                       "spec_revision": ss["metadata"]["spec_revision"], "config_revision": "0.1",
                       "status": "draft" if draft else "approved"},
          "golden_sources": [
              {"kind": "design_spec", "document": spec["file"], "revision": ss["metadata"]["spec_revision"],
               "clauses": ["Part 2", "Part 3", "Part 4", "Part 5"], "errata": [], "profile": None,
               "sha256": spec["sha256"]},
              {"kind": "approved_config", "document": "schemas/final_config.json", "revision": "Gate 2",
               "clauses": ["parameters", "verification_configurations"], "errata": [], "profile": None,
               "sha256": __import__("hashlib").sha256(open(os.path.join(ROOT, "schemas", "final_config.json"),
                                                           "rb").read()).hexdigest()}],
          "interface_contract": {
              "interface_name": "cfg_status_dut",
              "description": "the ports of m_ftel_dphy_rx_cfg_status (Part 3); widths in the parameters",
              "clocks_resets": [{"name": "i_clk_apb", "role": "clock", "polarity": None, "sources": src_ports},
                                {"name": "i_rst_n_apb", "role": "reset", "polarity": "active_low",
                                 "sources": src_ports}],
              "signals": [{"name": n, "direction": d, "width": w.replace("×", "*").strip(),
                           "protocol_role": ("apb" if "_apb_" in n else None), "sources": src_ports}
                          for n, d, w, _ in ports if n not in ("i_clk_apb", "i_rst_n_apb")],
              "parameters": params},
          "requirements": reqs,
          "approval": {"status": GATE[0], "approved_at": GATE[1],
                       "decision_note": None if draft else "Gate 3a, approved by the user"}}
jsonschema.validate(record, json.load(open(SCH)))
plan = {"metadata": {"ip_name": ss["metadata"]["ip_name"], "contract_revision": "0.1", "approved_at": GATE[1],
                     "configurations": fc["verification_configurations"]},
        "tests": [{"tc_id": t, "file": f"src/tb/tests/{f}.svh", "title": what,
                   "req_ids": [r for r in ids if t in ROWS[r][0]]} for t, (f, what) in TESTS.items()],
        "properties": [{"id": p, "check": what, "req_ids": [r for r in ids if p in ROWS[r][1]]}
                       for p, what in PROPS.items()]}
for name, data in (("verification_contract.json", record), ("selected_testplan.json", plan)):
    with open(os.path.join(ROOT, "schemas", name), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
insp = sorted(r for r in ids if ROWS[r][7] == INSPECT)
neg = sorted(r for r in ids if ROWS[r][7] == NEG_ELAB)
print(f"schemas/verification_contract.json: {len(reqs)} requirements, {len(TESTS)} tests, {len(PROPS)} properties, "
      f"{sum(1 for r in reqs if r['assumptions'])} with assumptions, inspection {insp}, negative elaboration {neg}, "
      f"gate {GATE[0]}; schemas/selected_testplan.json")
