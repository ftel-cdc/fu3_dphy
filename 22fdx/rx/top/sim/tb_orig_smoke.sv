//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Description     : Bench of the DPHY-RX macro: VCS smoke test of the original TN1 models
//                   digital/fpga/exp1/dphy_line_gen.sv and afe_model.sv (unchanged), testbench only.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//------------------------------------------------------------------------------
// The original line generator drives the original afe_model (4 lanes, 400 Mb/s); the bench enables the
// HS-RX and the termination of each lane while the model sees HS (no receiver core). A bit receiver here
// samples afe hs_bit on both edges of the DDR clock, finds the sync byte 0xB8 after HS-0 and compares the
// bytes of each burst with the payload sent (the trail adds bytes after the payload: ignored). It also
// checks the line state of afe_model against the generator truth. Prints "SMOKE PASS" or "SMOKE FAIL".
// The enable report of afe_model is meaningless here (the bench enables at HS, not at LP-00).
`timescale 1ns/1ps
module tb_orig_smoke;
  localparam int NL = 4;
  typedef byte unsigned bq_t [$];

  logic          clk_p, clk_n, cl_hs_truth;
  logic [NL-1:0] d_p, d_n, hs_truth;
  logic [NL-1:0] lp_dp, lp_dn, hs_bit, in_hs;
  logic          cl_lp_dp, cl_lp_dn, cl_hs_clk, cl_in_hs;
  logic [NL-1:0] hs_en, term_en;
  logic          cl_hs_en, cl_term_en;
  int            n_err = 0, state_err = 0;

  dphy_line_gen #(.NL(NL)) u_gen (.clk_p(clk_p), .clk_n(clk_n), .d_p(d_p), .d_n(d_n), .hs_truth(hs_truth),
                                  .cl_hs_truth(cl_hs_truth));
  afe_model #(.NL(NL)) u_afe (.clk_p(clk_p), .clk_n(clk_n), .d_p(d_p), .d_n(d_n), .hs_en(hs_en), .term_en(term_en),
                              .cl_hs_en(cl_hs_en), .cl_term_en(cl_term_en), .lp_dp(lp_dp), .lp_dn(lp_dn),
                              .hs_bit(hs_bit), .cl_lp_dp(cl_lp_dp), .cl_lp_dn(cl_lp_dn), .cl_hs_clk(cl_hs_clk),
                              .in_hs(in_hs), .cl_in_hs(cl_in_hs));
  assign hs_en      = in_hs;
  assign term_en    = in_hs;
  assign cl_hs_en   = cl_in_hs;
  assign cl_term_en = cl_in_hs;

  string       rx_s [NL][$];
  string       tx_s [NL][$];
  for (genvar l = 0; l < NL; l++) begin : g_rx
    logic [15:0] sh = '0;
    int          nb = 0;
    bit          locked = 1'b0;
    string       cur = "";
    always @(cl_hs_clk) if (in_hs[l]) begin
      sh = {hs_bit[l], sh[15:1]};
      if (!locked) begin
        if (sh == 16'hB800) begin
          locked = 1'b1;
          nb     = 0;
        end
      end else begin
        nb++;
        if (nb % 8 == 0) cur = {cur, $sformatf("%02x", sh[15:8])};
      end
    end
    always @(negedge in_hs[l]) if ($realtime > 0) begin
      rx_s[l].push_back(cur);
      cur    = "";
      locked = 1'b0;
      sh     = '0;
    end
    always @(hs_truth[l]) begin
      #0.002;
      if (in_hs[l] !== hs_truth[l]) state_err++;
    end
  end
  always @(cl_hs_truth) begin
    #0.002;
    if (cl_in_hs !== cl_hs_truth) state_err++;
  end

  initial begin
    bq_t bytes [NL];
    real ui;
    ui = 2.5;                 // 400 Mb/s
    u_gen.ui = ui;
    u_afe.ui = ui;
    u_gen.t_hs_prepare = (40.0 + 4.0 * ui + 85.0 + 6.0 * ui) / 2.0;
    u_gen.t_hs_zero    = 1.2 * (145.0 + 10.0 * ui) - u_gen.t_hs_prepare;
    u_gen.t_hs_trail   = 1.2 * 70.0;
    #100;
    u_gen.start_clock();
    #2000;
    for (int k = 0; k < 6; k++) begin
      for (int l = 0; l < NL; l++) begin
        string s;
        s        = "";
        bytes[l] = {};
        for (int i = 0; i < 1 + 7 * k + l; i++) begin
          bytes[l].push_back(byte'($urandom_range(0, 255)));
          s = {s, $sformatf("%02x", bytes[l][i])};
        end
        tx_s[l].push_back(s);
      end
      u_gen.burst(k, bytes);
    end
    #500;
    for (int l = 0; l < NL; l++) begin
      if (rx_s[l].size() != tx_s[l].size()) begin
        $display("SMOKE lane %0d: %0d bursts received, %0d sent", l, rx_s[l].size(), tx_s[l].size());
        n_err++;
      end else
        foreach (tx_s[l][k])
          if (rx_s[l][k].len() < tx_s[l][k].len() || rx_s[l][k].substr(0, tx_s[l][k].len() - 1) != tx_s[l][k]) begin
            $display("SMOKE lane %0d burst %0d: sent %s, received %s", l, k, tx_s[l][k], rx_s[l][k]);
            n_err++;
          end
    end
    u_afe.report();
    $display("SMOKE DONE: %0d bursts, payload errors %0d, AFE line-state errors %0d", u_gen.n_bursts, n_err, state_err);
    $display("SMOKE %s", (n_err == 0 && state_err == 0 && u_gen.n_bursts == 6) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
