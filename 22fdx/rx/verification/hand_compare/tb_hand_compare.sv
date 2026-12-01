//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-01
// Description     : Differential testbench of S5 (verification/PLAN_CFG_STATUS.md section 9). Side A is the
//                   imported unit m_ftel_dphy_rx_cfg_status (digital/logical/); side B is hc_b_dut:
//                   hand_adapter.sv (the hand-written Block No. 8) or b_unit.sv (the unit itself or a mutant
//                   copy, for the controls).
//
//                   One sequencer applies each operation to both sides. An APB transfer runs on each side
//                   with its own APB3 manager that waits for pready, so a subordinate of two cycles and one
//                   of three both complete; the sequencer waits for both, then settles HC_SETTLE cycles
//                   before it compares and goes on. Every APB read (prdata, pslverr), every cfg_* port after
//                   each operation and the full register snapshots are compared bit for bit; each difference
//                   is one "HC MISMATCH" line, read by compare.py with the pre-registered expected_diff.json.
//
//                   Stimulus respects what both versions of the HAS (4.10) say the receiver core does, so
//                   that a difference is never made by an illegal input:
//                   - phy_core_rst High clears every source toggle at once, and no toggle moves while it is
//                     High;
//                   - a disabled lane (dl_enable_x or cl_enable Low) has the three toggles of its Block No. 4
//                     cleared to 0 HC_LANE_CLR cycles after the enable falls, while the destination clear of
//                     4.10 (enables through 2 flops and a register, about 3 cycles) already holds; the race
//                     of the two clears in the same cycle is out of reach here (class X); no toggle moves on
//                     a disabled lane, and cl_abort moves only while cl_enable is High;
//                   - toggles move one at a time, HC_SETTLE cycles apart; lane states take the codes of Table
//                     6-3.
//                   Context tags of each observation: reset_value (the register, or the register behind the
//                   port, has not been written since the last release of presetn) or written (it has),
//                   after_presetn (the snapshot right after a release of presetn), presetn_toggle_high (that
//                   snapshot, when phy_core_rst was Low and a source toggle was 1 at the release), unaligned
//                   (paddr[1:0] not 0; information only, no entry of expected_diff.json uses it).
//
//                   Defines: HC_N, HC_W (configuration). Plusargs: +seed=<n> (default 1), +ops=<n> (default
//                   3000), +tag=<text> (printed in the HC CONFIG line: which side B, which mutant).
//------------------------------------------------------------------------------
`timescale 1ns/1ps

module tb_hand_compare;

  localparam int N     = `HC_N;
  localparam int W     = `HC_W;
  localparam int SEL   = (N > 2) ? 2 : 1;
  localparam int K     = 12;      // HC_SETTLE: settle cycles after every operation
  localparam int LCLR  = 6;       // HC_LANE_CLR: cycles from an enable fall to the clear of the Block No. 4 toggles
  localparam int NWORD = 32;      // 128 bytes of address space
  localparam int SNAP  = 25;      // operations between two full snapshots

  // bits of CFG_LANE that hold state at N lanes (Table 6-2: lane_map 7:0, log2(N) bits per field; lane_pol 11:8)
  function automatic logic [31:0] lane_live();
    logic [31:0] m = '0;
    for (int x = 0; x < N; x++) begin
      for (int b = 0; b < ((N > 1) ? $clog2(N) : 0); b++) m[2*x + b] = 1'b1;
      m[8 + x] = 1'b1;
    end
    return m;
  endfunction
  localparam logic [31:0] LANE_DEAD = 32'h0000_0FFF & ~lane_live();

  logic clk = 1'b0;
  always #5 clk = ~clk;

  // ---- shared inputs ----
  logic                rst_n;
  logic [3:0]          sts_cl_state;
  logic [N*5-1:0]      sts_dl_state;
  // toggles: 0 errsoths, 1 errsotsynchs, 2 erreotsync, 3 hs_rx_timeout, 4 erresc, 5 esc_timeout
  logic [5:0][N-1:0]   tgl;
  logic                tgl_cl_abort;
  logic                phy_core_rst;
  logic                cl_enable;
  logic [N-1:0]        dl_enable;

  // ---- APB and outputs of each side ----
  logic                a_psel, a_penable, a_pwrite, b_psel, b_penable, b_pwrite;
  logic [6:0]          a_paddr, b_paddr;
  logic [31:0]         a_pwdata, b_pwdata, a_prdata, b_prdata;
  logic                a_pready, b_pready, a_pslverr, b_pslverr;
  logic [7:0]          a_hs_settle, b_hs_settle, a_clk_settle, b_clk_settle;
  logic [15:0]         a_tinit, b_tinit;
  logic [19:0]         a_hs_rx_to, b_hs_rx_to, a_esc_to, b_esc_to;
  logic [5:0]          a_eot_skip, b_eot_skip;
  logic [N*SEL-1:0]    a_lane_map, b_lane_map;
  logic [N-1:0]        a_lane_pol, b_lane_pol;

  m_ftel_dphy_rx_cfg_status #(
    .PARA_NUM_LANES (N), .PARA_CNT_WIDTH (W), .PARA_LANE_SEL_W (SEL)
  ) u_a (
    .i_clk_apb (clk), .i_rst_n_apb (rst_n),
    .i_apb_psel (a_psel), .i_apb_penable (a_penable), .i_apb_pwrite (a_pwrite), .i_apb_paddr (a_paddr),
    .i_apb_pwdata (a_pwdata), .o_apb_prdata (a_prdata), .o_apb_pready (a_pready), .o_apb_pslverr (a_pslverr),
    .o_cfg_hs_settle_cyc (a_hs_settle), .o_cfg_clk_settle_cyc (a_clk_settle), .o_cfg_tinit_cyc (a_tinit),
    .o_cfg_hs_rx_timeout_cyc (a_hs_rx_to), .o_cfg_esc_timeout_cyc (a_esc_to), .o_cfg_eot_skip_bytes (a_eot_skip),
    .o_cfg_lane_map (a_lane_map), .o_cfg_lane_pol (a_lane_pol),
    .i_sts_cl_state (sts_cl_state), .i_sts_dl_state (sts_dl_state),
    .i_sts_errsoths_tgl (tgl[0]), .i_sts_errsotsynchs_tgl (tgl[1]), .i_sts_erreotsync_tgl (tgl[2]),
    .i_sts_hs_rx_timeout_tgl (tgl[3]), .i_sts_erresc_tgl (tgl[4]), .i_sts_esc_timeout_tgl (tgl[5]),
    .i_sts_cl_abort_tgl (tgl_cl_abort),
    .i_phy_core_rst (phy_core_rst), .i_cl_enable (cl_enable), .i_dl_enable (dl_enable)
  );

  hc_b_dut #(
    .PARA_NUM_LANES (N), .PARA_CNT_WIDTH (W), .PARA_LANE_SEL_W (SEL)
  ) u_b (
    .i_clk_apb (clk), .i_rst_n_apb (rst_n),
    .i_apb_psel (b_psel), .i_apb_penable (b_penable), .i_apb_pwrite (b_pwrite), .i_apb_paddr (b_paddr),
    .i_apb_pwdata (b_pwdata), .o_apb_prdata (b_prdata), .o_apb_pready (b_pready), .o_apb_pslverr (b_pslverr),
    .o_cfg_hs_settle_cyc (b_hs_settle), .o_cfg_clk_settle_cyc (b_clk_settle), .o_cfg_tinit_cyc (b_tinit),
    .o_cfg_hs_rx_timeout_cyc (b_hs_rx_to), .o_cfg_esc_timeout_cyc (b_esc_to), .o_cfg_eot_skip_bytes (b_eot_skip),
    .o_cfg_lane_map (b_lane_map), .o_cfg_lane_pol (b_lane_pol),
    .i_sts_cl_state (sts_cl_state), .i_sts_dl_state (sts_dl_state),
    .i_sts_errsoths_tgl (tgl[0]), .i_sts_errsotsynchs_tgl (tgl[1]), .i_sts_erreotsync_tgl (tgl[2]),
    .i_sts_hs_rx_timeout_tgl (tgl[3]), .i_sts_erresc_tgl (tgl[4]), .i_sts_esc_timeout_tgl (tgl[5]),
    .i_sts_cl_abort_tgl (tgl_cl_abort),
    .i_phy_core_rst (phy_core_rst), .i_cl_enable (cl_enable), .i_dl_enable (dl_enable)
  );

  // ---- clocking: inputs sampled just before the edge (APB), outputs 1 ns after it ----
  clocking cba @(posedge clk);
    default input #1step output #1;
    output a_psel, a_penable, a_pwrite, a_paddr, a_pwdata;
    input  a_prdata, a_pready, a_pslverr;
  endclocking
  clocking cbb @(posedge clk);
    default input #1step output #1;
    output b_psel, b_penable, b_pwrite, b_paddr, b_pwdata;
    input  b_prdata, b_pready, b_pslverr;
  endclocking
  clocking cbs @(posedge clk);
    default input #1step output #1;
    output rst_n, sts_cl_state, sts_dl_state, tgl, tgl_cl_abort, phy_core_rst, cl_enable, dl_enable;
  endclocking

  // ---- bookkeeping ----
  int unsigned seed = 1, nops = 3000;
  string       tag = "none";
  int          op_i, mism, errors;
  string       op_kind;
  bit          written [NWORD];
  logic [31:0] last_wr [NWORD];   // last data written to each word since the last release of presetn
  bit          after_presetn;
  bit          presetn_tgl_high;  // phy_core_rst Low and a source toggle at 1 at the last release of presetn
  int          cov [string];
  logic [31:0] a_sticky_last;

  function automatic string reg_name(int w);
    case (w)
      0: return "CFG_HS_SETTLE";      1: return "CFG_CLK_SETTLE";     2: return "CFG_TINIT";
      3: return "CFG_HS_RX_TIMEOUT";  4: return "CFG_ESC_TIMEOUT";    5: return "CFG_EOT_SKIP";
      6: return "CFG_LANE";           7: return "STS_STATE";          8: return "STS_STICKY";
      9: return "CNT_ERRSOTHS";       10: return "CNT_ERRSOTSYNCHS";  11: return "CNT_ERREOTSYNC";
      12: return "CNT_HS_RX_TIMEOUT"; 13: return "CNT_ERRESC";        14: return "CNT_ESC_TIMEOUT";
      15: return "CNT_CL_ABORT";
      default: return $sformatf("UNMAPPED@0x%02h", w * 4);
    endcase
  endfunction

  function automatic string ctx_of(int w);
    string s = "any";
    s = {s, written[w] ? "+written" : "+reset_value"};
    if (after_presetn) s = {s, "+after_presetn"};
    if (after_presetn && presetn_tgl_high) s = {s, "+presetn_toggle_high"};
    return s;
  endfunction

  function automatic void bump(string name);
    if (cov.exists(name)) cov[name]++; else cov[name] = 1;
  endfunction

  function automatic void cmp(string target, logic [31:0] a, logic [31:0] b, string ctx, logic [6:0] addr);
    if (a !== b) begin
      mism++;
      $display("HC MISMATCH op=%0d kind=%s target=%s xor=%08h a=%08h b=%08h ctx=%s addr=%02h",
               op_i, op_kind, target, a ^ b, a, b, ctx, addr);
    end
  endfunction

  // ---- APB3 manager of each side: setup, access, wait for pready (at most 16 cycles) ----
  task automatic apb_a(input bit wr, input logic [6:0] addr, input logic [31:0] data,
                       output logic [31:0] rdata, output logic slverr, output bit timeout);
    int n = 0;
    cba.a_psel <= 1'b1; cba.a_penable <= 1'b0; cba.a_pwrite <= wr; cba.a_paddr <= addr; cba.a_pwdata <= data;
    @(cba);
    cba.a_penable <= 1'b1;
    @(cba);
    while (cba.a_pready !== 1'b1 && n < 16) begin @(cba); n++; end
    timeout = (n >= 16);
    rdata = cba.a_prdata; slverr = cba.a_pslverr;
    cba.a_psel <= 1'b0; cba.a_penable <= 1'b0;
  endtask

  task automatic apb_b(input bit wr, input logic [6:0] addr, input logic [31:0] data,
                       output logic [31:0] rdata, output logic slverr, output bit timeout);
    int n = 0;
    cbb.b_psel <= 1'b1; cbb.b_penable <= 1'b0; cbb.b_pwrite <= wr; cbb.b_paddr <= addr; cbb.b_pwdata <= data;
    @(cbb);
    cbb.b_penable <= 1'b1;
    @(cbb);
    while (cbb.b_pready !== 1'b1 && n < 16) begin @(cbb); n++; end
    timeout = (n >= 16);
    rdata = cbb.b_prdata; slverr = cbb.b_pslverr;
    cbb.b_psel <= 1'b0; cbb.b_penable <= 1'b0;
  endtask

  task automatic settle(int k);
    repeat (k) @(cbs);
  endtask

  // every cfg_* port of both sides, after an operation has settled
  task automatic cmp_ports();
    cmp("PORT:cfg_hs_settle_cyc",     32'(a_hs_settle),  32'(b_hs_settle),  ctx_of(0), 7'h00);
    cmp("PORT:cfg_clk_settle_cyc",    32'(a_clk_settle), 32'(b_clk_settle), ctx_of(1), 7'h04);
    cmp("PORT:cfg_tinit_cyc",         32'(a_tinit),      32'(b_tinit),      ctx_of(2), 7'h08);
    cmp("PORT:cfg_hs_rx_timeout_cyc", 32'(a_hs_rx_to),   32'(b_hs_rx_to),   ctx_of(3), 7'h0C);
    cmp("PORT:cfg_esc_timeout_cyc",   32'(a_esc_to),     32'(b_esc_to),     ctx_of(4), 7'h10);
    cmp("PORT:cfg_eot_skip_bytes",    32'(a_eot_skip),   32'(b_eot_skip),   ctx_of(5), 7'h14);
    cmp("PORT:cfg_lane_map",          32'(a_lane_map),   32'(b_lane_map),   ctx_of(6), 7'h18);
    cmp("PORT:cfg_lane_pol",          32'(a_lane_pol),   32'(b_lane_pol),   ctx_of(6), 7'h18);
  endtask

  // one APB transfer on both sides, compared, then settle and the ports
  task automatic xfer(bit wr, logic [6:0] addr, logic [31:0] data);
    logic [31:0] ra, rb;
    logic        sa, sb;
    bit          ta, tb;
    int          w = addr[6:2];
    string       ctx = {ctx_of(w), (addr[1:0] != 2'b00) ? "+unaligned" : ""};
    fork
      apb_a(wr, addr, data, ra, sa, ta);
      apb_b(wr, addr, data, rb, sb, tb);
    join
    if (ta || tb) begin
      errors++;
      $display("HC ERROR op=%0d kind=%s apb_timeout a=%0d b=%0d addr=%02h", op_i, op_kind, ta, tb, addr);
    end
    if (!wr) begin
      cmp({"REG:", reg_name(w)}, ra, rb, ctx, addr);
      bump(w < 16 ? {"read_", reg_name(w)} : "read_unmapped");
      if (addr[1:0] != 2'b00) bump("read_unaligned");
      if (w == 6)           // reach and values of the CFG_LANE bits (observation only: no random draw)
        for (int b = 0; b < 12; b++) begin
          if (written[6] && last_wr[6][b]) bump($sformatf("cfg_lane_b%0d_set_read", b));
          if (ra[b] === 1'b1) bump($sformatf("cfg_lane_b%0d_read_one_a", b));
          if (rb[b] === 1'b1) bump($sformatf("cfg_lane_b%0d_read_one_b", b));
        end
      if (w == 8) begin
        a_sticky_last = ra;
        for (int f = 0; f < 6; f++) if (ra[4*f +: 4] != 0) bump($sformatf("sticky_k%0d", f));
        if (ra[24]) bump("sticky_cl_abort");
      end
      if (w >= 9 && w <= 15)
        for (int x = 0; x < ((w == 15) ? 1 : N); x++)
          if (ra[8*x +: 8] == 8'((1 << W) - 1)) bump({"sat_", reg_name(w)});
    end else begin
      bump(w < 16 ? {"write_", reg_name(w)} : "write_unmapped");
      if (addr[1:0] != 2'b00) bump("write_unaligned");
      if (w == 8 && (data & a_sticky_last) != 0) bump("w1c_on_set_flag");
      if (w == 6 && (data & LANE_DEAD) != 0) bump("lane_dead_bits_written");
      written[w] = 1'b1;
      last_wr[w] = data;
    end
    cmp("APB:pslverr", 32'(sa), 32'(sb), ctx, addr);
    settle(K);
    cmp_ports();
  endtask

  // ---- address and data choices ----
  function automatic logic [6:0] pick_addr();
    int r = $urandom_range(0, 99);
    if (r < 70) return 7'($urandom_range(0, 15) * 4);
    if (r < 85) return 7'($urandom_range(16, 31) * 4);
    return 7'($urandom_range(0, 31) * 4 + $urandom_range(1, 3));
  endfunction

  function automatic logic [31:0] pick_data(logic [6:0] addr);
    int r = $urandom_range(0, 99);
    if (addr[6:2] == 8 && r < 50) return (r < 25) ? 32'hFFFF_FFFF : (32'd1 << $urandom_range(0, 24));
    if (r < 60) return $urandom;
    if (r < 75) return 32'hFFFF_FFFF;
    if (r < 85) return 32'h0;
    return 32'd1 << $urandom_range(0, 31);
  endfunction

  function automatic bit lane_on(int x);
    return cl_enable && dl_enable[x];
  endfunction

  // ---- operations ----
  task automatic op_write();
    logic [6:0] a = pick_addr();
    xfer(1'b1, a, pick_data(a));
  endtask

  task automatic op_read();
    xfer(1'b0, pick_addr(), $urandom);
  endtask

  // flip one toggle, each flip settled: 1 to 3 times, or in 1 of 5 operations 2^W + 2 times (saturation)
  task automatic op_toggle();
    int kind = $urandom_range(0, 6);
    int x    = $urandom_range(0, N - 1);
    int reps = ($urandom_range(0, 4) == 0) ? (1 << W) + 2 : $urandom_range(1, 3);
    logic [5:0][N-1:0] t;
    if (kind == 6 ? !cl_enable : !lane_on(x)) begin settle(K); return; end
    for (int r = 0; r < reps; r++) begin
      if (kind == 6) begin
        cbs.tgl_cl_abort <= ~tgl_cl_abort;
        bump("toggle_cl_abort");
      end else begin
        t = tgl;
        t[kind][x] = ~t[kind][x];
        cbs.tgl <= t;
        bump($sformatf("toggle_k%0d_lane%0d", kind, x));
      end
      settle(K);
    end
    cmp_ports();
  endtask

  task automatic op_state();
    logic [N*5-1:0] d;
    for (int x = 0; x < N; x++) d[5*x +: 5] = 5'($urandom_range(0, 16));
    cbs.sts_cl_state <= 4'($urandom_range(0, 10));
    cbs.sts_dl_state <= d;
    settle(K);
    cmp_ports();
  endtask

  // enables; the Block No. 4 toggles of a disabled lane are cleared HC_LANE_CLR cycles later, as the core does
  task automatic op_enable();
    bit                cl = ($urandom_range(0, 9) < 8);
    logic [N-1:0]      dl;
    logic [5:0][N-1:0] t;
    bit                clr = 1'b0;
    for (int x = 0; x < N; x++) dl[x] = ($urandom_range(0, 9) < 8);
    if (!cl && cl_enable) bump("cl_disable");
    if ((dl_enable & ~dl) != 0) bump("dl_disable");
    if ((~dl_enable & dl) != 0 || (cl && !cl_enable)) bump("enable_rise");
    cbs.cl_enable <= cl;
    cbs.dl_enable <= dl;
    settle(LCLR);
    t = tgl;
    for (int x = 0; x < N; x++)
      if (!(cl && dl[x])) for (int k = 0; k < 3; k++) if (t[k][x]) begin t[k][x] = 1'b0; clr = 1'b1; end
    if (clr) begin
      bump("lane_disable_clears_toggle");
      cbs.tgl <= t;
    end
    settle(K);
    cmp_ports();
  endtask

  // phy_core_rst pulse: the core clears every source toggle at once
  task automatic op_core_rst();
    if (tgl != '0 || tgl_cl_abort) bump("core_rst_clears_toggle");
    bump("core_rst");
    cbs.phy_core_rst <= 1'b1;
    cbs.tgl          <= '0;
    cbs.tgl_cl_abort <= 1'b0;
    settle($urandom_range(1, 6));
    cbs.phy_core_rst <= 1'b0;
    settle(K);
    cmp_ports();
  endtask

  // full snapshot: the 16 registers and one unmapped word
  task automatic snapshot();
    for (int w = 0; w < 16; w++) xfer(1'b0, 7'(w * 4), $urandom);
    xfer(1'b0, 7'($urandom_range(16, 31) * 4), $urandom);
  endtask

  // presetn pulse, with phy_core_rst High across the release in 3 of 10; then the snapshot after_presetn and
  // the clearing write 0xFFFF_FFFF to STS_STICKY
  task automatic op_presetn();
    bit hold = ($urandom_range(0, 9) < 3);
    if (hold) begin
      bump("presetn_with_core_rst_high");
      cbs.phy_core_rst <= 1'b1;
      cbs.tgl          <= '0;
      cbs.tgl_cl_abort <= 1'b0;
      settle(K);
    end else if (tgl != '0 || tgl_cl_abort) begin
      bump("presetn_with_toggle_high");
    end
    cbs.rst_n <= 1'b0;
    settle($urandom_range(1, 6));
    cbs.rst_n <= 1'b1;
    presetn_tgl_high = !phy_core_rst && (tgl != '0 || tgl_cl_abort);
    for (int w = 0; w < NWORD; w++) begin written[w] = 1'b0; last_wr[w] = '0; end
    settle(K);
    after_presetn = 1'b1;
    op_kind = "snapshot_after_presetn";
    snapshot();
    after_presetn = 1'b0;
    if (hold) begin
      cbs.phy_core_rst <= 1'b0;
      settle(K);
    end
    op_kind = "presetn_clear";
    xfer(1'b1, 7'h20, 32'hFFFF_FFFF);
  endtask

  // ---- sequencer ----
  initial begin
    void'($value$plusargs("seed=%d", seed));
    void'($value$plusargs("ops=%d", nops));
    void'($value$plusargs("tag=%s", tag));
    process::self().srandom(seed);
    $display("HC CONFIG N=%0d W=%0d SEED=%0d OPS=%0d SETTLE=%0d TAG=%s", N, W, seed, nops, K, tag);
    a_psel = 0; a_penable = 0; a_pwrite = 0; a_paddr = 0; a_pwdata = 0;
    b_psel = 0; b_penable = 0; b_pwrite = 0; b_paddr = 0; b_pwdata = 0;
    rst_n = 1'b0; phy_core_rst = 1'b1; cl_enable = 1'b0; dl_enable = '0;
    tgl = '0; tgl_cl_abort = 1'b0; sts_cl_state = '0; sts_dl_state = '0;
    a_sticky_last = '0;
    presetn_tgl_high = 1'b0;
    for (int w = 0; w < NWORD; w++) last_wr[w] = '0;
    repeat (5) @(cbs);
    cbs.rst_n <= 1'b1;
    settle(K);
    op_i = 0;
    after_presetn = 1'b1;
    op_kind = "snapshot_after_presetn";
    snapshot();
    after_presetn = 1'b0;
    op_kind = "presetn_clear";
    xfer(1'b1, 7'h20, 32'hFFFF_FFFF);
    cbs.phy_core_rst <= 1'b0;
    cbs.cl_enable    <= 1'b1;
    cbs.dl_enable    <= '1;
    settle(K);
    for (op_i = 1; op_i <= nops; op_i++) begin
      automatic int r = $urandom_range(0, 99);
      if (op_i % SNAP == 0) begin op_kind = "snapshot"; bump("op_snapshot"); snapshot(); end
      else if (r < 25) begin op_kind = "write";    bump("op_write");    op_write();    end
      else if (r < 50) begin op_kind = "read";     bump("op_read");     op_read();     end
      else if (r < 75) begin op_kind = "toggle";   bump("op_toggle");   op_toggle();   end
      else if (r < 82) begin op_kind = "state";    bump("op_state");    op_state();    end
      else if (r < 92) begin op_kind = "enable";   bump("op_enable");   op_enable();   end
      else if (r < 97) begin op_kind = "core_rst"; bump("op_core_rst"); op_core_rst(); end
      else             begin op_kind = "presetn";  bump("op_presetn");  op_presetn();  end
    end
    foreach (cov[name]) $display("HC COV %s %0d", name, cov[name]);
    $display("HC DONE ops=%0d mismatches=%0d errors=%0d", nops, mism, errors);
    $finish;
  end

endmodule
