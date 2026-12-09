# AFE placeholder in the SoC DC/LEC flow: experiment result (2026-12-09)

Question: can the AFE placeholder be an empty module (no logic, outputs undriven) inside a u_dont_touch_* instance,
with a clock defined on its output pin, without DC removing the logic it feeds?

Variant a (run work/pd_exp/runs_a/20261209-145955, top m_exp_top: two analog pads, one empty placeholder
m_ftel_dphy_rx_top_afe_core as u_dont_touch_afe_core, one flop clocked by its o_hs, three flops sampling its
outputs on i_clk; pad cell through the local include file):
- DC: exit 0, 0 LINT-61, 0 generic cells, area 3566.40; slack in2reg 4812.84, reg2out 4352.43, reg2reg 207.69 (ps).
- The placeholder stays an empty module in the netlist, instance u_dont_touch_afe_core.
- All 4 flops kept, including the one clocked by the placeholder output and the ones sampling its outputs.
- create_clock on get_pins u_dont_touch_afe_core/o_hs: accepted, no error in the SDC log.
- LEC: SUCCEEDED, 29 passing points, 0 failing.

Variant a2 (module left undefined) was stopped to free a DC license: variant a already meets every check, and an
undefined module is an unresolved reference in the SoC flow, which variant a avoids.

Decision (push mode, evidence above): the empty-module placeholder with a u_dont_touch_* instance, as the RTL of
the macro already does. The flow lesson: DC analyze -vcs does not expand variables inside +define, so the pad
cell name goes through local/ftel_pad_cell.vh (generated from .env, never in a repository).
