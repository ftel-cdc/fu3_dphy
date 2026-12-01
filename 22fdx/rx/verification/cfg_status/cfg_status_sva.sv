// Checker of the unit cfg_status (Configuration and Status, Block No. 8): the properties SVA-001 to
// SVA-013 of the verification contract (schemas/selected_testplan.json, key "properties"), derived
// from the specification only (spec/ftel_dphy_rx_cfg_status_spec.md, Parts 2 to 5), never from RTL.
// Every port of the design is an input; the bench instantiates the checker on its own signals (no
// bind file). Sampling: every check runs at the rising edge of i_clk_apb (pclk) on the values of
// the cycle that ends there, before the flip-flops of the design update (VER-06): the bench drives
// the inputs at the falling edge, and the model below updates with nonblocking assignments.
// Each property counts its triggers (hits) and its failures (fails); report() prints one line per
// property: "SVA  <id> <text> <requirements> hits <n> fails <n>" (VER-05).
// SVA-010 checks the reads of STS_STICKY and of the counter registers against a model of this file,
// written apart from the model of the bench: destination halves of the toggle synchronizers (2
// levels and an edge register, Part 4 section 3), the core clear and the lane clears (Part 4
// section 4), the sticky flags and the saturating counters with the write-1-to-clear at the end of
// the first access cycle and the event of that cycle winning (§4.10, §5.3, Part 4 section 3).
// Open point kept out of the checks: the specification does not say whether presetn also resets
// the cells of Part 4 section 4 (Part 4 section 1 resets "every register of the block" by presetn,
// Part 4 section 4 names only phy_core_rst and the enables). The model follows Part 4 section 4.
// Both readings give the same flags and counters once LP_WIN cycles have passed after a release
// of presetn with phy_core_rst Low and nothing changed meanwhile, so SVA-010 does not compare the
// reads of that window, and stops comparing until the next presetn if a toggle, phy_core_rst, an
// enable or a sticky clear changes in it (notes printed by report()). The bench keeps it quiet.
// SVA-013 checks the environment (the bench), not the design: its failures are faults of the bench.
`timescale 1ns/1ps
module cfg_status_sva #(
  parameter int PARA_NUM_LANES  = 4,
  parameter int PARA_CNT_WIDTH  = 8,
  parameter int PARA_LANE_SEL_W = 2
) (
  input logic                                  i_clk_apb,
  input logic                                  i_rst_n_apb,
  input logic                                  i_apb_psel,
  input logic                                  i_apb_penable,
  input logic                                  i_apb_pwrite,
  input logic [6:0]                            i_apb_paddr,
  input logic [31:0]                           i_apb_pwdata,
  input logic [31:0]                           o_apb_prdata,
  input logic                                  o_apb_pready,
  input logic                                  o_apb_pslverr,
  input logic [7:0]                            o_cfg_hs_settle_cyc,
  input logic [7:0]                            o_cfg_clk_settle_cyc,
  input logic [15:0]                           o_cfg_tinit_cyc,
  input logic [19:0]                           o_cfg_hs_rx_timeout_cyc,
  input logic [19:0]                           o_cfg_esc_timeout_cyc,
  input logic [5:0]                            o_cfg_eot_skip_bytes,
  input logic [PARA_NUM_LANES*PARA_LANE_SEL_W-1:0] o_cfg_lane_map,
  input logic [PARA_NUM_LANES-1:0]             o_cfg_lane_pol,
  input logic [3:0]                            i_sts_cl_state,
  input logic [PARA_NUM_LANES*5-1:0]           i_sts_dl_state,
  input logic [PARA_NUM_LANES-1:0]             i_sts_errsoths_tgl,
  input logic [PARA_NUM_LANES-1:0]             i_sts_errsotsynchs_tgl,
  input logic [PARA_NUM_LANES-1:0]             i_sts_erreotsync_tgl,
  input logic [PARA_NUM_LANES-1:0]             i_sts_hs_rx_timeout_tgl,
  input logic [PARA_NUM_LANES-1:0]             i_sts_erresc_tgl,
  input logic [PARA_NUM_LANES-1:0]             i_sts_esc_timeout_tgl,
  input logic                                  i_sts_cl_abort_tgl,
  input logic                                  i_phy_core_rst,
  input logic                                  i_cl_enable,
  input logic [PARA_NUM_LANES-1:0]             i_dl_enable
);
  localparam int N      = PARA_NUM_LANES;
  localparam int CW     = PARA_CNT_WIDTH;
  localparam int SW     = PARA_LANE_SEL_W;
  localparam int KEEP   = (N == 4) ? 2 : (N == 2) ? 1 : 0;   // lane_map bits kept per field
  localparam int LP_N   = 13;
  localparam int LP_WIN = 16;     // cycles after a release of presetn (see the header)

  // ------------------------------------------------------------------ property table (VER-05)
  string id   [LP_N] = '{"SVA-001", "SVA-002", "SVA-003", "SVA-004", "SVA-005", "SVA-006",
                         "SVA-007", "SVA-008", "SVA-009", "SVA-010", "SVA-011", "SVA-012",
                         "SVA-013"};
  string req  [LP_N] = '{"REQ-029,REQ-395,REQ-401,REQ-422",
                         "REQ-422",
                         "REQ-057,REQ-214,REQ-400,REQ-423",
                         "REQ-402,REQ-424,REQ-425,REQ-426,REQ-427,REQ-428,REQ-429,REQ-409,REQ-413",
                         {"REQ-419,REQ-210,REQ-214,REQ-423,REQ-407,REQ-424,REQ-425,REQ-426,",
                          "REQ-427,REQ-428,REQ-429,REQ-412"},
                         "REQ-401,REQ-403,REQ-406",
                         "REQ-030,REQ-393,REQ-420,REQ-408,REQ-411,REQ-439,REQ-440",
                         "REQ-055,REQ-212,REQ-216,REQ-407,REQ-430,REQ-431,REQ-414,REQ-415",
                         "REQ-210,REQ-403,REQ-423,REQ-409,REQ-412,REQ-413",
                         {"REQ-393,REQ-054,REQ-394,REQ-059,REQ-060,REQ-212,REQ-215,REQ-396,",
                          "REQ-397,REQ-398,REQ-399,REQ-421,REQ-441,REQ-423,REQ-407,REQ-432,",
                          "REQ-433,REQ-434,REQ-435,REQ-436,REQ-437,REQ-438,REQ-410,REQ-411,",
                          "REQ-439,REQ-440"},
                         "REQ-215,REQ-398,REQ-399,REQ-421,REQ-400",
                         "REQ-029,REQ-402",
                         "REQ-061"};
  string text [LP_N] = '{"access: setup, first access pready Low, second High",
                         "pslverr Low at every cycle",
                         "cfg_* change only at the end of a write first access or reset",
                         "cfg_* at the reset values in reset and at the first edge after",
                         "cfg_* hold the written fields after the end of the first access",
                         "read of an address without a register returns 0",
                         "read: unlisted bits and bits outside the configuration are 0",
                         "STS_STATE read: input of the first access cycle or the one before",
                         "RW register read: last written value masked, or reset value",
                         "STS_STICKY and counter reads equal the model of the checker",
                         "flag stays 1 and counter never decreases without clear or reset",
                         "no output X or Z after the release of presetn",
                         "environment: toggle changes at least 3 cycles apart"};
  int unsigned hits  [LP_N];
  int unsigned fails [LP_N];
  int unsigned skip_win;          // SVA-010 reads not compared: window after a release of presetn
  int unsigned skip_unc;          // SVA-010 reads not compared: model uncertain (see the header)

  // Counts a trigger and returns 1 when a failure is to be printed (the first 10 of a property).
  function automatic bit fail_now(input int k, input logic ok);
    hits[k]++;
    if (ok !== 1'b1) begin
      fails[k]++;
      return (fails[k] <= 10);
    end
    return 1'b0;
  endfunction

  // ------------------------------------------------------------------ register map (chapter 6)
  // Word index w = paddr[6:2] (paddr bits 1:0 ignored, Table 5-3): 0 CFG_HS_SETTLE ... 6 CFG_LANE,
  // 7 STS_STATE, 8 STS_STICKY, 9 to 14 the lane counter registers, 15 CNT_CL_ABORT, 16 to 31 none.
  localparam logic [31:0] RST_VAL [7] = '{32'h0000_0013, 32'h0000_0021, 32'h0000_4E20,
                                          32'h0004_0000, 32'h0004_0000, 32'h0000_000E,
                                          32'h0000_00E4};
  localparam logic [31:0] STO_MSK [7] = '{32'h0000_00FF, 32'h0000_00FF, 32'h0000_FFFF,
                                          32'h000F_FFFF, 32'h000F_FFFF, 32'h0000_003F,
                                          32'h0000_0FFF};

  // Bits a read may return as 1 at word w for this configuration (Table 6-2, Part 4 section 2).
  function automatic logic [31:0] rd_mask(input int w);
    logic [31:0] m;
    m = '0;
    if (w <= 5) m = STO_MSK[w];
    else if (w == 6) begin
      for (int x = 0; x < N; x++) begin
        for (int b = 0; b < KEEP; b++) m[2*x+b] = 1'b1;
        m[8+x] = 1'b1;
      end
    end else if (w == 7) begin
      m[3:0] = 4'hF;
      for (int x = 0; x < N; x++) m[5*x+8 +: 5] = 5'h1F;
    end else if (w == 8) begin
      for (int k = 0; k < 6; k++)
        for (int x = 0; x < N; x++) m[4*k+x] = 1'b1;
      m[24] = 1'b1;
    end else if (w >= 9 && w <= 14) begin
      for (int x = 0; x < N; x++) m[8*x +: 8] = 8'((1 << CW) - 1);
    end else if (w == 15) m[7:0] = 8'((1 << CW) - 1);
    return m;
  endfunction

  // cfg_* outputs of register r packed in one word: CFG_LANE gives lane_map at the low bits and
  // lane_pol at bits 16 and up.
  function automatic logic [31:0] cfg_now(input int r);
    logic [31:0] v;
    v = '0;
    case (r)
      0: v[7:0]  = o_cfg_hs_settle_cyc;
      1: v[7:0]  = o_cfg_clk_settle_cyc;
      2: v[15:0] = o_cfg_tinit_cyc;
      3: v[19:0] = o_cfg_hs_rx_timeout_cyc;
      4: v[19:0] = o_cfg_esc_timeout_cyc;
      5: v[5:0]  = o_cfg_eot_skip_bytes;
      default: begin
        v[N*SW-1:0] = o_cfg_lane_map;
        v[16 +: N]  = o_cfg_lane_pol;
      end
    endcase
    return v;
  endfunction

  // Expected cfg_* outputs of register r holding the bits s (Table 5-4, Part 4 section 2): field x
  // of cfg_lane_map is the low PARA_LANE_SEL_W bits of lane_map field x, the bits not kept at 0.
  function automatic logic [31:0] cfg_exp(input int r, input logic [31:0] s);
    logic [31:0] v;
    v = '0;
    if (r <= 5) v = s & STO_MSK[r];
    else begin
      for (int x = 0; x < N; x++) begin
        for (int b = 0; b < SW; b++) v[x*SW+b] = (b < KEEP) ? s[2*x+b] : 1'b0;
        v[16+x] = s[8+x];
      end
    end
    return v;
  endfunction

  // ------------------------------------------------------------------ APB phases (§5.3)
  localparam logic [1:0] PH_IDLE = 2'd0, PH_SETUP = 2'd1, PH_ACC1 = 2'd2, PH_ACC2 = 2'd3;
  logic [1:0] ph_q;
  always @(posedge i_clk_apb or negedge i_rst_n_apb)
    if (!i_rst_n_apb)              ph_q <= PH_IDLE;
    else if (!i_apb_psel)          ph_q <= PH_IDLE;
    else if (!i_apb_penable)       ph_q <= PH_SETUP;
    else if (ph_q == PH_SETUP)     ph_q <= PH_ACC1;
    else if (ph_q == PH_ACC1)      ph_q <= PH_ACC2;
  // This edge ends the first (acc1) or the second (acc2) access cycle of an access.
  wire       acc1 = i_rst_n_apb && i_apb_psel && i_apb_penable && (ph_q == PH_SETUP);
  wire       acc2 = i_rst_n_apb && i_apb_psel && i_apb_penable && (ph_q == PH_ACC1);
  wire [4:0] widx = i_apb_paddr[6:2];
  wire       w1c  = acc1 && i_apb_pwrite && (widx == 5'd8);

  // ------------------------------------------------------------------ model of SVA-010
  // Status toggles by kind k and lane x: k 0 errsoths, 1 errsotsynchs, 2 erreotsync (Block No. 4,
  // lane clear), 3 hs_rx_timeout, 4 erresc, 5 esc_timeout, 6 cl_abort (lane 0 only; core clear).
  logic [6:0][3:0] tgl_now;
  always_comb begin
    tgl_now = '0;
    for (int x = 0; x < N; x++) begin
      tgl_now[0][x] = i_sts_errsoths_tgl[x];
      tgl_now[1][x] = i_sts_errsotsynchs_tgl[x];
      tgl_now[2][x] = i_sts_erreotsync_tgl[x];
      tgl_now[3][x] = i_sts_hs_rx_timeout_tgl[x];
      tgl_now[4][x] = i_sts_erresc_tgl[x];
      tgl_now[5][x] = i_sts_esc_timeout_tgl[x];
    end
    tgl_now[6][0] = i_sts_cl_abort_tgl;
  end

  // Core clear (Part 4 section 4): a reset synchronizer of pclk on phy_core_rst inverted, asserted
  // at once when phy_core_rst rises, released on the second edge after it falls.
  logic cc1_q, cc2_q;
  always @(posedge i_clk_apb or posedge i_phy_core_rst)
    if (i_phy_core_rst) {cc2_q, cc1_q} <= 2'b00;
    else                {cc2_q, cc1_q} <= {cc1_q, 1'b1};
  wire core_clr_n = cc2_q;

  // Enables: 2-level synchronizers and a register per lane of the AND of the synchronized dl_enable
  // bit and the synchronized cl_enable, all reset by the core clear.
  logic         cls1_q, cls2_q;
  logic [N-1:0] dls1_q, dls2_q, and_q;
  always @(posedge i_clk_apb or negedge core_clr_n)
    if (!core_clr_n) begin
      cls1_q <= 1'b0;
      cls2_q <= 1'b0;
      dls1_q <= '0;
      dls2_q <= '0;
      and_q  <= '0;
    end else begin
      cls1_q <= i_cl_enable;
      cls2_q <= cls1_q;
      dls1_q <= i_dl_enable;
      dls2_q <= dls1_q;
      and_q  <= dls2_q & {N{cls2_q}};
    end

  // Lane clear x: a reset synchronizer on the AND of the core clear and the register of lane x.
  wire  [N-1:0] lane_in_n = and_q & {N{core_clr_n}};
  logic [N-1:0] lc1_q, lc2_q;
  for (genvar x = 0; x < N; x++) begin : g_lane
    always @(posedge i_clk_apb or negedge lane_in_n[x])
      if (!lane_in_n[x]) {lc2_q[x], lc1_q[x]} <= 2'b00;
      else               {lc2_q[x], lc1_q[x]} <= {lc1_q[x], 1'b1};
  end

  // Event channels: destination half (2 levels and the edge register, all cleared while presetn is
  // Low or the clear of the channel is active), sticky flag and counter (reset by presetn only).
  wire  [6:0][3:0]      ev;
  wire  [6:0][3:0]      m_flag;
  wire  [6:0][3:0][7:0] m_cnt;
  for (genvar k = 0; k < 7; k++) begin : g_kind
    for (genvar x = 0; x < 4; x++) begin : g_ch
      if ((k < 6 && x < N) || (k == 6 && x == 0)) begin : g_on
        localparam int BIT = (k == 6) ? 24 : 4 * k + x;
        wire          clr_n = (k < 3) ? lc2_q[x] : core_clr_n;
        wire          dh_rst_n = i_rst_n_apb && clr_n;
        logic         s1_q, s2_q, s3_q;
        logic         flag_q;
        logic [CW-1:0] cnt_q;
        wire          clr_bit = w1c && i_apb_pwdata[BIT];
        always @(posedge i_clk_apb or negedge dh_rst_n)
          if (!dh_rst_n) {s3_q, s2_q, s1_q} <= 3'b000;
          else           {s3_q, s2_q, s1_q} <= {s2_q, s1_q, tgl_now[k][x]};
        assign ev[k][x] = s2_q ^ s3_q;
        always @(posedge i_clk_apb or negedge i_rst_n_apb)
          if (!i_rst_n_apb) begin
            flag_q <= 1'b0;
            cnt_q  <= '0;
          end else if (ev[k][x]) begin
            flag_q <= 1'b1;
            cnt_q  <= clr_bit ? CW'(1) : ((&cnt_q) ? cnt_q : cnt_q + 1'b1);
          end else if (clr_bit) begin
            flag_q <= 1'b0;
            cnt_q  <= '0;
          end
        assign m_flag[k][x] = flag_q;
        assign m_cnt[k][x]  = 8'(cnt_q);
      end else begin : g_off
        assign ev[k][x]     = 1'b0;
        assign m_flag[k][x] = 1'b0;
        assign m_cnt[k][x]  = 8'd0;
      end
    end
  end

  // Read value of the model at word w (8 to 15) in the current cycle.
  function automatic logic [31:0] mdl_rd(input int w);
    logic [31:0] v;
    v = '0;
    if (w == 8) begin
      for (int k = 0; k < 6; k++) v[4*k +: 4] = m_flag[k];
      v[24] = m_flag[6][0];
    end else if (w >= 9 && w <= 14) v = m_cnt[w-9];
    else if (w == 15) v[7:0] = m_cnt[6][0];
    return v;
  endfunction

  // Window after a release of presetn with phy_core_rst Low, and uncertainty (see the header).
  logic [6:0][3:0]  tgl_q;
  logic             pcr_q, clen_q;
  logic [N-1:0]     dlen_q;
  int unsigned      win_q;
  logic             unc_q;
  always @(posedge i_clk_apb) begin
    tgl_q  <= tgl_now;
    pcr_q  <= i_phy_core_rst;
    clen_q <= i_cl_enable;
    dlen_q <= i_dl_enable;
  end
  always @(posedge i_clk_apb or negedge i_rst_n_apb)
    if (!i_rst_n_apb) begin
      win_q <= LP_WIN;
      unc_q <= 1'b0;
    end else if (win_q == LP_WIN && i_phy_core_rst) begin
      win_q <= 0;
    end else if (win_q != 0) begin
      win_q <= win_q - 1;
      if (tgl_now != tgl_q || i_phy_core_rst != pcr_q || i_cl_enable != clen_q ||
          i_dl_enable != dlen_q || w1c)
        unc_q <= 1'b1;
    end

  // ------------------------------------------------------------------ checks at the rising edge
  bit           rst_seen;         // presetn has been Low (time 0 included)
  bit           rel_seen;         // presetn has been released after that
  bit           rst_between;      // presetn Low since the previous rising edge
  bit           prst_prev;        // presetn at the previous rising edge
  bit           a1_is_rd;
  int           a1_w;
  logic [31:0]  e010;             // SVA-010: model value of the first access cycle
  bit           c010;             // SVA-010: compare this read
  logic [3:0]   st_cl_prev, a1_cl_cur, a1_cl_prev;
  logic [N*5-1:0] st_dl_prev, a1_dl_cur, a1_dl_prev;
  logic [31:0]  shadow [7];       // SVA-009: stored bits of the RW registers
  logic [31:0]  cfg_pq [7];       // SVA-003: cfg_* at the previous rising edge
  logic [31:0]  cfg_nq [7];       // SVA-003: cfg_* at the previous falling edge
  bit           wr_end_prev;      // SVA-003: the previous edge ended a first access of a write
  int           wr_w_prev;
  bit           p005;             // SVA-005: check pending at this edge
  int           p005_r;
  logic [31:0]  p005_v;
  logic [24:0]  seen1;            // SVA-011: flags read as 1 since their last clear
  logic [6:0][3:0][7:0] cnt_last; // SVA-011: last counter value read
  logic [6:0][3:0] cnt_has;
  int unsigned  ncyc;             // SVA-013: rising edges so far
  int           last_chg [7][4];

  initial begin
    for (int k = 0; k < 7; k++)
      for (int x = 0; x < 4; x++) last_chg[k][x] = -100;
    for (int r = 0; r < 7; r++) shadow[r] = RST_VAL[r];
  end

  always @(negedge i_rst_n_apb) begin
    rst_seen    = 1'b1;
    rst_between = 1'b1;
  end

  always @(negedge i_clk_apb) begin
    for (int r = 0; r < 7; r++) cfg_nq[r] = cfg_now(r);
    // REQ-402, REQ-424, REQ-425, REQ-426, REQ-427, REQ-428, REQ-429, REQ-409, REQ-413
    // NL: while presetn is Low the cfg_* outputs hold the reset values of Table 6-1 for the
    // configuration (SVA-004, also checked at the falling edges).
    if (rst_seen && !i_rst_n_apb)
      for (int r = 0; r < 7; r++)
        if (fail_now(3, cfg_now(r) === cfg_exp(r, RST_VAL[r])))
          $error("SVA-004 failed at %0t: cfg of register %0d is %h, reset value %h in reset",
                 $time, r, cfg_now(r), cfg_exp(r, RST_VAL[r]));
  end

  always @(posedge i_clk_apb) begin : p_check
    logic [31:0] cur;
    logic [31:0] rd;
    bit ok;
    ncyc++;
    if (!i_rst_n_apb) rst_seen = 1'b1;
    if (rst_seen && i_rst_n_apb) rel_seen = 1'b1;
    rd = o_apb_prdata;

    // ---------------------------------------------------------------- SVA-001
    // REQ-029, REQ-395, REQ-401, REQ-422
    // NL: an APB access is a setup cycle, then a first access cycle with pready Low, then a
    // second access cycle with pready High that ends the transfer (three pclk cycles, §5.3).
    if (acc1) begin
      if (fail_now(0, o_apb_pready === 1'b0))
        $error("SVA-001 failed at %0t: pready %b in the first access cycle", $time, o_apb_pready);
    end
    if (acc2)
      if (o_apb_pready !== 1'b1) begin
        fails[0]++;
        if (fails[0] <= 10)
          $error("SVA-001 failed at %0t: pready %b in the second access cycle", $time,
                 o_apb_pready);
      end

    // ---------------------------------------------------------------- SVA-002
    // REQ-422
    // NL: pslverr is Low at every cycle (no error response, Table 5-3).
    if (rst_seen)
      if (fail_now(1, o_apb_pslverr === 1'b0))
        $error("SVA-002 failed at %0t: pslverr %b", $time, o_apb_pslverr);

    // ---------------------------------------------------------------- SVA-003
    // REQ-057, REQ-214, REQ-400, REQ-423
    // NL: a cfg_* output changes only at the edge that ends the first access cycle of a write to
    // its register, or while presetn is Low; phy_core_rst and the enables never change it.
    if (rel_seen)
      for (int r = 0; r < 7; r++) begin
        cur = cfg_now(r);
        if (cur !== cfg_pq[r]) begin
          ok = rst_between || !i_rst_n_apb || (wr_end_prev && wr_w_prev == r && cur === cfg_nq[r]);
          if (fail_now(2, ok))
            $error("SVA-003 failed at %0t: cfg of register %0d changed %h -> %h without a write",
                   $time, r, cfg_pq[r], cur);
        end else if (cur !== cfg_nq[r] && !rst_between && i_rst_n_apb) begin
          void'(fail_now(2, 1'b0));
          if (fails[2] <= 10)
            $error("SVA-003 failed at %0t: cfg of register %0d changed between two edges",
                   $time, r);
        end
      end

    // ---------------------------------------------------------------- SVA-004
    // REQ-402, REQ-424, REQ-425, REQ-426, REQ-427, REQ-428, REQ-429, REQ-409, REQ-413
    // NL: while presetn is Low and at the first edge after its release, the cfg_* outputs hold the
    // reset values of Table 6-1 for the configuration (lane fields masked as in Table 6-2).
    if (rst_seen && (!i_rst_n_apb || !prst_prev))
      for (int r = 0; r < 7; r++)
        if (fail_now(3, cfg_now(r) === cfg_exp(r, RST_VAL[r])))
          $error("SVA-004 failed at %0t: cfg of register %0d is %h, reset value %h", $time, r,
                 cfg_now(r), cfg_exp(r, RST_VAL[r]));

    // ---------------------------------------------------------------- SVA-005
    // REQ-419, REQ-210, REQ-214, REQ-423, REQ-407, REQ-424, REQ-425, REQ-426, REQ-427,
    // REQ-428, REQ-429, REQ-412
    // NL: after the edge that ends the first access cycle of a write to a read-write register, the
    // cfg_* outputs of that register hold its written fields, the lane fields masked for the
    // configuration (field x of cfg_lane_map from lane_map field x, cfg_lane_pol from lane_pol).
    if (p005 && i_rst_n_apb && !rst_between)
      if (fail_now(4, cfg_now(p005_r) === cfg_exp(p005_r, p005_v)))
        $error("SVA-005 failed at %0t: cfg of register %0d is %h after the write, expected %h",
               $time, p005_r, cfg_now(p005_r), cfg_exp(p005_r, p005_v));
    p005 = 1'b0;
    if (acc1 && i_apb_pwrite && widx <= 6) begin
      p005   = 1'b1;
      p005_r = widx;
      p005_v = i_apb_pwdata & STO_MSK[widx];
    end

    // ---------------------------------------------------------------- read data (second access)
    if (acc2 && a1_is_rd) begin
      // -------------------------------------------------------------- SVA-006
      // REQ-401, REQ-403, REQ-406
      // NL: a read of an address without a register (0x40 to 0x7F) returns 0.
      if (a1_w >= 16)
        if (fail_now(5, rd === 32'd0))
          $error("SVA-006 failed at %0t: read of word 0x%h returned %h", $time, a1_w * 4, rd);
      // -------------------------------------------------------------- SVA-007
      // REQ-030, REQ-393, REQ-420, REQ-408, REQ-411, REQ-439, REQ-440
      // NL: a read returns 0 in every bit not listed in Table 6-2 and in the lane and counter
      // bits outside the configuration (lanes at or above PARA_NUM_LANES, counter bits at or
      // above PARA_CNT_WIDTH, lane_map bits not kept).
      if (fail_now(6, (rd & ~rd_mask(a1_w)) === 32'd0))
        $error("SVA-007 failed at %0t: read of word 0x%h returned %h, bits outside %h", $time,
               a1_w * 4, rd, rd_mask(a1_w));
      // -------------------------------------------------------------- SVA-008
      // REQ-055, REQ-212, REQ-216, REQ-407, REQ-430, REQ-431, REQ-414, REQ-415
      // NL: a read of STS_STATE returns in cl_state and in each dl_state_x the state input of the
      // first access cycle or of the cycle before it (no synchronizer: old or new state).
      if (a1_w == 7) begin
        ok = (rd[3:0] === a1_cl_cur) || (rd[3:0] === a1_cl_prev);
        for (int x = 0; x < N; x++)
          ok &= (rd[5*x+8 +: 5] === a1_dl_cur[5*x +: 5]) ||
                (rd[5*x+8 +: 5] === a1_dl_prev[5*x +: 5]);
        if (fail_now(7, ok))
          $error("SVA-008 failed at %0t: STS_STATE %h, inputs cl %h/%h dl %h/%h", $time, rd,
                 a1_cl_prev, a1_cl_cur, a1_dl_prev, a1_dl_cur);
      end
      // -------------------------------------------------------------- SVA-009
      // REQ-210, REQ-403, REQ-423, REQ-409, REQ-412, REQ-413
      // NL: a read of a read-write register returns its last written value or its reset value,
      // masked for the configuration (paddr bits 1:0 ignored).
      if (a1_w <= 6)
        if (fail_now(8, rd === (shadow[a1_w] & rd_mask(a1_w))))
          $error("SVA-009 failed at %0t: read of word 0x%h returned %h, expected %h", $time,
                 a1_w * 4, rd, shadow[a1_w] & rd_mask(a1_w));
      // -------------------------------------------------------------- SVA-010
      // REQ-393, REQ-054, REQ-394, REQ-059, REQ-060, REQ-212, REQ-215, REQ-396, REQ-397,
      // REQ-398, REQ-399, REQ-421, REQ-441, REQ-423, REQ-407, REQ-432, REQ-433, REQ-434,
      // REQ-435, REQ-436, REQ-437, REQ-438, REQ-410, REQ-411, REQ-439, REQ-440
      // NL: a read of STS_STICKY or of a counter register equals the model of this checker in its
      // first access cycle: each change of a toggle sets the flag and adds one to the saturating
      // counter at the third edge after it, no clear of a destination half is counted, a write of
      // 1 clears the flag and the counter at the end of its first access cycle, an event in that
      // cycle wins (flag 1, counter 1).
      if (c010)
        if (fail_now(9, rd === e010))
          $error("SVA-010 failed at %0t: read of word 0x%h returned %h, model %h", $time,
                 a1_w * 4, rd, e010);
      // -------------------------------------------------------------- SVA-011
      // REQ-215, REQ-398, REQ-399, REQ-421, REQ-400
      // NL: a flag that reads 1 reads 1 at every later read until a write of 1 to its bit or
      // presetn; a counter never reads less than before without a clear of its flag or presetn.
      if (a1_w == 8) begin
        if (fail_now(10, (rd[24:0] & seen1) === seen1))
          $error("SVA-011 failed at %0t: STS_STICKY %h lost flags %h", $time, rd, seen1);
        seen1 = seen1 | (rd[24:0] & rd_mask(8));
      end
      if (a1_w >= 9 && a1_w <= 15) begin
        ok = 1'b1;
        for (int x = 0; x < ((a1_w == 15) ? 1 : N); x++)
          if (cnt_has[a1_w-9][x] && rd[8*x +: 8] < cnt_last[a1_w-9][x]) ok = 1'b0;
        if (fail_now(10, ok))
          $error("SVA-011 failed at %0t: counter word 0x%h read %h, below an earlier read", $time,
                 a1_w * 4, rd);
        for (int x = 0; x < ((a1_w == 15) ? 1 : N); x++) begin
          cnt_last[a1_w-9][x] = rd[8*x +: 8];
          cnt_has[a1_w-9][x]  = 1'b1;
        end
      end
    end

    // ---------------------------------------------------------------- first access cycle
    if (acc1) begin
      a1_is_rd   = !i_apb_pwrite;
      a1_w       = widx;
      a1_cl_cur  = i_sts_cl_state;
      a1_cl_prev = st_cl_prev;
      a1_dl_cur  = i_sts_dl_state;
      a1_dl_prev = st_dl_prev;
      c010       = 1'b0;
      if (!i_apb_pwrite && widx >= 8 && widx <= 15) begin
        if (win_q != 0)   skip_win++;
        else if (unc_q)   skip_unc++;
        else begin
          c010 = 1'b1;
          e010 = mdl_rd(widx);
        end
      end
      if (i_apb_pwrite && widx <= 6) shadow[widx] = i_apb_pwdata & STO_MSK[widx];
      if (w1c)
        for (int b = 0; b < 25; b++)
          if (i_apb_pwdata[b] && rd_mask(8) & (32'd1 << b)) begin
            seen1[b] = 1'b0;
            if (b == 24) cnt_has[6][0] = 1'b0;
            else         cnt_has[b/4][b%4] = 1'b0;
          end
    end

    // ---------------------------------------------------------------- SVA-012
    // REQ-029, REQ-402
    // NL: no output is X or Z at any edge after the release of presetn.
    if (rel_seen)
      if (fail_now(11, !$isunknown({o_apb_prdata, o_apb_pready, o_apb_pslverr,
                                    o_cfg_hs_settle_cyc, o_cfg_clk_settle_cyc, o_cfg_tinit_cyc,
                                    o_cfg_hs_rx_timeout_cyc, o_cfg_esc_timeout_cyc,
                                    o_cfg_eot_skip_bytes, o_cfg_lane_map, o_cfg_lane_pol})))
        $error("SVA-012 failed at %0t: an output is X or Z (prdata %h pready %b pslverr %b)", $time,
               o_apb_prdata, o_apb_pready, o_apb_pslverr);

    // ---------------------------------------------------------------- SVA-013
    // REQ-061
    // NL: environment: two changes of one status toggle are at least three pclk cycles apart; a
    // failure is a fault of the bench (the receiver core it plays), not of the design.
    for (int k = 0; k < 7; k++)
      for (int x = 0; x < 4; x++)
        if (tgl_now[k][x] !== tgl_q[k][x] && ncyc > 1) begin
          if (fail_now(12, int'(ncyc) - last_chg[k][x] >= 3))
            $error({"SVA-013 ENVIRONMENT fault at %0t: toggle %0d of lane %0d changed %0d cycles",
                    " after its last change"}, $time, k, x, int'(ncyc) - last_chg[k][x]);
          last_chg[k][x] = ncyc;
        end

    // ---------------------------------------------------------------- state of the next edge
    if (!i_rst_n_apb) begin
      for (int r = 0; r < 7; r++) shadow[r] = RST_VAL[r];
      seen1   = '0;
      cnt_has = '0;
      p005    = 1'b0;
    end
    for (int r = 0; r < 7; r++) cfg_pq[r] = cfg_now(r);
    wr_end_prev = acc1 && i_apb_pwrite;
    wr_w_prev   = widx;
    st_cl_prev  = i_sts_cl_state;
    st_dl_prev  = i_sts_dl_state;
    prst_prev   = i_rst_n_apb;
    rst_between = 1'b0;
  end

  // A presetn assertion between two edges also clears the trackers at once.
  always @(negedge i_rst_n_apb) begin
    for (int r = 0; r < 7; r++) shadow[r] = RST_VAL[r];
    seen1   = '0;
    cnt_has = '0;
    p005    = 1'b0;
  end

  // ------------------------------------------------------------------ report
  function automatic int unsigned fail_total();   // faults of the design: SVA-001 to SVA-012
    fail_total = 0;
    for (int k = 0; k < LP_N - 1; k++) fail_total += fails[k];
  endfunction

  function automatic int unsigned env_fail_total();   // faults of the environment: SVA-013
    return fails[LP_N-1];
  endfunction

  task automatic report();
    string tail;
    for (int k = 0; k < LP_N; k++) begin
      tail = "";
      if (hits[k] == 0) tail = "  (not exercised in this test)";
      $display("SVA  %-8s %-64s %s hits %0d fails %0d%s", id[k], text[k], req[k], hits[k],
               fails[k], tail);
    end
    tail = "";
    if (unc_q) tail = " (uncertain now)";
    $display({"NOTE SVA-010 reads not compared: %0d in the window after a release of presetn,",
              " %0d with the model uncertain%s"}, skip_win, skip_unc, tail);
  endtask
endmodule
