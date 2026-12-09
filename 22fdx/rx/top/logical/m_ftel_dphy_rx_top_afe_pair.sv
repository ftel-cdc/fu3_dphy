//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Module          : m_ftel_dphy_rx_top_afe_pair
// Description     : AFE Pair (Block No. 1 of the macro), mockup of release R1: the two bond pads of
//                   one lane and the AFE placeholder. Sign-off view (define FTEL_SIGNOFF): two
//                   analog IO pads of the SoC IO library, whose cell name comes from the local
//                   environment through the define FTEL_PAD_ANA_CELL, carry the lines to two analog
//                   nets. Simulation and lint view: the pads connect straight to the analog nets.
//                   Both views instantiate m_ftel_dphy_rx_top_afe_core, the black box of the PD
//                   flow or the behavioural model of the bench.
// Parent          : m_ftel_dphy_rx_top_wrap
// HAS             : draft v0.5, §2, Table 2-1, §4.3, §5.3, Table 5-2 (HAS of the macro)
// Clock domains   : none (analog lines; the AFE signals keep the domains of Table 5-2)
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : T2
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Draft against HAS of the macro v0.5; open items at their defaults.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
`timescale 1ns/1ps
module m_ftel_dphy_rx_top_afe_pair #(
  // 1: clock lane, 0: data lane (HAS §4.3)
  parameter int PARA_CLOCK_LANE = 0
) (
  // ---- bond pads of the lane (analog) ----
  // The pads are inout analog lines (Table 5-1), so this block and the wrapper carry the only
  // inout ports and wire nets of the macro (rtl_rule P11 and R7 are written for the core).
  inout  wire  io_pad_p,
  inout  wire  io_pad_n,
  // ---- control, from the receiver core (Table 5-2) ----
  input  logic i_hs_en,
  input  logic i_term_en,
  input  logic i_dly_tap,
  // ---- outputs to the receiver core (Table 5-2) ----
  output logic o_lp_dp,
  output logic o_lp_dn,
  output logic o_hs
);

  // Analog nets between the pads and the AFE (HAS §4.3: they stay inside the macro). They are
  // nets, not variables, because the pad cell drives them through an inout pin.
  wire w_ana_p;
  wire w_ana_n;

`ifdef FTEL_SIGNOFF
  // HAS §4.3, R1 mockup, sign-off view: two analog IO pads of the SoC IO library. The cell name
  // never appears in the design sources: FTEL_PAD_ANA_CELL is defined by the PD filelist from the
  // local environment. Only the pad and the core-side analog pin are connected, as the SoC pad
  // code does for its analog pads; the other pins of the cell are left out. The instances are
  // named u_dont_touch_* so that synthesis keeps them (HAS Appendix A, P5).
  `FTEL_PAD_ANA_CELL u_dont_touch_pad_p (
    .PAD    (io_pad_p),
    .DATA_B (w_ana_p)
  );

  // HAS §4.3: the pad of line N, as line P above.
  `FTEL_PAD_ANA_CELL u_dont_touch_pad_n (
    .PAD    (io_pad_n),
    .DATA_B (w_ana_n)
  );
`else
  // HAS §4.3, simulation and lint view: the pads connect straight to the analog nets.
  assign w_ana_p = io_pad_p;
  assign w_ana_n = io_pad_n;
`endif

  // HAS §4.3, Table 5-2: the AFE placeholder of the lane, kept by synthesis as u_dont_touch_*
  // (HAS Appendix A, P5); a black box in the PD flow, the bench's model in simulation.
  m_ftel_dphy_rx_top_afe_core #(
    .PARA_CLOCK_LANE (PARA_CLOCK_LANE)
  ) u_dont_touch_afe_core (
    .i_ana_p   (w_ana_p),
    .i_ana_n   (w_ana_n),
    .i_hs_en   (i_hs_en),
    .i_term_en (i_term_en),
    .i_dly_tap (i_dly_tap),
    .o_lp_dp   (o_lp_dp),
    .o_lp_dn   (o_lp_dn),
    .o_hs      (o_hs)
  );

endmodule
