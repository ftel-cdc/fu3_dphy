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
// Description     : Bench of the DPHY-RX macro m_ftel_dphy_rx_top_wrap (HAS top v0.5): top, pin
//                   connections, bring-up and the tests V1 to V7 of chapter 8.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//------------------------------------------------------------------------------
// The macro is driven by its pins only (Table 5-1): the pads by dphy_line_gen (a D-PHY v1.1 transmitter at
// logic levels) through the AFE placeholder model of the simulation view, pll_clk at 400 MHz, rst_n, the
// SPI by spi_bfm; the GPIO pins are read by gpio_dec as the FPGA reads them. The bench reads no design
// signal: its only views inside the macro are the AFE placeholder models (bench code), which publish
// the AFE enables in tb_afe_pkg.
// Plusargs:
//   +TEST=v1|v2|v3|v4|v5|v6|v7|ev  test (see the task of each)
//   +MAP=1                         v4 with CFG_LANE.lane_map 0x1B (logical lane x on physical lane 3 - x)
//   +RATE=<Mb/s>                   line rate (default 400)
//   +LANES=1|2|4                   data lanes enabled (v4; default 4)
//   +HS_SETTLE= +CLK_SETTLE= +EOT_SKIP=   fields of the rate, from cfg_for_rate.py (run.sh passes them)
//   +TINIT=<cycles>                tinit_cyc written at bring-up (default 2000 = 10 us; reset value 20000)
//   +LENS=<n,n,...>                payload bytes per lane of the bursts of v4 (default below)
//   +TIMEOUT_US=<us>               simulation limit (default 4000)
//   +VERBOSE=1                     SPI frames and decoded bursts
// Every check prints "PASS [Vx...] ..." or "FAIL [Vx...] ..."; the last line is
// "TB RESULT <test> PASS|FAIL (<n> checks, <m> failed)".
`timescale 1ns/1ps
module tb_top;
  import tb_dec_pkg::*;
  localparam int NL = 4;
  typedef byte unsigned bq_t [$];

  // ---- register byte addresses (Table 6-1)
  localparam int A_ID = 'h000, A_PPI_CTRL = 'h004, A_PHY_RST = 'h008, A_GPIO_CTRL = 'h00C, A_PPI_STATUS = 'h010,
                 A_PPI_ESC = 'h014, A_HS_SETTLE = 'h080, A_CLK_SETTLE = 'h084, A_TINIT = 'h088, A_HS_RX_TO = 'h08C,
                 A_ESC_TO = 'h090, A_EOT_SKIP = 'h094, A_LANE = 'h098, A_STATE = 'h09C, A_STICKY = 'h0A0,
                 A_CNT_SOT = 'h0A4, A_CNT_SOTSYNC = 'h0A8, A_CNT_EOTSYNC = 'h0AC, A_CNT_HSTO = 'h0B0,
                 A_CNT_ESC = 'h0B4, A_CNT_ESCTO = 'h0B8, A_CNT_CLAB = 'h0BC;
  localparam int K_NORMAL = 0, K_SOTERR = 1, K_SYNCERR = 2, K_DESKEW = 3;

  // ---- clock and reset
  logic pll_clk = 1'b0;
  logic rst_n   = 1'b0;
  always #1.25 pll_clk = ~pll_clk;          // 400 MHz (Table B-1); core_clk = pll_clk / 2 inside

  // ---- line
  wire           pad_cl_p, pad_cl_n;
  wire  [NL-1:0] pad_dp, pad_dn;
  logic          g_clk_p, g_clk_n, cl_hs_truth;
  logic [NL-1:0] g_dp, g_dn, hs_truth;

  dphy_line_gen #(.NL(NL)) u_gen (
    .clk_p (g_clk_p), .clk_n (g_clk_n), .d_p (g_dp), .d_n (g_dn), .hs_truth (hs_truth), .cl_hs_truth (cl_hs_truth)
  );
  assign pad_cl_p = g_clk_p;
  assign pad_cl_n = g_clk_n;
  assign pad_dp   = g_dp;
  assign pad_dn   = g_dn;

  // ---- SPI
  logic sck, cs_n, mosi, miso, miso_oe;
  spi_bfm u_spi (.sck (sck), .cs_n (cs_n), .mosi (mosi), .miso (miso), .miso_oe (miso_oe));

  // ---- design under test, by its pins (Table 5-1)
  logic                pin_clk;
  logic [NL-1:0][7:0]  pin_data;
  logic [NL-1:0][2:0]  pin_code;
  logic [NL-1:0]       pin_stop;

  m_ftel_dphy_rx_top_wrap u_dut (
    .io_dphy_rx_top_pad_cl_p   (pad_cl_p),
    .io_dphy_rx_top_pad_cl_n   (pad_cl_n),
    .io_dphy_rx_top_pad_dp     (pad_dp),
    .io_dphy_rx_top_pad_dn     (pad_dn),
    .i_dphy_rx_top_pll_clk     (pll_clk),
    .i_dphy_rx_top_rst_n       (rst_n),
    .o_dphy_rx_top_rxbyteclkhs (pin_clk),
    .o_dphy_rx_top_lane_data   (pin_data),
    .o_dphy_rx_top_lane_code   (pin_code),
    .o_dphy_rx_top_lane_stop   (pin_stop),
    .i_dphy_rx_top_spi_sck     (sck),
    .i_dphy_rx_top_spi_cs_n    (cs_n),
    .i_dphy_rx_top_spi_mosi    (mosi),
    .o_dphy_rx_top_spi_miso    (miso),
    .o_dphy_rx_top_spi_miso_oe (miso_oe)
  );

  gpio_dec #(.NL(NL)) u_dec (.clk (pin_clk), .data (pin_data), .code (pin_code), .stop (pin_stop));

  // ---- AFE line state against the generator truth (as tb_exp1)
  int afe_state_err = 0;
  for (genvar l = 0; l < NL; l++) begin : g_state_chk
    always @(hs_truth[l]) if ($realtime > 0) begin
      #0.002;
      if (tb_afe_pkg::in_hs[l] !== hs_truth[l]) afe_state_err++;
    end
  end
  always @(cl_hs_truth) if ($realtime > 0) begin
    #0.002;
    if (tb_afe_pkg::in_hs[tb_afe_pkg::CL] !== cl_hs_truth) afe_state_err++;
  end

  // ---- result bookkeeping
  int    n_pass = 0, n_fail = 0;
  string test = "v4";

  function automatic void chk(input bit ok, input string id, input string msg);
    if (ok) begin
      n_pass++;
      $display("PASS [%s] %s", id, msg);
    end else begin
      n_fail++;
      $display("FAIL [%s] %s (at %.3f ns)", id, msg, $realtime);
    end
  endfunction

  function automatic void info(input string msg);
    $display("INFO %s", msg);
  endfunction

  // ---- register access over SPI (byte addresses)
  task automatic rd(input int a, output logic [31:0] d);
    u_spi.read(a / 4, d);
  endtask

  task automatic wr(input int a, input logic [31:0] d);
    u_spi.write(a / 4, d);
  endtask

  task automatic rdchk(input int a, input logic [31:0] exp, input string id, input string name,
                       input logic [31:0] mask = 32'hFFFF_FFFF);
    logic [31:0] d;
    rd(a, d);
    chk((d & mask) === (exp & mask), id, $sformatf("%s (0x%03h) reads 0x%08h, expected 0x%08h%s", name, a, d, exp,
                                                   (mask == 32'hFFFF_FFFF) ? "" : $sformatf(" in mask 0x%08h", mask)));
  endtask

  // ---- line rate and receiver configuration
  real rate = 400.0, ui = 2.5;
  int  hs_settle = 27, clk_settle = 33, eot_skip = 2, tinit = 2000, nlanes = 4;
  bit  lane_rev = 1'b0;     // +MAP=1: CFG_LANE.lane_map = 0x1B, logical lane x on physical lane 3 - x

  task automatic set_rate(input real r);
    rate = r;
    // half a UI rounded to the 1 ps resolution, so the bit grid stays exact (as tb_exp1)
    ui = 2.0 * (real'($rtoi(1000.0 / rate * 500.0 + 0.5)) / 1000.0);
    u_gen.ui     = ui;
    tb_afe_pkg::ui = ui;
    // line timing inside the D-PHY v1.1 ranges at this rate (as tb_exp1)
    u_gen.t_lpx         = 75.0;
    u_gen.t_hs_prepare  = (40.0 + 4.0 * ui + 85.0 + 6.0 * ui) / 2.0;
    u_gen.t_hs_zero     = 1.2 * (145.0 + 10.0 * ui) - u_gen.t_hs_prepare;
    u_gen.t_hs_trail    = 1.2 * ((8.0 * ui > 60.0 + 4.0 * ui) ? 8.0 * ui : 60.0 + 4.0 * ui);
    u_gen.t_hs_exit     = 150.0;
    u_gen.t_clk_prepare = 66.0;
    u_gen.t_clk_zero    = 360.0 - u_gen.t_clk_prepare;
    // a phase of the forwarded byte clock shorter than one DDR clock period is a glitch
    u_dec.min_phase = 2.0 * ui * 0.95;
  endtask

  // ---- payloads, expectations, scoreboard
  typedef struct {
    string hex;
    int    kind;
    int    id;
  } exp_t;
  exp_t exp_q [NL][$];
  int   burst_id = 0;

  function automatic string to_hex(input bq_t b);
    string s;
    s = "";
    foreach (b[i]) s = {s, $sformatf("%02x", b[i])};
    return s;
  endfunction

  // One burst: len[l] bytes on lane l (0: the lane stays in LP-11); kind[l] as K_*; pattern 0 counter,
  // 1 random. For K_SYNCERR and K_DESKEW the payload is replaced (see below).
  task automatic send(input int len [NL], input int kind [NL], input int pattern = 1);
    bq_t bytes [NL];
    for (int l = 0; l < NL; l++) begin
      bytes[l] = {};
      for (int i = 0; i < len[l]; i++) begin
        case (kind[l])
          K_SYNCERR: bytes[l].push_back(8'h5A);   // no window within one bit of the leader (see V5)
          K_DESKEW:  bytes[l].push_back(8'h55);   // 0101 pattern after the deskew sync
          default:   bytes[l].push_back(pattern == 0 ? byte'(i + 64 * l + 16 * burst_id) : byte'($urandom_range(0, 255)));
        endcase
      end
      case (kind[l])
        K_SOTERR:  u_gen.lead[l] = {8'h98};          // 0xB8 with bit 5 inverted: one bit error, offset kept
        K_SYNCERR: u_gen.lead[l] = {8'h5A};          // corrupted leader, more than one bit from 0xB8
        K_DESKEW:  u_gen.lead[l] = {8'hFF, 8'hFF};   // 16 ones: skew-calibration sync
        default:   u_gen.lead[l] = {};
      endcase
      if (len[l] > 0) exp_q[l].push_back('{hex: to_hex(bytes[l]), kind: kind[l], id: burst_id});
    end
    if (lane_rev) begin
      bq_t phys [NL];
      for (int l = 0; l < NL; l++) phys[NL - 1 - l] = bytes[l];
      u_gen.burst(burst_id, phys);
    end else
      u_gen.burst(burst_id, bytes);
    burst_id++;
  endtask

  task automatic send_all(input int len, input int nl, input int pattern = 1, input int uneven = 0);
    int lens [NL];
    int kinds [NL];
    for (int l = 0; l < NL; l++) begin
      lens[l]  = (l < nl) ? ((uneven != 0 && l >= nl / 2 && len > 1 && nl > 1) ? len - 1 : len) : 0;
      kinds[l] = K_NORMAL;
    end
    send(lens, kinds, pattern);
  endtask

  // The HS outputs of the core follow the line by PARA_EOT_DELAY_BYTES (32) byte clocks; wait them out.
  task automatic drain();
    #((32.0 + 24.0) * 8.0 * ui + 2000.0);
  endtask

  task automatic clear_scoreboard();
    for (int l = 0; l < NL; l++) exp_q[l] = {};
    u_dec.clear_results();
  endtask

  // Trailer bytes: the receiver core may keep trail bytes after the last payload byte (core HAS section
  // 4.6, design note on the EoT cut, Table 4-7): at most floor((THS-TRAIL + 29 ns) / byte period) -
  // eot_skip_bytes of them, each made of the trail bit (the inverse of the last payload bit). They are
  // accepted within that bound and counted; the FPGA finds the packet end from the CSI-2 word count.
  function automatic string trail_chk(input string rx, input string tx, input int max_tr, output int ntr);
    int  last;
    string tb;
    ntr = 0;
    if (rx.len() < tx.len() || (tx.len() > 0 && rx.substr(0, tx.len() - 1) != tx))
      return $sformatf("bytes %s, sent %s", rx, tx);
    if (rx.len() == tx.len()) return "";
    ntr = (rx.len() - tx.len()) / 2;
    void'($sscanf(tx.substr(tx.len() - 2, tx.len() - 1), "%h", last));
    tb = last[7] ? "00" : "ff";
    for (int i = 0; i < ntr; i++)
      if (rx.substr(tx.len() + 2 * i, tx.len() + 2 * i + 1) != tb)
        return $sformatf("trailer byte %s after the payload is not the trail value %s (bytes %s, sent %s)",
                         rx.substr(tx.len() + 2 * i, tx.len() + 2 * i + 1), tb, rx, tx);
    if (ntr > max_tr) return $sformatf("%0d trailer bytes after the payload, at most %0d allowed", ntr, max_tr);
    return "";
  endfunction

  // Compares the bursts decoded from the pins with those sent, lane by lane and in order.
  task automatic score(input string id);
    int     nerr, ntr, max_tr, n_tr_bursts, tr_max_seen;
    longint b0_lo [int], b0_hi [int];
    max_tr = $rtoi((u_gen.t_hs_trail + 29.0) / (8.0 * ui)) - eot_skip;
    if (max_tr < 0) max_tr = 0;
    n_tr_bursts = 0;
    tr_max_seen = 0;
    for (int l = 0; l < NL; l++) begin
      nerr = 0;
      if (u_dec.rx_q[l].size() != exp_q[l].size()) begin
        nerr++;
        chk(1'b0, id, $sformatf("lane %0d: %0d bursts decoded from the pins, %0d sent", l, u_dec.rx_q[l].size(), exp_q[l].size()));
      end
      for (int k = 0; k < exp_q[l].size() && k < u_dec.rx_q[l].size(); k++) begin
        burst_t r;
        exp_t   e;
        string  why;
        r   = u_dec.rx_q[l][k];
        e   = exp_q[l][k];
        why = "";
        case (e.kind)
          K_NORMAL: begin
            why = trail_chk(r.hex, e.hex, max_tr, ntr);
            if (why != "") ;
            else if (r.ncode[5] != 1 || r.ncode[6] != 0) why = $sformatf("%0d samples with code 101, %0d with 110 (expected 1 and 0)", r.ncode[5], r.ncode[6]);
            else if (r.ncode[3] != 0 || r.ncode[7] != 0) why = $sformatf("codes 011 x%0d, 111 x%0d in a normal burst", r.ncode[3], r.ncode[7]);
            else if (r.order_err != 0) why = "sync code not on the first byte, or a byte before it";
          end
          K_SOTERR: begin
            why = trail_chk(r.hex, e.hex, max_tr, ntr);
            if (why != "") ;
            else if (r.ncode[6] != 1 || r.ncode[5] != 0) why = $sformatf("%0d samples with code 110, %0d with 101 (expected 1 and 0)", r.ncode[6], r.ncode[5]);
            else if (r.order_err != 0) why = "code 110 not on the first byte";
          end
          K_SYNCERR: begin
            if (r.nbytes != 0) why = $sformatf("%0d bytes after a SoT sync error", r.nbytes);
            else if (r.ncode[3] != 1) why = $sformatf("%0d samples with code 011, expected 1", r.ncode[3]);
          end
          K_DESKEW: begin
            if (r.nbytes != 0 || r.ncode[3] != 0) why = $sformatf("%0d bytes, %0d samples of 011 in a deskew burst", r.nbytes, r.ncode[3]);
            else if (r.ncode[7] == 0) why = "no sample with code 111 (rxactivehs_x with rxskewcalhs_x)";
          end
          default: ;
        endcase
        if ((e.kind == K_NORMAL || e.kind == K_SOTERR) && ntr > 0) begin
          n_tr_bursts++;
          if (ntr > tr_max_seen) tr_max_seen = ntr;
        end
        ntr = 0;
        if (why != "") begin
          nerr++;
          if (nerr <= 5) chk(1'b0, id, $sformatf("lane %0d burst id %0d (%0d bytes sent): %s", l, e.id, e.hex.len() / 2, why));
        end
        if ((e.kind == K_NORMAL || e.kind == K_SOTERR) && r.cyc_byte0 >= 0) begin
          if (!b0_lo.exists(e.id) || r.cyc_byte0 < b0_lo[e.id]) b0_lo[e.id] = r.cyc_byte0;
          if (!b0_hi.exists(e.id) || r.cyc_byte0 > b0_hi[e.id]) b0_hi[e.id] = r.cyc_byte0;
        end
      end
      if (nerr == 0)
        chk(1'b1, id, $sformatf("lane %0d: %0d bursts decoded from the pins equal to those sent (bytes, codes 101/110/100/011/111 per Table 4-3)",
                                l, exp_q[l].size()));
    end
    info($sformatf("%s trailer bytes (core HAS Table 4-7): %0d bursts kept trailer bytes, at most %0d in a burst (bound %0d at THS-TRAIL %.1f ns, eot_skip_bytes %0d)",
                   id, n_tr_bursts, tr_max_seen, max_tr, u_gen.t_hs_trail, eot_skip));
    // lane-to-lane skew of the first byte of a burst: at most 6 byte clocks (budget of the CSI-2 controller)
    begin
      longint mx;
      mx = 0;
      foreach (b0_lo[i]) if (b0_hi[i] - b0_lo[i] > mx) mx = b0_hi[i] - b0_lo[i];
      chk(mx <= 6, id, $sformatf("first bytes of a burst on the lanes within %0d byte clocks (limit 6)", mx));
    end
  endtask

  // ---- bring-up of chapter 8: release rst_n (done at time 100 ns), configuration, enables, init_done,
  // then the transmitter (clock lane first, TCLK-PRE before the first burst).
  task automatic bringup(input int nl, input string id);
    logic [31:0] d;
    int          polls;
    wr(A_HS_SETTLE, hs_settle);
    wr(A_CLK_SETTLE, clk_settle);
    wr(A_EOT_SKIP, eot_skip);
    wr(A_TINIT, tinit);
    wr(A_LANE, lane_rev ? 32'h0000_001B : 32'h0000_00E4);
    rdchk(A_LANE, lane_rev ? 32'h0000_001B : 32'h0000_00E4, id, "CFG_LANE after configuration");
    rdchk(A_HS_SETTLE, hs_settle, id, "CFG_HS_SETTLE after configuration");
    rdchk(A_CLK_SETTLE, clk_settle, id, "CFG_CLK_SETTLE after configuration");
    rdchk(A_EOT_SKIP, eot_skip, id, "CFG_EOT_SKIP after configuration");
    rdchk(A_TINIT, tinit, id, "CFG_TINIT after configuration");
    wr(A_PPI_CTRL, {24'h0, 4'((1 << nl) - 1), 4'h1});
    polls = 0;
    do begin
      rd(A_PPI_STATUS, d);
      polls++;
    end while (d[0] !== 1'b1 && polls < 200 + tinit / 300);
    chk(d[0] === 1'b1, id, $sformatf("PPI_STATUS.init_done = 1 after %0d reads (0x%08h)", polls, d));
    u_gen.start_clock();
    #2000;
    chk(u_dec.n_pos > 4, id, $sformatf("forwarded byte clock runs after the clock lane enters HS (%0d rising edges)", u_dec.n_pos));
    u_dec.chk_edge = 1'b1;
  endtask

  function automatic void plist(input string s, ref int q [$]);
    int start, v;
    start = 0;
    q = {};
    for (int i = 0; i <= s.len(); i++)
      if (i == s.len() || s[i] == ",") begin
        if (i > start && $sscanf(s.substr(start, i - 1), "%d", v) == 1) q.push_back(v);
        start = i + 1;
      end
  endfunction

  // pins of the lanes that are not enabled: code 000, LP flags inactive (0x01), Stop Low
  task automatic chk_idle_lanes(input int nl, input string id);
    for (int l = nl; l < NL; l++) begin
      int other;
      other = 0;
      for (int c = 1; c < 8; c++) other += u_dec.hist[l][c];
      chk(other == 0 && u_dec.stop_rise[l] == 0 && pin_stop[l] === 1'b0 && pin_data[l] === 8'h01, id,
          $sformatf("disabled lane %0d: code 000 in all %0d samples, data pins 0x%02h, Stop pin %b (expected 000, 0x01, 0)",
                    l, u_dec.hist[l][0], pin_data[l], pin_stop[l]));
    end
  endtask

  // ======================================================================================== V4
  // V4: pads to pins at the line rate of +RATE with +LANES lanes, after configuration over SPI.
  task automatic t_v4();
    int lens [$];
    string ls;
    ls = "1,2,3,4,5,7,8,16,31,64,255";
    void'($value$plusargs("LENS=%s", ls));
    plist(ls, lens);
    info($sformatf("V4: %.1f Mb/s, %0d lanes, lengths %s, counter then random payload, then uneven lane lengths%s", rate, nlanes, ls,
                   lane_rev ? "; lane map 0x1B: logical lane x sent on physical lane 3 - x" : ""));
    bringup(nlanes, "V4");
    foreach (lens[i]) send_all(lens[i], nlanes, 0);
    foreach (lens[i]) send_all(lens[i], nlanes, 1);
    foreach (lens[i]) send_all(lens[i], nlanes, 1, 1);
    drain();
    score("V4");
    for (int l = 0; l < nlanes; l++)
      chk(u_dec.stop_fall[l] >= 1 && pin_stop[l] === 1'b1, "V4",
          $sformatf("lane %0d Stop pin: %0d falls, %0d rises for %0d bursts, High at the end", l, u_dec.stop_fall[l],
                    u_dec.stop_rise[l], exp_q[l].size()));
    chk_idle_lanes(nlanes, "V4");
  endtask

  // ======================================================================================== V3
  // V3: codes of Table 4-3 and data pins of Tables 4-3/4-4, from traffic (the flags are not reachable from
  // the pins, so every code the traffic can produce is produced and checked; the others are listed).
  task automatic lp_word_chk(input logic [7:0] exp [NL], input bit [NL-1:0] lanes, input string what);
    @(negedge pin_clk);
    for (int l = 0; l < NL; l++) if (lanes[l])
      chk(pin_code[l] === 3'b000 && pin_data[l] === exp[l], "V3",
          $sformatf("lane %0d %s: code %03b, data pins 0x%02h, expected 000 and LP flags 0x%02h (Table 4-4)", l, what,
                    pin_code[l], pin_data[l], exp[l]));
  endtask

  task automatic t_v3();
    int lens [NL], kinds [NL];
    logic [7:0] e [NL];
    logic [31:0] d;
    bit seen [8];
    string s;
    bringup(4, "V3");
    // --- HS codes
    for (int k = 0; k < 4; k++) send_all(8 + 13 * k, 4, 1);
    lens  = '{20, 20, 40, 64};
    kinds = '{K_NORMAL, K_SOTERR, K_SYNCERR, K_DESKEW};
    send(lens, kinds);
    kinds = '{K_SOTERR, K_NORMAL, K_NORMAL, K_NORMAL};
    lens  = '{33, 33, 33, 33};
    send(lens, kinds);
    kinds = '{K_SYNCERR, K_DESKEW, K_SOTERR, K_SYNCERR};
    lens  = '{40, 64, 17, 40};
    send(lens, kinds);
    for (int k = 0; k < 3; k++) send_all(5 + k, 4, 1);
    drain();
    score("V3");
    for (int l = 0; l < NL; l++) begin
      s = "";
      for (int c = 0; c < 8; c++) begin
        if (u_dec.hist[l][c] > 0) seen[c] = 1'b1;
        s = {s, $sformatf(" %03b:%0d", c[2:0], u_dec.hist[l][c])};
      end
      info($sformatf("V3 lane %0d code histogram:%s", l, s));
    end
    s = "";
    for (int c = 0; c < 8; c++) if (!seen[c]) s = {s, $sformatf(" %03b", c[2:0])};
    chk(s == "", "V3", $sformatf("all 8 codes of Table 4-3 seen on the pins%s", (s == "") ? "" : {", missing:", s}));
    // --- LP flags on the data pins (Table 4-4), escape mode on the data lanes while the clock lane runs
    for (int l = 0; l < NL; l++) u_dec.lp_chk[l] = 1'b0;
    fork
      u_gen.escape(4'b0001, 8'b01100010);   // Reset-Trigger -> rxtriggeresc_0[0]
      u_gen.escape(4'b0010, 8'b01011101);   // Unknown-3     -> rxtriggeresc_1[1]
      u_gen.escape(4'b0100, 8'b00100001);   // Unknown-4     -> rxtriggeresc_2[2]
      u_gen.escape(4'b1000, 8'b10100000);   // Unknown-5     -> rxtriggeresc_3[3]
    join
    #500;
    e = '{8'h05, 8'h09, 8'h11, 8'h21};
    lp_word_chk(e, 4'hF, "after a trigger command (rxtriggeresc_x on pins 5:2)");
    rdchk(A_PPI_ESC, 32'h0000_8421, "V3", "PPI_ESC_STATUS.rxtriggeresc while the triggers are held");
    u_gen.escape_exit(4'hF);
    #500;
    e = '{8'h01, 8'h01, 8'h01, 8'h01};
    lp_word_chk(e, 4'hF, "after the escape exit (Stop)");
    rdchk(A_PPI_ESC, 32'h0, "V3", "PPI_ESC_STATUS after the escape exit");
    // ULPS
    u_gen.escape(4'hF, 8'b00011110);
    #500;
    e = '{8'h02, 8'h02, 8'h02, 8'h02};
    lp_word_chk(e, 4'hF, "in ULPS (rxulpsesc_x = 1, ulpsactivenot_x = 0)");
    rdchk(A_PPI_STATUS, 32'h000F_0000, "V3", "PPI_STATUS in ULPS: rxulpsesc 0xF, ulpsactivenot 0", 32'h000F_F000);
    u_gen.lp_set(4'hF, 2'b10);                // Mark-1
    #1000;
    e = '{8'h03, 8'h03, 8'h03, 8'h03};
    lp_word_chk(e, 4'hF, "on Mark-1 of the ULPS exit (rxulpsesc_x = 1, ulpsactivenot_x = 1)");
    u_gen.lp_set(4'hF, 2'b11);
    #500;
    e = '{8'h01, 8'h01, 8'h01, 8'h01};
    lp_word_chk(e, 4'hF, "after the ULPS exit");
    // escape error (unknown command) on lanes 0 and 1, false control on lanes 2 and 3
    rd(A_CNT_ESC, d);
    fork
      u_gen.escape(4'b0011, 8'b10011111);    // Undefined-1: unknown -> erresc_x
      begin
        u_gen.lp_set(4'b1100, 2'b01);         // HS request ...
        #100;
        u_gen.lp_set(4'b1100, 2'b11);         // ... ended by LP-11: DL_ERR -> errcontrol_x
      end
    join
    #500;
    e = '{8'h41, 8'h41, 8'h81, 8'h81};
    lp_word_chk(e, 4'hF, "after an unknown escape command (lanes 0-1, erresc_x) or a false control (lanes 2-3, errcontrol_x)");
    rdchk(A_PPI_ESC, 32'h00C3_0000, "V3", "PPI_ESC_STATUS: erresc lanes 0-1, errcontrol lanes 2-3", 32'h0FFF_0000);
    u_gen.escape_exit(4'b0011);
    #500;
    // the next line-state change of lanes 2-3 (the HS request of the burst) clears errcontrol_x
    clear_scoreboard();
    send_all(12, 4, 1);
    for (int l = 0; l < NL; l++) u_dec.lp_chk[l] = 1'b1;
    send_all(3, 4, 1);
    drain();
    score("V3");
    chk(u_dec.n_lp == 0, "V3", $sformatf("LP flags 0x01 on the data pins outside the LP sequences (%0d mismatches)", u_dec.n_lp));
    // the 64 combinations
    info("V3 flag combinations {active,valid,sync,errsot,errsotsync,skewcal} that this traffic produces (receiver core HAS): none->000, active->001, active+valid->100, active+valid+sync->101, active+valid+sync+errsot->110, active+errsotsync->011, skewcal->010, active+skewcal->111 (8 of 64)");
    info("V3 NOT REACHED from the pins: the other 56 combinations (all expected to give 111); they need a unit bench of Block No. 6 with forced flags");
  endtask

  // ======================================================================================== V1
  task automatic t_v1();
    logic [31:0] d;
    int          rw_a [9];
    logic [31:0] rw_m [9];
    logic [31:0] rw_r [9];
    logic [31:0] shadow [int];
    logic [31:0] pat [4];
    string       nm [9];
    // reset values (Table 6-1); "-" registers: the values of disabled lanes (my reading, see report)
    rdchk(A_ID, 32'h4452_0001, "V1", "ID");
    rdchk(A_PPI_CTRL, 32'h0, "V1", "PPI_CTRL");
    rdchk(A_PHY_RST, 32'h0, "V1", "PHY_RST");
    rdchk(A_GPIO_CTRL, 32'h1, "V1", "GPIO_CTRL");
    rdchk(A_PPI_STATUS, 32'h0000_F014, "V1", "PPI_STATUS, lanes disabled (inactive values of the PPI)");
    rdchk(A_PPI_ESC, 32'h0, "V1", "PPI_ESC_STATUS, lanes disabled");
    rdchk(A_HS_SETTLE, 32'h13, "V1", "CFG_HS_SETTLE");
    rdchk(A_CLK_SETTLE, 32'h21, "V1", "CFG_CLK_SETTLE");
    rdchk(A_TINIT, 32'h4E20, "V1", "CFG_TINIT");
    rdchk(A_HS_RX_TO, 32'h4_0000, "V1", "CFG_HS_RX_TIMEOUT");
    rdchk(A_ESC_TO, 32'h4_0000, "V1", "CFG_ESC_TIMEOUT");
    rdchk(A_EOT_SKIP, 32'hE, "V1", "CFG_EOT_SKIP");
    rdchk(A_LANE, 32'hE4, "V1", "CFG_LANE");
    rdchk(A_STATE, 32'h0, "V1", "STS_STATE, lanes disabled (INIT)");
    rdchk(A_STICKY, 32'h0, "V1", "STS_STICKY");
    for (int a = A_CNT_SOT; a <= A_CNT_CLAB; a += 4) rdchk(a, 32'h0, "V1", "CNT_*");
    // addresses without a register: words 6-31 and 47-63, and above 0x0FC (words 64-127)
    begin
      int bad;
      bad = 0;
      for (int w = 6; w < 128; w++) begin
        if (w >= 32 && w <= 46) continue;
        if (w > 70 && w < 124 && w % 8 != 0) continue;   // above 0x0FC: a sample
        rd(4 * w, d);
        if (d !== 32'h0) begin
          bad++;
          chk(1'b0, "V1", $sformatf("unmapped word %0d (0x%03h) reads 0x%08h, expected 0", w, 4 * w, d));
        end
      end
      chk(bad == 0, "V1", "addresses without a register read 0 (words 6-31, 47-63, 64-70, 72-120 step 8, 124-127)");
    end
    // RW fields keep what is written
    rw_a = '{A_PPI_CTRL, A_GPIO_CTRL, A_HS_SETTLE, A_CLK_SETTLE, A_TINIT, A_HS_RX_TO, A_ESC_TO, A_EOT_SKIP, A_LANE};
    rw_m = '{32'h0000_0FF1, 32'h1, 32'hFF, 32'hFF, 32'hFFFF, 32'hF_FFFF, 32'hF_FFFF, 32'h3F, 32'hFFF};
    rw_r = '{32'h0, 32'h1, 32'h13, 32'h21, 32'h4E20, 32'h4_0000, 32'h4_0000, 32'hE, 32'hE4};
    nm   = '{"PPI_CTRL", "GPIO_CTRL", "CFG_HS_SETTLE", "CFG_CLK_SETTLE", "CFG_TINIT", "CFG_HS_RX_TIMEOUT",
             "CFG_ESC_TIMEOUT", "CFG_EOT_SKIP", "CFG_LANE"};
    pat  = '{32'hFFFF_FFFF, 32'h0000_0000, 32'hA5A5_A5A5, 32'h5A5A_5A5A};
    foreach (rw_a[i]) begin
      foreach (pat[p]) begin
        wr(rw_a[i], pat[p]);
        rdchk(rw_a[i], pat[p] & rw_m[i], "V1", $sformatf("%s after writing 0x%08h", nm[i], pat[p]));
      end
      wr(rw_a[i], rw_r[i]);
      shadow[rw_a[i]] = rw_r[i];
    end
    // RO registers ignore writes
    begin
      int ro [6];
      ro = '{A_ID, A_PPI_ESC, A_STATE, A_CNT_SOT, A_CNT_ESC, A_CNT_CLAB};
      foreach (ro[i]) begin
        rd(ro[i], d);
        wr(ro[i], ~d);
        rdchk(ro[i], d, "V1", "RO register after a write of the inverse");
      end
    end
    // PHY_RST self-clears (RWSC): reads 0 once the pulse (64 core_clk cycles) is over
    wr(A_PHY_RST, 32'h1);
    rdchk(A_PHY_RST, 32'h0, "V1", "PHY_RST after a write of 1 and one frame (pulse of 320 ns over)");
    // writes to addresses without a register are ignored: the registers keep their values
    for (int w = 6; w < 128; w += 13) if (w < 32 || w > 46) wr(4 * w, 32'hFFFF_FFFF);
    wr(4 * 127, 32'hFFFF_FFFF);
    foreach (shadow[a]) rdchk(a, shadow[a], "V1", "RW register after writes to addresses without a register");
    rdchk(4 * 127, 32'h0, "V1", "word 127 after a write");
    rdchk(4 * 6, 32'h0, "V1", "word 6 after a write");
    // RW1C: events from escape errors (unknown escape command) on lanes 0 and 2
    wr(A_TINIT, 200);
    wr(A_PPI_CTRL, 32'h0000_00F1);
    do rd(A_PPI_STATUS, d); while (d[0] !== 1'b1 && $realtime < 2.0e6);
    rdchk(A_PPI_STATUS, 32'h0000_FF17, "V1", "PPI_STATUS after init: init_done, Stop on all lanes, no ULPS, no HS clock");
    rdchk(A_STATE, 32'h0084_2101, "V1", "STS_STATE after init: CL_STOP and DL_STOP on 4 lanes (Table 6-5)");
    u_gen.escape(4'b0101, 8'b10011111);
    u_gen.escape_exit(4'b0101);
    u_gen.escape(4'b0001, 8'b11011110);       // Undefined-2 on lane 0: a second event
    u_gen.escape_exit(4'b0001);
    #200;
    rdchk(A_STICKY, 32'h0005_0000, "V1", "STS_STICKY: erresc of lanes 0 and 2");
    rdchk(A_CNT_ESC, 32'h0001_0002, "V1", "CNT_ERRESC: 2 on lane 0, 1 on lane 2");
    wr(A_STICKY, 32'h0000_0000);
    rdchk(A_STICKY, 32'h0005_0000, "V1", "STS_STICKY after writing 0 (nothing cleared)");
    wr(A_STICKY, 32'h0001_0000);
    rdchk(A_STICKY, 32'h0004_0000, "V1", "STS_STICKY after writing 1 to bit 16 only (RW1C)");
    rdchk(A_CNT_ESC, 32'h0001_0000, "V1", "CNT_ERRESC after clearing lane 0 only");
    wr(A_STICKY, 32'hFFFF_FFFF);
    rdchk(A_STICKY, 32'h0, "V1", "STS_STICKY after writing all ones");
    rdchk(A_CNT_ESC, 32'h0, "V1", "CNT_ERRESC after the clear");
  endtask

  // ======================================================================================== V2
  task automatic spi_rw_set(input string what, input int n);
    logic [31:0] v, d;
    for (int i = 0; i < n; i++) begin
      v = $urandom();
      wr(A_HS_RX_TO, v);
      rd(A_HS_RX_TO, d);
      chk(d === (v & 32'hF_FFFF), "V2", $sformatf("%s: write then read back to back, 0x%05h read 0x%08h", what, v & 32'hF_FFFF, d));
      wr(A_TINIT, v >> 7);
    end
    rdchk(A_TINIT, ((v >> 7) & 32'hFFFF), "V2", {what, ": two writes back to back, read of the first register"});
    rdchk(A_HS_RX_TO, v & 32'hF_FFFF, "V2", {what, ": read of the second register"});
  endtask

  task automatic t_v2();
    logic [31:0] d, keep;
    // minimum CS_N timing in all frames below
    u_spi.t_lead = 20.0;
    u_spi.t_lag  = 20.0;
    u_spi.t_csh  = 40.0;
    u_spi.t_high = 20.0; u_spi.t_low = 20.0;
    spi_rw_set("25 MHz, 20/20 ns", 3);
    u_spi.t_high = 15.0; u_spi.t_low = 25.0;
    spi_rw_set("25 MHz, SCK High 15 ns", 3);
    u_spi.t_high = 25.0; u_spi.t_low = 15.0;
    spi_rw_set("25 MHz, SCK Low 15 ns", 3);
    u_spi.mosi_window = 1'b1;
    u_spi.t_high = 15.0; u_spi.t_low = 25.0;
    spi_rw_set("MOSI valid only 10 ns around the rising edge, X elsewhere, SCK High 15 ns", 3);
    u_spi.t_high = 25.0; u_spi.t_low = 15.0;
    spi_rw_set("MOSI valid only 10 ns around the rising edge, X elsewhere, SCK Low 15 ns", 3);
    u_spi.mosi_window = 1'b0;
    u_spi.t_high = 20.0; u_spi.t_low = 20.0;
    // frames cut by CS_N: no write
    wr(A_ESC_TO, 32'h1_2345);
    begin
      int c [6];
      c = '{39, 38, 33, 20, 8, 1};
      foreach (c[i]) begin
        u_spi.write(A_ESC_TO / 4, 32'hA_BCDE, c[i]);
        rdchk(A_ESC_TO, 32'h1_2345, "V2", $sformatf("CFG_ESC_TIMEOUT after a write frame cut after %0d of 40 bits", c[i]));
      end
    end
    // a read frame cut short, then a full read
    begin
      logic [63:0] rx;
      u_spi.xfer(64'({1'b1, 7'(A_ESC_TO / 4), 8'h00, 32'h0}), 48, rx, 30);
      rdchk(A_ESC_TO, 32'h1_2345, "V2", "read after a read frame cut after 30 bits");
    end
    // bits after the last bit are ignored, MISO stays Low (checked by the BFM)
    u_spi.write(A_ESC_TO / 4, 32'h0_5555, -1, 8);
    rdchk(A_ESC_TO, 32'h0_5555, "V2", "write frame with 8 extra SCK cycles: the 40-bit frame is written");
    u_spi.read(A_ESC_TO / 4, d, 8);
    chk(d === 32'h0_5555, "V2", $sformatf("read frame with 8 extra SCK cycles reads 0x%08h", d));
    // a write to the same register twice back to back, the last wins
    wr(A_ESC_TO, 32'h1);
    wr(A_ESC_TO, 32'h2);
    rdchk(A_ESC_TO, 32'h2, "V2", "two writes back to back, the second wins");
    wr(A_ESC_TO, 32'h4_0000);
    chk(u_spi.n_err_oe == 0, "V2", $sformatf("MISO_OE follows CS_N within %.0f ns in %0d frames (rise max %.3f ns, fall max %.3f ns)",
                                            u_spi.t_oe_max, u_spi.n_frames, u_spi.oe_rise_max, u_spi.oe_fall_max));
    chk(u_spi.n_err_miso_stable == 0, "V2", "MISO valid 25 ns after each rising edge of SCK until the next one");
    chk(u_spi.n_err_miso_low == 0 && u_spi.n_err_miso_x == 0, "V2", "MISO Low in write frames, in the first 16 bits and the extra bits of read frames; never X while MISO_OE is High");
  endtask

  // ======================================================================================== V7
  int  v7_pin_changes = 0;
  bit  v7_watch = 1'b0;
  always @(pin_data, pin_code, pin_stop, pin_clk) if (v7_watch) v7_pin_changes++;

  task automatic t_v7();
    int  n0;
    real hmin, hmax;
    bringup(4, "V7");
    for (int k = 0; k < 6; k++) send_all(4 + 9 * k, 4, 1);
    drain();
    score("V7");
    // gpio_out_en = 0 with the receiver idle
    u_dec.chk_edge = 1'b0;
    wr(A_GPIO_CTRL, 32'h0);
    #(20.0 * 8.0 * ui);
    chk(pin_clk === 1'b0 && pin_data === '0 && pin_code === '0 && pin_stop === '0, "V7",
        $sformatf("gpio_out_en = 0: forwarded clock %b, lane pins data 0x%h code 0x%h stop 0x%h (all Low expected)",
                  pin_clk, pin_data, pin_code, pin_stop));
    n0 = u_dec.n_pos;
    v7_watch = 1'b1;
    v7_pin_changes = 0;
    for (int k = 0; k < 4; k++) send_all(16 + k, 4, 1);
    drain();
    v7_watch = 1'b0;
    chk(u_dec.n_pos == n0 && v7_pin_changes == 0, "V7",
        $sformatf("gpio_out_en = 0 during 4 bursts: %0d rising edges of the forwarded clock, %0d pin changes (0 expected)",
                  u_dec.n_pos - n0, v7_pin_changes));
    clear_scoreboard();
    wr(A_GPIO_CTRL, 32'h1);
    #(20.0 * 8.0 * ui);
    u_dec.chk_edge = 1'b1;
    for (int k = 0; k < 6; k++) send_all(3 + 11 * k, 4, 1);
    drain();
    score("V7");
    // toggle gpio_out_en at random phases while bursts run: no glitch on the forwarded clock
    u_dec.chk_edge = 1'b0;
    fork
      for (int k = 0; k < 6; k++) send_all(40, 4, 1);
      for (int k = 0; k < 6; k++) begin
        #($urandom_range(100, 2000));
        wr(A_GPIO_CTRL, k % 2 == 0 ? 32'h0 : 32'h1);
      end
    join
    wr(A_GPIO_CTRL, 32'h1);
    drain();
    clear_scoreboard();
    u_dec.chk_edge = 1'b1;
    for (int k = 0; k < 3; k++) send_all(9, 4, 1);
    drain();
    score("V7");
    chk(u_dec.n_glitch == 0, "V7", $sformatf("forwarded clock without a glitch: High phase %.3f..%.3f ns, Low phase min %.3f ns (UI %.3f ns, nominal %.3f ns)",
                                            u_dec.hi_min, u_dec.hi_max, u_dec.lo_min, ui, 4.0 * ui));
  endtask

  // ======================================================================================== V5
  task automatic t_v5();
    int lens [NL], kinds [NL];
    logic [31:0] d;
    bringup(4, "V5");
    send_all(10, 4, 1);
    for (int x = 0; x < NL; x++) begin
      for (int n = 1; n <= 2; n++) begin
        for (int l = 0; l < NL; l++) begin
          lens[l]  = (l == x) ? 40 : 24;
          kinds[l] = (l == x) ? K_SYNCERR : K_NORMAL;
        end
        send(lens, kinds);
        drain();
        rd(A_STICKY, d);
        chk(d[7:4] === 4'(1 << x) && d[3:0] === 4'h0, "V5",
            $sformatf("lane %0d, SoT sync error %0d: STS_STICKY 0x%08h, errsotsynchs bits 7:4 = %04b (expected %04b), errsoths 0",
                      x, n, d, d[7:4], 4'(1 << x)));
        rdchk(A_CNT_SOTSYNC, n << (8 * x), "V5", $sformatf("CNT_ERRSOTSYNCHS after %0d SoT sync errors on lane %0d", n, x));
      end
      wr(A_STICKY, 32'h10 << x);
      rd(A_STICKY, d);
      chk(d[7:4] === 4'h0, "V5", $sformatf("lane %0d: STS_STICKY 0x%08h after writing 1 to bit %0d (errsotsynchs cleared)", x, d, 4 + x));
      rdchk(A_CNT_SOTSYNC, 32'h0, "V5", $sformatf("CNT_ERRSOTSYNCHS after the clear of lane %0d", x));
      wr(A_STICKY, 32'hFFFF_FFFF);
    end
    send_all(10, 4, 1);
    drain();
    score("V5");
  endtask

  // ======================================================================================== V6
  task automatic t_v6();
    logic [31:0] snap [int];
    logic [31:0] d;
    realtime t_wr, ta;
    int nt, ng;
    int regs [$];
    tinit = 10;                              // short TINIT so the end of the PHY reset is seen within ns
    bringup(4, "V6");
    wr(A_HS_RX_TO, 32'h3_FFFF);
    wr(A_ESC_TO, 32'h2_ABCD);
    for (int k = 0; k < 4; k++) send_all(6 + 7 * k, 4, 1);
    u_dec.lp_chk[1] = 1'b0;
    u_gen.escape(4'b0010, 8'b10011111);       // erresc event on lane 1: a sticky flag and a counter to keep
    u_gen.escape_exit(4'b0010);
    #500;
    u_dec.lp_chk[1] = 1'b1;
    drain();
    score("V6");
    regs = '{A_PPI_CTRL, A_GPIO_CTRL, A_HS_SETTLE, A_CLK_SETTLE, A_TINIT, A_HS_RX_TO, A_ESC_TO, A_EOT_SKIP, A_LANE,
             A_STICKY, A_CNT_SOT, A_CNT_SOTSYNC, A_CNT_EOTSYNC, A_CNT_HSTO, A_CNT_ESC, A_CNT_ESCTO, A_CNT_CLAB};
    foreach (regs[i]) begin
      rd(regs[i], d);
      snap[regs[i]] = d;
    end
    chk(snap[A_STICKY][17] === 1'b1, "V6", $sformatf("STS_STICKY 0x%08h has erresc of lane 1 before the PHY reset", snap[A_STICKY]));
    ng = u_dec.n_glitch;
    // --- PHY reset 1, probe 56 cycles after its start: the clock lane must miss the HS request
    chk(tb_afe_pkg::hs_en[tb_afe_pkg::CL] === 1'b1, "V6", "clock-lane HS-RX enabled (clock lane in HS) before the PHY reset");
    nt = tb_afe_pkg::n_hs_en_fall[tb_afe_pkg::CL];
    fork
      wr(A_PHY_RST, 32'h1);
      begin
        fork
          wait (tb_afe_pkg::n_hs_en_fall[tb_afe_pkg::CL] != nt);
          #3000;
        join_any
        disable fork;
      end
    join
    ta   = tb_afe_pkg::t_hs_en_fall[tb_afe_pkg::CL];
    t_wr = u_spi.t_last_rise;
    chk(tb_afe_pkg::n_hs_en_fall[tb_afe_pkg::CL] != nt && ta >= t_wr && ta - t_wr <= 100.0, "V6",
        $sformatf("PHY_RST write: the receiver core leaves HS (clock-lane HS-RX disabled) %.3f ns after the last SCK rising edge of the frame (limit 100)",
                  ta - t_wr));
    fork
      u_gen.stop_clock();
    join_none
    if (ta + 56.0 * 5.0 > $realtime) #(ta + 56.0 * 5.0 - $realtime);
    else chk(1'b0, "V6", "bench too late for the probe at 56 cycles");
    nt = tb_afe_pkg::n_term_rise[tb_afe_pkg::CL];
    u_gen.start_clock();
    #1500;
    chk(tb_afe_pkg::n_term_rise[tb_afe_pkg::CL] == nt, "V6",
        "HS request of the clock lane 56 core_clk cycles after the PHY reset starts is missed (receiver still in reset)");
    u_gen.stop_clock();
    #2000;
    rdchk(A_PPI_STATUS, 32'h0000_0003, "V6", "PPI_STATUS.init_done and cl_stopstate after the PHY reset", 32'h0000_0003);
    // --- PHY reset 2, probe 124 cycles after its start: the clock lane must take the HS request
    u_gen.start_clock();
    #2000;
    chk(tb_afe_pkg::hs_en[tb_afe_pkg::CL] === 1'b1, "V6", "clock lane back in HS after the first PHY reset");
    nt = tb_afe_pkg::n_hs_en_fall[tb_afe_pkg::CL];
    fork
      wr(A_PHY_RST, 32'h1);
      begin
        fork
          wait (tb_afe_pkg::n_hs_en_fall[tb_afe_pkg::CL] != nt);
          #3000;
        join_any
        disable fork;
      end
    join
    ta = tb_afe_pkg::t_hs_en_fall[tb_afe_pkg::CL];
    chk(tb_afe_pkg::n_hs_en_fall[tb_afe_pkg::CL] != nt, "V6", "second PHY_RST write resets the receiver core");
    fork
      u_gen.stop_clock();
    join_none
    if (ta + 124.0 * 5.0 > $realtime) #(ta + 124.0 * 5.0 - $realtime);
    else chk(1'b0, "V6", "bench too late for the probe at 124 cycles");
    nt = tb_afe_pkg::n_term_rise[tb_afe_pkg::CL];
    u_gen.start_clock();
    #1500;
    if (tb_afe_pkg::n_term_rise[tb_afe_pkg::CL] != nt)
      chk(1'b1, "V6", $sformatf("HS request of the clock lane 124 core_clk cycles after the PHY reset starts is taken (termination on %.3f ns after the request)",
                               tb_afe_pkg::t_term_rise[tb_afe_pkg::CL] - (ta + 620.0)));
    else
      chk(1'b0, "V6", "HS request of the clock lane 124 core_clk cycles after the PHY reset starts is missed (receiver still in reset, or not back in Stop)");
    info("V6: the two probes bound the PHY reset to more than about 43 and less than about 106 core_clk cycles (64 expected); see the report for the latencies assumed");
    #2000;
    rdchk(A_PHY_RST, 32'h0, "V6", "PHY_RST self-cleared");
    // --- receiver works after the reset, with the configuration kept
    clear_scoreboard();
    for (int k = 0; k < 4; k++) send_all(5 + 9 * k, 4, 1);
    drain();
    score("V6");
    foreach (regs[i]) rdchk(regs[i], snap[regs[i]], "V6", "register kept through two PHY resets");
    if (u_dec.n_glitch != ng)
      info($sformatf("V6 WARNING: %0d short phases of the forwarded clock while the PHY reset stopped the byte clock (not a V6 rule)",
                     u_dec.n_glitch - ng));
    u_dec.n_glitch = ng;
  endtask

  // ======================================================================================== EV
  // Event map of Table 6-4 (part of V1/V5 beyond their text): each of the seven event types injected on one
  // lane sets its STS_STICKY bit and adds one to its counter byte; a write of 1 clears them.
  task automatic ev_chk(input int bit_i, input int cnt_a, input int cnt_byte, input string what);
    logic [31:0] s, c;
    rd(A_STICKY, s);
    rd(cnt_a, c);
    chk(s[bit_i] === 1'b1 && c[8 * cnt_byte +: 8] === 8'd1, "EV",
        $sformatf("%s: STS_STICKY bit %0d = %b (register 0x%08h), counter 0x%03h byte %0d = %0d (0x%08h)", what, bit_i, s[bit_i], s,
                  cnt_a, cnt_byte, c[8 * cnt_byte +: 8], c));
    if ((s & ~(32'h1 << bit_i)) != 0) info($sformatf("EV %s: other sticky bits also set: 0x%08h", what, s & ~(32'h1 << bit_i)));
    wr(A_STICKY, 32'h1 << bit_i);
    rd(A_STICKY, s);
    rd(cnt_a, c);
    chk(s[bit_i] === 1'b0 && c[8 * cnt_byte +: 8] === 8'd0, "EV", $sformatf("%s: flag and counter cleared by writing 1 to bit %0d", what, bit_i));
    wr(A_STICKY, 32'hFFFF_FFFF);
  endtask

  task automatic t_ev();
    int lens [NL], kinds [NL];
    logic [31:0] d;
    tinit = 200;
    wr(A_TINIT, tinit);
    wr(A_HS_SETTLE, hs_settle);
    wr(A_EOT_SKIP, eot_skip);
    wr(A_PPI_CTRL, 32'h0000_00F1);
    do rd(A_PPI_STATUS, d); while (d[0] !== 1'b1 && $realtime < 1.0e6);
    // aborted HS request of the clock lane: LP-11, LP-01, LP-10, LP-11 (section 4.5)
    u_gen.cl_lp_set(2'b01); #100;
    u_gen.cl_lp_set(2'b10); #100;
    u_gen.cl_lp_set(2'b11); #500;
    ev_chk(24, A_CNT_CLAB, 0, "aborted HS request of the clock lane");
    // escape timeout, lane 3: LP-10, then LP-00 held longer than esc_timeout_cyc (100 cycles)
    wr(A_ESC_TO, 100);
    u_gen.lp_set(4'b1000, 2'b10); #100;
    u_gen.lp_set(4'b1000, 2'b00); #1500;
    u_gen.lp_set(4'b1000, 2'b11); #500;
    wr(A_ESC_TO, 32'h4_0000);
    ev_chk(23, A_CNT_ESCTO, 3, "escape timeout of lane 3");
    // escape error, lane 0: unknown entry command
    u_gen.escape(4'b0001, 8'b11011110);
    u_gen.escape_exit(4'b0001);
    #500;
    ev_chk(16, A_CNT_ESC, 0, "escape error of lane 0");
    u_gen.start_clock();
    #2000;
    u_dec.chk_edge = 1'b1;
    u_dec.lp_chk[0] = 1'b0;   // the flags of this test pass on the data pins too
    u_dec.lp_chk[1] = 1'b0;
    u_dec.lp_chk[2] = 1'b0;
    u_dec.lp_chk[3] = 1'b0;
    // SoT error, lane 1
    lens  = '{8, 8, 8, 8};
    kinds = '{K_NORMAL, K_SOTERR, K_NORMAL, K_NORMAL};
    send(lens, kinds);
    drain();
    ev_chk(1, A_CNT_SOT, 1, "SoT error of lane 1");
    // SoT sync error, lane 0
    lens  = '{40, 8, 8, 8};
    kinds = '{K_SYNCERR, K_NORMAL, K_NORMAL, K_NORMAL};
    send(lens, kinds);
    drain();
    ev_chk(4, A_CNT_SOTSYNC, 0, "SoT sync error of lane 0");
    // EoT sync error, lane 3: 3 bits after the last payload byte, the last transition off a byte boundary
    lens  = '{8, 8, 8, 8};
    kinds = '{K_NORMAL, K_NORMAL, K_NORMAL, K_NORMAL};
    u_gen.xbits[3] = 3;
    send(lens, kinds);
    drain();
    ev_chk(11, A_CNT_EOTSYNC, 3, "EoT sync error of lane 3");
    // HS receive timeout, lane 2: hs_rx_timeout_cyc 400 (2 us), a burst of 8 us
    wr(A_HS_RX_TO, 400);
    lens  = '{8, 8, 400, 8};
    send(lens, kinds);
    drain();
    wr(A_HS_RX_TO, 32'h4_0000);
    ev_chk(14, A_CNT_HSTO, 2, "HS receive timeout of lane 2");
    // the receiver still works
    clear_scoreboard();
    for (int l = 0; l < NL; l++) u_dec.lp_chk[l] = 1'b1;
    for (int k = 0; k < 3; k++) send_all(10 + k, 4, 1);
    drain();
    score("EV");
  endtask

  // ======================================================================================== main
  initial begin : p_watchdog
    int us;
    us = 4000;
    void'($value$plusargs("TIMEOUT_US=%d", us));
    #(real'(us) * 1000.0);
    $display("FAIL [TB] TIMEOUT at %.3f us", $realtime / 1000.0);
    n_fail++;
    finish_run();
  end

  task automatic finish_run();
    tb_afe_pkg::report();
    chk(u_dec.n_x == 0, "PINS", $sformatf("no X/Z on the lane pins at %0d samples", u_dec.ncyc));
    chk(u_dec.n_edge == 0, "PINS", "lane pins change only just after a rising edge of the forwarded clock (where checked)");
    chk(u_dec.n_lp == 0, "PINS", "data pins carry the expected LP flags with the non-byte codes (where checked)");
    if (u_dec.n_pos == 0) info("PINS: the forwarded clock did not run in this test");
    else chk(u_dec.n_glitch == 0, "PINS", $sformatf("forwarded clock without a glitch (High %.3f..%.3f ns, Low min %.3f ns)",
                                                   u_dec.hi_min, u_dec.hi_max, u_dec.lo_min));
    chk(u_spi.n_err == 0, "SPI", $sformatf("SPI protocol checks in %0d frames", u_spi.n_frames));
    chk(afe_state_err == 0, "AFE", $sformatf("AFE model line state equal to the generator truth (%0d errors)", afe_state_err));
    $display("TB RESULT %s %s (%0d checks, %0d failed)", test, (n_fail == 0) ? "PASS" : "FAIL", n_pass + n_fail, n_fail);
    $finish;
  endtask

  initial begin : p_main
    int v;
    real r;
    void'($value$plusargs("TEST=%s", test));
    if ($value$plusargs("RATE=%f", r)) rate = r;
    void'($value$plusargs("LANES=%d", nlanes));
    void'($value$plusargs("HS_SETTLE=%d", hs_settle));
    void'($value$plusargs("CLK_SETTLE=%d", clk_settle));
    void'($value$plusargs("EOT_SKIP=%d", eot_skip));
    void'($value$plusargs("TINIT=%d", tinit));
    if ($value$plusargs("MAP=%d", v)) lane_rev = (v != 0);
    if ($value$plusargs("VERBOSE=%d", v)) begin
      u_spi.verbose = (v != 0);
      u_dec.verbose = (v != 0);
    end
    set_rate(rate);
    $display("TB START: test %s, rate %.1f Mb/s (UI %.3f ns), %0d lanes, hs_settle %0d, clk_settle %0d, eot_skip %0d, tinit %0d",
             test, rate, ui, nlanes, hs_settle, clk_settle, eot_skip, tinit);
    #1;
    chk(tb_afe_pkg::idx_seen[0] == 1 && tb_afe_pkg::idx_seen[1] == 1 && tb_afe_pkg::idx_seen[2] == 1 &&
        tb_afe_pkg::idx_seen[3] == 1 && tb_afe_pkg::idx_seen[4] == 1, "TB",
        "one AFE placeholder model per lane (u_afe_pair_cl, u_afe_pair_d0..d3 / u_dont_touch_afe_core)");
    #99;
    rst_n = 1'b1;                            // bring-up step 1
    #200;
    case (test)
      "v1": t_v1();
      "v2": t_v2();
      "v3": t_v3();
      "v4": t_v4();
      "v5": t_v5();
      "v6": t_v6();
      "v7": t_v7();
      "ev": t_ev();
      default: $fatal(1, "TB: unknown +TEST=%s", test);
    endcase
    finish_run();
  end
endmodule
