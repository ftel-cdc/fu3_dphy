# Actions taken on the review of the macro RTL (2026-12-09, push mode: recommendations of the critic taken)

Review: explore/rtl_review.md (18 findings).

| Finding | Action |
|---|---|
| Blocker: no macro netlist | DC + LEC run queued with license retry (work/pd_runs); hand-over checks: 0 unmapped cells, 10 pads, 5 black boxes, core area and flops equal to the core netlist (5883.84, 2686) with the 8 samplers, LEC pass, check_timing clean |
| sdc: GPIO pins untimed in the default mode | sdc 0.2: forwarded clock byte_clk_fwd and the GPIO output delays in every mode; case analysis and the two false paths removed (written before the SDC phase of run 20261209-153921) |
| Hand-over of the flow inputs | gen_pad_cell.sh writes to $ROOT/local; .env.example and a "to run in your flow" section go into the D2 hand-over (netlist + sdc is what PD asked for) |
| CDC / RDC not run | CDC and RDC agent started on the macro (explore/cdc_rdc_review.md); D2-pre states "not run" if it is not done by then |
| Instance names against N6 | Names kept and fixed in the macro HAS v0.6, Table A-1 row P7 |
| Bench note 1, short last High phase of the forwarded clock | Macro HAS v0.6 section 4.7 and 5.2: the last sample before a stop is not valid; software clears gpio_out_en before PHY_RST. No RTL change |
| Bench note 2, extra EoT sync error | Macro HAS v0.6 section 4.5 note (core behaviour) |
| Deskew burst codes | Macro HAS v0.6 section 4.7 and 5.2: 001, then 111, then 010; FPGA decoder reading |
