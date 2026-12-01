// Bench of the unit cfg_status (Configuration and Status, Block No. 8): plain SystemVerilog,
// no UVM. Every stimulus and expected value comes from the specification
// (spec/ftel_dphy_rx_cfg_status_spec.md) and the verification contract
// (schemas/verification_contract.json), never from RTL (VER-01).
// u_dut is cfg_status_dut: the contract shell (syntax only) or the adapter with the RTL (Phase 5).
// u_sva is the checker cfg_status_sva on the same signals.
//
// Reference model (in this file, cycle accurate, written apart from the model of the checker).
// Edge t is the rising edge of pclk whose index is t; the bench drives every input at the falling
// edge before the edge it is meant for ("slot t"), so the value is the one of cycle t.
// - Event channel (Part 4 section 3, §4.1): a toggle changed in slot t is taken by the first
//   level of the synchronizer at edge t and by the second at edge t+1; the edge register follows
//   one edge later, so the XOR is the event in cycle t+2 and the flag and the counter change at
//   edge t+2. A read whose first access cycle is cycle t+3 or later returns the new value.
// - Flag and counter (§4.10, Part 4 section 3): the event sets the flag and adds one to the
//   counter of PARA_CNT_WIDTH bits, which saturates at all ones. A write of 1 to the flag clears
//   the flag and the counter at the edge that ends the first access cycle of the write (§5.3); an
//   event in that cycle wins: flag 1, counter 1. Flags of lanes at or above PARA_NUM_LANES do not
//   exist.
// - Clears of the destination halves (Part 4 section 4): core clear = reset synchronizer of pclk
//   on phy_core_rst inverted (asserted at once, released at the second edge after the fall);
//   enables = 2-level synchronizers and a register of the AND per lane, reset by the core clear;
//   lane clear x = reset synchronizer on (core clear and register x), asserted right after the
//   edge where the register falls. Lane clear x holds the errsoths, errsotsynchs and erreotsync
//   channels of lane x, the core clear the others. A held destination half is 0; a clear never
//   counts; flags and counters keep their values (§4.10).
// - presetn (Table 5-3, §4.10): asynchronous assertion, release at a falling edge (synchronized
//   by the integration). It resets the registers, the flags, the counters and the destination
//   halves. The model does not reset the cells of the clears with it (Part 4 section 4 names only
//   phy_core_rst and the enables); the specification does not say, so after each release the
//   bench keeps QUIET cycles without toggle, phy_core_rst or enable change and without APB
//   access, after which both readings agree (see also the header of the checker).
// - Registers (chapter 6, Part 4 section 2): a write takes effect at the edge that ends the first
//   access cycle; a read returns the values of the first access cycle; STS_STATE returns the
//   state inputs of the first access cycle or of the cycle before (no synchronizer, §4.10). Bits
//   not listed and lane fields outside the configuration read 0; CFG_LANE stores 12 bits for 4
//   lanes and shows the bits that chapter 6 keeps; cfg_lane_map field x is the low
//   PARA_LANE_SEL_W bits of lane_map field x with the bits not kept at 0.
// The bench plays the receiver core for the status toggles: it clears every toggle at the
// assertion of phy_core_rst, the three Block No. 4 toggles of lane x in the cycle where lane clear
// x starts (§4.10, Part 4 section 4), and keeps two changes of one toggle at least three cycles
// apart (§4.1).
// Every read is compared with the model by the APB manager; every cfg_* output is compared with
// the model at every falling edge of pclk. Coverage bins of the contract print as "COVBIN <text>".
// Ends with "RESULT: ALL PASS" and exit status 0, or "RESULT: FAIL" and exit status 1: VCS ends
// with status 0 even after $fatal, so a failed run calls exit() of the C library after $fflush
// (VER-08).
// Parameters: +define+CFS_NUM_LANES=<1|2|4> +define+CFS_CNT_WIDTH=<1..8> (defaults 4 and 8);
// PARA_LANE_SEL_W is derived (Table 3-1). Run: simv +TC=tc_001 (seed: +ntb_random_seed=<n>).
`timescale 1ns/1ps
`ifndef CFS_NUM_LANES
`define CFS_NUM_LANES 4
`endif
`ifndef CFS_CNT_WIDTH
`define CFS_CNT_WIDTH 8
`endif
module tb_cfg_status;
  import "DPI-C" function void exit(input int status);

  // ------------------------------------------------------------------ parameters (Table 3-1)
  localparam int N       = `CFS_NUM_LANES;
  localparam int W       = `CFS_CNT_WIDTH;
  localparam int SW      = (N <= 2) ? 1 : 2;
  localparam int KEEP    = (N == 4) ? 2 : (N == 2) ? 1 : 0;   // lane_map bits kept (Table 6-2)
  localparam int CNT_MAX = (1 << W) - 1;
  localparam int QUIET   = 20;

  // Offsets (Table 6-1)
  localparam bit [6:0] A_HS_SETTLE = 7'h00, A_CLK_SETTLE = 7'h04, A_TINIT = 7'h08;
  localparam bit [6:0] A_HS_TO = 7'h0C, A_ESC_TO = 7'h10, A_EOT = 7'h14, A_LANE = 7'h18;
  localparam bit [6:0] A_STATE = 7'h1C, A_STICKY = 7'h20, A_CNT_CL = 7'h3C;

  // Reset values (Table 6-1) and stored bits (Table 6-2; CFG_LANE stored for 4 lanes)
  localparam bit [31:0] RST_VAL [7] = '{32'h0000_0013, 32'h0000_0021, 32'h0000_4E20,
                                        32'h0004_0000, 32'h0004_0000, 32'h0000_000E,
                                        32'h0000_00E4};
  localparam bit [31:0] STORE   [7] = '{32'h0000_00FF, 32'h0000_00FF, 32'h0000_FFFF,
                                        32'h000F_FFFF, 32'h000F_FFFF, 32'h0000_003F,
                                        32'h0000_0FFF};
  // Read masks per configuration, written out from Table 6-2
  localparam bit [31:0] LANE_RD   = (N == 4) ? 32'h0000_0FFF : (N == 2) ? 32'h0000_0305 :
                                                                          32'h0000_0100;
  localparam bit [31:0] LANE_RST  = (N == 4) ? 32'h0000_00E4 : (N == 2) ? 32'h0000_0004 :
                                                                          32'h0000_0000;
  localparam bit [31:0] STATE_RD  = (N == 4) ? 32'h0FFF_FF0F : (N == 2) ? 32'h0003_FF0F :
                                                                          32'h0000_1F0F;
  localparam bit [31:0] FLAG_RD   = (N == 4) ? 32'h01FF_FFFF : (N == 2) ? 32'h0133_3333 :
                                                                          32'h0111_1111;
  localparam bit [31:0] CNT_RD    = (N == 4) ? {4{8'(CNT_MAX)}} :
                                    (N == 2) ? {16'd0, {2{8'(CNT_MAX)}}} : {24'd0, 8'(CNT_MAX)};

  // ------------------------------------------------------------------ pins
  logic              clk = 1'b0;
  logic              presetn = 1'b1;
  logic              psel = 1'b0;
  logic              penable = 1'b0;
  logic              pwrite = 1'b0;
  logic [6:0]        paddr = '0;
  logic [31:0]       pwdata = '0;
  wire  [31:0]       prdata;
  wire               pready;
  wire               pslverr;
  wire  [7:0]        cfg_hs_settle;
  wire  [7:0]        cfg_clk_settle;
  wire  [15:0]       cfg_tinit;
  wire  [19:0]       cfg_hs_to;
  wire  [19:0]       cfg_esc_to;
  wire  [5:0]        cfg_eot;
  wire  [N*SW-1:0]   cfg_lane_map;
  wire  [N-1:0]      cfg_lane_pol;
  logic [3:0]        cl_state = '0;
  logic [N*5-1:0]    dl_state = '0;
  logic [24:0]       tgl = '0;         // toggle of channel b: bit 4k+x of STS_STICKY, 24 cl_abort
  logic              phy_core_rst = 1'b0;
  logic              cl_enable = 1'b1;
  logic [N-1:0]      dl_enable = '1;
  wire  [N-1:0]      t_soths, t_sotsync, t_eotsync, t_hsto, t_esc, t_escto;

  for (genvar x = 0; x < N; x++) begin : g_tgl
    assign t_soths[x]   = tgl[x];
    assign t_sotsync[x] = tgl[4+x];
    assign t_eotsync[x] = tgl[8+x];
    assign t_hsto[x]    = tgl[12+x];
    assign t_esc[x]     = tgl[16+x];
    assign t_escto[x]   = tgl[20+x];
  end

  always #2.5 clk = ~clk;   // pclk = core_clk, 200 MHz (Table 4-1)

  cfg_status_dut #(.PARA_NUM_LANES(N), .PARA_CNT_WIDTH(W), .PARA_LANE_SEL_W(SW)) u_dut (
    .i_clk_apb(clk), .i_rst_n_apb(presetn), .i_apb_psel(psel), .i_apb_penable(penable),
    .i_apb_pwrite(pwrite), .i_apb_paddr(paddr), .i_apb_pwdata(pwdata), .o_apb_prdata(prdata),
    .o_apb_pready(pready), .o_apb_pslverr(pslverr), .o_cfg_hs_settle_cyc(cfg_hs_settle),
    .o_cfg_clk_settle_cyc(cfg_clk_settle), .o_cfg_tinit_cyc(cfg_tinit),
    .o_cfg_hs_rx_timeout_cyc(cfg_hs_to), .o_cfg_esc_timeout_cyc(cfg_esc_to),
    .o_cfg_eot_skip_bytes(cfg_eot), .o_cfg_lane_map(cfg_lane_map), .o_cfg_lane_pol(cfg_lane_pol),
    .i_sts_cl_state(cl_state), .i_sts_dl_state(dl_state), .i_sts_errsoths_tgl(t_soths),
    .i_sts_errsotsynchs_tgl(t_sotsync), .i_sts_erreotsync_tgl(t_eotsync),
    .i_sts_hs_rx_timeout_tgl(t_hsto), .i_sts_erresc_tgl(t_esc), .i_sts_esc_timeout_tgl(t_escto),
    .i_sts_cl_abort_tgl(tgl[24]), .i_phy_core_rst(phy_core_rst), .i_cl_enable(cl_enable),
    .i_dl_enable(dl_enable)
  );

  cfg_status_sva #(.PARA_NUM_LANES(N), .PARA_CNT_WIDTH(W), .PARA_LANE_SEL_W(SW)) u_sva (
    .i_clk_apb(clk), .i_rst_n_apb(presetn), .i_apb_psel(psel), .i_apb_penable(penable),
    .i_apb_pwrite(pwrite), .i_apb_paddr(paddr), .i_apb_pwdata(pwdata), .o_apb_prdata(prdata),
    .o_apb_pready(pready), .o_apb_pslverr(pslverr), .o_cfg_hs_settle_cyc(cfg_hs_settle),
    .o_cfg_clk_settle_cyc(cfg_clk_settle), .o_cfg_tinit_cyc(cfg_tinit),
    .o_cfg_hs_rx_timeout_cyc(cfg_hs_to), .o_cfg_esc_timeout_cyc(cfg_esc_to),
    .o_cfg_eot_skip_bytes(cfg_eot), .o_cfg_lane_map(cfg_lane_map), .o_cfg_lane_pol(cfg_lane_pol),
    .i_sts_cl_state(cl_state), .i_sts_dl_state(dl_state), .i_sts_errsoths_tgl(t_soths),
    .i_sts_errsotsynchs_tgl(t_sotsync), .i_sts_erreotsync_tgl(t_eotsync),
    .i_sts_hs_rx_timeout_tgl(t_hsto), .i_sts_erresc_tgl(t_esc), .i_sts_esc_timeout_tgl(t_escto),
    .i_sts_cl_abort_tgl(tgl[24]), .i_phy_core_rst(phy_core_rst), .i_cl_enable(cl_enable),
    .i_dl_enable(dl_enable)
  );

  // ------------------------------------------------------------------ scoreboard bookkeeping
  int    cyc;         // index of the last rising edge of pclk
  bit    apb_abort;   // presetn ended the current access
  int    errors;
  int    n_reads;
  string tc_name;

  function automatic void sb_error(input string msg);
    errors++;
    if (errors <= 30) $display("ERROR at %0t (edge %0d): %s", $time, cyc, msg);
  endfunction

  function automatic void expect_eq(input string what, input logic [31:0] got,
                                    input logic [31:0] exp);
    if (got !== exp) sb_error($sformatf("%s: %h, expected %h", what, got, exp));
  endfunction

  // ------------------------------------------------------------------ channels
  // Channel b is the bit of its flag in STS_STICKY: kind b/4 (0 errsoths, 1 errsotsynchs,
  // 2 erreotsync, 3 hs_rx_timeout, 4 erresc, 5 esc_timeout) on lane b%4, and b = 24 cl_abort.
  function automatic bit ch_on(input int b);
    return (b == 24) || (b < 24 && (b % 4) < N);
  endfunction

  function automatic bit [6:0] cnt_addr(input int b);   // counter register of channel b
    return (b == 24) ? A_CNT_CL : 7'(7'h24 + 4 * (b / 4));
  endfunction

  function automatic int cnt_sh(input int b);           // first bit of its counter field
    return (b == 24) ? 0 : 8 * (b % 4);
  endfunction

  // ------------------------------------------------------------------ reference model state
  bit [31:0]    m_rw  [7];      // stored bits of the read-write registers
  bit           m_flag[25];
  int           m_cnt [25];
  bit           m_d1  [25];     // destination half: first and second level, edge register
  bit           m_d2  [25];
  bit           m_d3  [25];
  bit           m_cc1, m_cc2;   // core clear synchronizer; m_cc2 = 1: core clear released
  bit           m_cls1, m_cls2;
  bit           m_dls1[4], m_dls2[4], m_and[4];
  bit           m_lc1 [4], m_lc2[4];   // lane clear synchronizers; m_lc2 = 1: released
  int           quiet_cnt;      // cycles left of the quiet window after presetn
  int           freeze;         // > 0: no toggle change (before a phy_core_rst assertion)
  int           ev_permille;    // random toggle changes of the receiver core, per channel and cycle
  bit [3:0]     st_cl_prev;
  bit [N*5-1:0] st_dl_prev;
  bit           a1_valid;       // the APB manager is in a first access cycle (§5.3)
  bit           a1_wr;
  int           a1_w;
  bit [31:0]    a1_wdata;
  bit [31:0]    m_rd;           // read captured at the end of the first access cycle
  int           m_rd_cyc;
  bit [3:0]     m_rd_cl [2];    // STS_STATE: 0 the cycle before, 1 the first access cycle
  bit [N*5-1:0] m_rd_dl [2];
  int           last_chg[25];   // slot of the last change of each toggle
  int           last_ev [25];
  int           last_clr[25];
  bit           cfg_chk_on;

  function automatic bit clr_n(input int b);   // the clear of channel b is released
    return (b < 12) ? m_lc2[b%4] : m_cc2;
  endfunction

  function automatic bit [31:0] rmask(input int w);   // bits a read of word w may show
    case (w)
      0, 1:                   return 32'h0000_00FF;
      2:                      return 32'h0000_FFFF;
      3, 4:                   return 32'h000F_FFFF;
      5:                      return 32'h0000_003F;
      6:                      return LANE_RD;
      7:                      return STATE_RD;
      8:                      return FLAG_RD;
      9, 10, 11, 12, 13, 14:  return CNT_RD;
      15:                     return 32'(CNT_MAX);
      default:                return 32'h0;
    endcase
  endfunction

  function automatic bit [31:0] mdl_read(input int w);   // value of word w now (not STS_STATE)
    bit [31:0] v;
    v = '0;
    if (w <= 6) v = m_rw[w] & rmask(w);
    else if (w == 8) begin
      for (int b = 0; b < 25; b++) v[b] = ch_on(b) && m_flag[b];
    end else if (w >= 9 && w <= 14) begin
      for (int x = 0; x < N; x++) v[8*x +: 8] = 8'(m_cnt[4*(w-9)+x]);
    end else if (w == 15) v[7:0] = 8'(m_cnt[24]);
    return v;
  endfunction

  function automatic bit [N*SW-1:0] exp_lane_map(input bit [31:0] s);
    bit [N*SW-1:0] v;
    v = '0;
    for (int x = 0; x < N; x++)
      for (int b = 0; b < KEEP; b++) v[x*SW+b] = s[2*x+b];
    return v;
  endfunction

  function automatic void mdl_presetn_assert();
    for (int r = 0; r < 7; r++) m_rw[r] = RST_VAL[r];
    for (int b = 0; b < 25; b++) begin
      m_flag[b] = 1'b0;
      m_cnt[b]  = 0;
      m_d1[b]   = 1'b0;
      m_d2[b]   = 1'b0;
      m_d3[b]   = 1'b0;
    end
    a1_valid  = 1'b0;
    quiet_cnt = QUIET;
  endfunction

  function automatic void mdl_core_assert();   // phy_core_rst rises: every clear at once
    m_cc1  = 1'b0;
    m_cc2  = 1'b0;
    m_cls1 = 1'b0;
    m_cls2 = 1'b0;
    for (int x = 0; x < 4; x++) begin
      m_dls1[x] = 1'b0;
      m_dls2[x] = 1'b0;
      m_and[x]  = 1'b0;
      m_lc1[x]  = 1'b0;
      m_lc2[x]  = 1'b0;
    end
    for (int b = 0; b < 25; b++) begin
      m_d1[b] = 1'b0;
      m_d2[b] = 1'b0;
      m_d3[b] = 1'b0;
    end
  endfunction

  // ------------------------------------------------------------------ coverage of the contract
  localparam int NB = 43;
  localparam int CB_SAT_KIND = 0,  CB_EV_CH = 1,     CB_ST_ACC1 = 2,   CB_PCR_T1 = 3;
  localparam int CB_DIS_B4 = 4,    CB_WR_RW = 5,     CB_EN_NEAR = 6,   CB_RISE_FALL = 7;
  localparam int CB_THREE = 8,     CB_ALL1 = 9,      CB_STATE_ALL = 10, CB_CLEN_T1 = 11;
  localparam int CB_EV_CORE_DIS = 12, CB_PCR_FLAGS = 13, CB_EV_SAME = 14, CB_EV_PM1 = 15;
  localparam int CB_CLR_ONE = 16,  CB_DIS_CFG = 17,  CB_PRST_T1 = 18,  CB_PRST_PCR = 19;
  localparam int CB_RD_UNMAP = 20, CB_PRST_ACC = 21, CB_PADDR = 22,    CB_B2B = 23;
  localparam int CB_CNT_ACC2 = 24, CB_WR_UNMAP = 25, CB_EV_LANE = 26,  CB_LANE_MAP = 27;
  localparam int CB_LANE_POL = 28, CB_CL_CODES = 29, CB_DL_CODES = 30, CB_EV_B4 = 31;
  localparam int CB_EV_HSTO = 32,  CB_EV_ESC = 33,   CB_EV_CL = 34,    CB_PCR_1CYC = 35;
  localparam int CB_DL_LOW = 36,   CB_ABSENT = 37,   CB_RST_RW = 38,   CB_FLAG_ALL = 39;
  localparam int CB_CNT_RD = 40,   CB_CFG_LANE = 41, CB_CL_SAT = 42;
  string cov_name [NB];
  bit    cov_hit  [NB];
  bit    cv_sat_kind[7], cv_ev[25], cv_flag[25], cv_cnt_rd[25], cv_wr_rw[7], cv_all1[16];
  bit    cv_rd_un[16], cv_wr_un[16], cv_lsb[4], cv_lm[256], cv_lp[16], cv_cfgl[4096];
  bit    cv_cl_code[16], cv_dl_code[4][32], cv_dl_low[4], cv_rise, cv_fall, cv_pm1_b, cv_pm1_a;
  int    cv_pcr_run;
  int    last_en_slot[4], last_tgl_slot[4];
  int    apb_last_end;

  initial begin
    cov_name[CB_SAT_KIND]    = "counter saturated on every channel kind";
    cov_name[CB_EV_CH]       = "event on every channel";
    cov_name[CB_ST_ACC1]     = "state change in the first access cycle of a read";
    cov_name[CB_PCR_T1]      = "phy_core_rst with source toggles at 1";
    cov_name[CB_DIS_B4]      = "lane disable with Block No. 4 toggles at 1";
    cov_name[CB_WR_RW]       = "write of every RW register";
    cov_name[CB_EN_NEAR]     = "lane enable changed close to an event";
    cov_name[CB_RISE_FALL]   = "rising and falling toggle";
    cov_name[CB_THREE]       = "two events of one channel exactly three cycles apart";
    cov_name[CB_ALL1]        = "all-ones write to every register";
    cov_name[CB_STATE_ALL]   = "every state code read";
    cov_name[CB_CLEN_T1]     = "cl_enable Low with toggles at 1";
    cov_name[CB_EV_CORE_DIS] = "event on a core-clear channel during a lane disable";
    cov_name[CB_PCR_FLAGS]   = "phy_core_rst with flags and counters not 0";
    cov_name[CB_EV_SAME]     = "event in the same cycle as the clear of its flag";
    cov_name[CB_EV_PM1]      = "event one cycle before and after the clear of its flag";
    cov_name[CB_CLR_ONE]     = "clear of one flag while other lanes hold flags";
    cov_name[CB_DIS_CFG]     = "lane disable with a configuration not at reset";
    cov_name[CB_PRST_T1]     = "presetn release with a toggle at 1 and phy_core_rst Low";
    cov_name[CB_PRST_PCR]    = "presetn release with phy_core_rst High";
    cov_name[CB_RD_UNMAP]    = "read of every unmapped word";
    cov_name[CB_PRST_ACC]    = "presetn asserted between clock edges during an access";
    cov_name[CB_PADDR]       = "access with paddr bits 1:0 at 1, 2 and 3";
    cov_name[CB_B2B]         = "back-to-back accesses without idle cycle";
    cov_name[CB_CNT_ACC2]    = "counter change in the second access cycle of a read";
    cov_name[CB_WR_UNMAP]    = "write to every unmapped word";
    cov_name[CB_EV_LANE]     = "event on every lane";
    cov_name[CB_LANE_MAP]    = "every value of lane_map";
    cov_name[CB_LANE_POL]    = "every value of lane_pol";
    cov_name[CB_CL_CODES]    = "every clock-lane state code read";
    cov_name[CB_DL_CODES]    = "every data-lane state code read on every lane";
    cov_name[CB_EV_B4]       = "event on every Block No. 4 channel";
    cov_name[CB_EV_HSTO]     = "event on every HS timeout channel";
    cov_name[CB_EV_ESC]      = "event on every escape channel";
    cov_name[CB_EV_CL]       = "event on the clock-lane channel";
    cov_name[CB_PCR_1CYC]    = "phy_core_rst pulse of one cycle";
    cov_name[CB_DL_LOW]      = "dl_enable_x Low on every lane";
    cov_name[CB_ABSENT]      = "write of 1 to a flag of an absent lane";
    cov_name[CB_RST_RW]      = "reset with every RW register not at reset";
    cov_name[CB_FLAG_ALL]    = "every flag bit set";
    cov_name[CB_CNT_RD]      = "every counter field read";
    cov_name[CB_CFG_LANE]    = "every value of CFG_LANE bits 11:0";
    cov_name[CB_CL_SAT]      = "clock-lane counter saturated";
    for (int b = 0; b < 25; b++) begin
      last_chg[b] = -100;
      last_ev[b]  = -100;
      last_clr[b] = -100;
    end
    for (int x = 0; x < 4; x++) begin
      last_en_slot[x]  = -100;
      last_tgl_slot[x] = -100;
    end
    apb_last_end = -100;
  end

  function automatic bit all_on(input bit v [25]);   // every channel of the configuration
    for (int b = 0; b < 25; b++) if (ch_on(b) && !v[b]) return 1'b0;
    return 1'b1;
  endfunction

  function automatic bit kinds_on(input bit v [25], input int k0, input int k1);
    for (int b = 0; b < 24; b++) if (ch_on(b) && b / 4 >= k0 && b / 4 <= k1 && !v[b]) return 1'b0;
    return 1'b1;
  endfunction

  function automatic void cov_final();
    bit ok;
    cov_hit[CB_EV_CH]     = all_on(cv_ev);
    cov_hit[CB_FLAG_ALL]  = all_on(cv_flag);
    cov_hit[CB_CNT_RD]    = all_on(cv_cnt_rd);
    cov_hit[CB_EV_B4]     = kinds_on(cv_ev, 0, 2);
    cov_hit[CB_EV_HSTO]   = kinds_on(cv_ev, 3, 3);
    cov_hit[CB_EV_ESC]    = kinds_on(cv_ev, 4, 5);
    cov_hit[CB_EV_CL]     = cv_ev[24];
    cov_hit[CB_RISE_FALL] = cv_rise && cv_fall;
    cov_hit[CB_EV_PM1]    = cv_pm1_b && cv_pm1_a;
    cov_hit[CB_PADDR]     = cv_lsb[1] && cv_lsb[2] && cv_lsb[3];
    ok = 1'b1;
    for (int k = 0; k < 7; k++) ok &= cv_sat_kind[k];
    cov_hit[CB_SAT_KIND] = ok;
    cov_hit[CB_CL_SAT]   = cv_sat_kind[6];
    ok = 1'b1;
    for (int r = 0; r < 7; r++) ok &= cv_wr_rw[r];
    cov_hit[CB_WR_RW] = ok;
    ok = 1'b1;
    for (int w = 0; w < 16; w++) ok &= cv_all1[w];
    cov_hit[CB_ALL1] = ok;
    ok = 1'b1;
    for (int w = 0; w < 16; w++) ok &= cv_rd_un[w];
    cov_hit[CB_RD_UNMAP] = ok;
    ok = 1'b1;
    for (int w = 0; w < 16; w++) ok &= cv_wr_un[w];
    cov_hit[CB_WR_UNMAP] = ok;
    ok = 1'b1;
    for (int x = 0; x < N; x++) begin
      bit lane_ev;
      lane_ev = 1'b0;
      for (int k = 0; k < 6; k++) lane_ev |= cv_ev[4*k+x];
      ok &= lane_ev;
    end
    cov_hit[CB_EV_LANE] = ok;
    ok = 1'b1;
    for (int v = 0; v < 256; v++) ok &= cv_lm[v];
    cov_hit[CB_LANE_MAP] = ok;
    ok = 1'b1;
    for (int v = 0; v < 16; v++) ok &= cv_lp[v];
    cov_hit[CB_LANE_POL] = ok;
    ok = 1'b1;
    for (int v = 0; v < 4096; v++) ok &= cv_cfgl[v];
    cov_hit[CB_CFG_LANE] = ok;
    ok = 1'b1;
    for (int v = 0; v <= 10; v++) ok &= cv_cl_code[v];
    cov_hit[CB_CL_CODES] = ok;
    ok = 1'b1;
    for (int x = 0; x < N; x++)
      for (int v = 0; v <= 16; v++) ok &= cv_dl_code[x][v];
    cov_hit[CB_DL_CODES]  = ok;
    cov_hit[CB_STATE_ALL] = cov_hit[CB_CL_CODES] && cov_hit[CB_DL_CODES];
    ok = 1'b1;
    for (int x = 0; x < N; x++) ok &= cv_dl_low[x];
    cov_hit[CB_DL_LOW] = ok;
  endfunction

  // ------------------------------------------------------------------ reference model, each edge
  always @(posedge clk) begin : p_model
    bit ev  [25];
    bit clr [25];
    bit cc2_o;
    bit and_o [4];
    cyc++;
    if (presetn && quiet_cnt > 0) quiet_cnt--;
    for (int b = 0; b < 25; b++) begin
      ev[b]  = ch_on(b) && (m_d2[b] != m_d3[b]);
      clr[b] = 1'b0;
    end
    // APB (§5.3): this edge ends the first access cycle of the access of the manager
    if (a1_valid && presetn) begin
      if (!a1_wr) begin
        m_rd       = mdl_read(a1_w);
        m_rd_cl[0] = st_cl_prev;
        m_rd_cl[1] = cl_state;
        m_rd_dl[0] = st_dl_prev;
        m_rd_dl[1] = dl_state;
        m_rd_cyc   = cyc;
        if (a1_w == 7 && (cl_state != st_cl_prev || dl_state != st_dl_prev))
          cov_hit[CB_ST_ACC1] = 1'b1;
        for (int b = 0; b < 25; b++)
          if (ev[b] && ((a1_w == 8) || (cnt_addr(b) == 7'(4 * a1_w))))
            cov_hit[CB_CNT_ACC2] = 1'b1;
        if (a1_w >= 9 && a1_w <= 14)
          for (int x = 0; x < N; x++) cv_cnt_rd[4*(a1_w-9)+x] = 1'b1;
        if (a1_w == 15) cv_cnt_rd[24] = 1'b1;
        if (a1_w >= 16) cv_rd_un[a1_w-16] = 1'b1;
      end else begin
        if (a1_w <= 6) begin
          m_rw[a1_w] = a1_wdata & STORE[a1_w];
          cv_wr_rw[a1_w] = 1'b1;
        end
        if (a1_w == 6) begin
          cv_lm[a1_wdata[7:0]]   = 1'b1;
          cv_lp[a1_wdata[11:8]]  = 1'b1;
          cv_cfgl[a1_wdata[11:0]] = 1'b1;
        end
        if (a1_w < 16 && a1_wdata == 32'hFFFF_FFFF) cv_all1[a1_w] = 1'b1;
        if (a1_w >= 16) cv_wr_un[a1_w-16] = 1'b1;
        if (a1_w == 8) begin
          for (int b = 0; b < 25; b++) clr[b] = ch_on(b) && a1_wdata[b];
          for (int b = 0; b < 24; b++)
            if (!ch_on(b) && a1_wdata[b]) cov_hit[CB_ABSENT] = 1'b1;
          for (int b = 0; b < 25; b++)
            if (clr[b] && m_flag[b]) begin
              if (last_ev[b] == cyc - 1) cv_pm1_b = 1'b1;
              for (int c = 0; c < 25; c++)
                if (!clr[c] && m_flag[c] && (c == 24 || b == 24 || c % 4 != b % 4))
                  cov_hit[CB_CLR_ONE] = 1'b1;
            end
        end
      end
    end
    a1_valid = 1'b0;
    // sticky flags and counters (§4.10, Part 4 section 3)
    if (presetn)
      for (int b = 0; b < 25; b++) begin
        if (ev[b]) begin
          cv_ev[b] = 1'b1;
          if (m_d2[b]) cv_rise = 1'b1; else cv_fall = 1'b1;
          if (m_cnt[b] == CNT_MAX) cv_sat_kind[(b == 24) ? 6 : b / 4] = 1'b1;
          if (clr[b]) cov_hit[CB_EV_SAME] = 1'b1;
          if (last_clr[b] == cyc - 1) cv_pm1_a = 1'b1;
          if (last_ev[b] == cyc - 3) cov_hit[CB_THREE] = 1'b1;
          if (b >= 12 && m_cc2)
            for (int x = 0; x < N; x++) if (!m_lc2[x]) cov_hit[CB_EV_CORE_DIS] = 1'b1;
          m_flag[b]  = 1'b1;
          m_cnt[b]   = clr[b] ? 1 : ((m_cnt[b] == CNT_MAX) ? CNT_MAX : m_cnt[b] + 1);
          last_ev[b] = cyc;
        end else if (clr[b]) begin
          m_flag[b] = 1'b0;
          m_cnt[b]  = 0;
        end
        if (clr[b]) last_clr[b] = cyc;
        if (m_flag[b]) cv_flag[b] = 1'b1;
      end
    // destination halves: shift, unless held in their clear at this edge
    for (int b = 0; b < 25; b++)
      if (!presetn || !clr_n(b)) begin
        m_d1[b] = 1'b0;
        m_d2[b] = 1'b0;
        m_d3[b] = 1'b0;
      end else begin
        m_d3[b] = m_d2[b];
        m_d2[b] = m_d1[b];
        m_d1[b] = tgl[b];
      end
    // clears (Part 4 section 4), next values from the values before the edge
    cc2_o = m_cc2;
    for (int x = 0; x < 4; x++) and_o[x] = m_and[x];
    if (!phy_core_rst) begin
      m_cc2 = m_cc1;
      m_cc1 = 1'b1;
    end
    if (cc2_o) begin
      for (int x = 0; x < N; x++) begin
        m_and[x]  = m_dls2[x] && m_cls2;
        m_dls2[x] = m_dls1[x];
        m_dls1[x] = dl_enable[x];
      end
      m_cls2 = m_cls1;
      m_cls1 = cl_enable;
    end
    for (int x = 0; x < N; x++)
      if (cc2_o && and_o[x]) begin
        m_lc2[x] = m_lc1[x];
        m_lc1[x] = 1'b1;
      end
    // asynchronous assertion of the lane clears right after the edge
    for (int x = 0; x < 4; x++)
      if (!(m_cc2 && m_and[x])) begin
        m_lc1[x] = 1'b0;
        m_lc2[x] = 1'b0;
      end
    for (int b = 0; b < 25; b++)
      if (!clr_n(b)) begin
        m_d1[b] = 1'b0;
        m_d2[b] = 1'b0;
        m_d3[b] = 1'b0;
      end
    st_cl_prev = cl_state;
    st_dl_prev = dl_state;
    // coverage of this edge
    if (phy_core_rst) cv_pcr_run++;
    else begin
      if (cv_pcr_run == 1) cov_hit[CB_PCR_1CYC] = 1'b1;
      cv_pcr_run = 0;
    end
    for (int x = 0; x < N; x++) if (!dl_enable[x] && m_cc2) cv_dl_low[x] = 1'b1;
  end

  // ------------------------------------------------------------------ cfg_* against the model
  always @(negedge clk) begin : p_cfg
    if (cfg_chk_on) begin
      expect_eq("cfg_hs_settle_cyc",     32'(cfg_hs_settle),  m_rw[0] & 32'hFF);
      expect_eq("cfg_clk_settle_cyc",    32'(cfg_clk_settle), m_rw[1] & 32'hFF);
      expect_eq("cfg_tinit_cyc",         32'(cfg_tinit),      m_rw[2] & 32'hFFFF);
      expect_eq("cfg_hs_rx_timeout_cyc", 32'(cfg_hs_to),      m_rw[3] & 32'hF_FFFF);
      expect_eq("cfg_esc_timeout_cyc",   32'(cfg_esc_to),     m_rw[4] & 32'hF_FFFF);
      expect_eq("cfg_eot_skip_bytes",    32'(cfg_eot),        m_rw[5] & 32'h3F);
      expect_eq("cfg_lane_map",          32'(cfg_lane_map),   32'(exp_lane_map(m_rw[6])));
      expect_eq("cfg_lane_pol",          32'(cfg_lane_pol),   32'(m_rw[6][8 +: N]));
    end
  end

  // ------------------------------------------------------------------ receiver core (toggles)
  function automatic int slot_now();   // the rising edge that samples a value driven now
    return cyc + 1;
  endfunction

  function automatic void set_tgl(input int b, input bit v);
    if (tgl[b] != v) begin
      if (b < 24) begin
        if (slot_now() - last_en_slot[b%4] <= 2) cov_hit[CB_EN_NEAR] = 1'b1;
        last_tgl_slot[b%4] = slot_now();
      end
      tgl[b]      = v;
      last_chg[b] = slot_now();
    end
  endfunction

  // A change of toggle b now is one the receiver core could make (§4.1, §4.10, Part 4 section 4).
  function automatic bit allowed(input int b);
    int x;
    x = b % 4;
    if (!ch_on(b) || !presetn || quiet_cnt > 0 || freeze > 0) return 1'b0;
    if (slot_now() - last_chg[b] < 3) return 1'b0;
    if (phy_core_rst || !m_cc2) return 1'b0;
    if (b < 12) return m_lc2[x] && m_and[x] && m_dls1[x] && m_dls2[x] && m_cls1 && m_cls2 &&
                       dl_enable[x] && cl_enable;
    return 1'b1;
  endfunction

  always @(negedge clk) begin : p_core
    // the three Block No. 4 toggles of a lane are cleared in the cycle where its lane clear starts
    for (int x = 0; x < N; x++)
      if (!m_and[x])
        for (int k = 0; k < 3; k++)
          if (tgl[4*k+x]) begin
            if (m_cc2) begin
              cov_hit[CB_DIS_B4] = 1'b1;
              if (!m_cls2) cov_hit[CB_CLEN_T1] = 1'b1;
            end
            set_tgl(4*k+x, 1'b0);
          end
    if (ev_permille > 0)
      for (int b = 0; b < 25; b++)
        if (allowed(b) && $urandom_range(999, 0) < ev_permille) set_tgl(b, !tgl[b]);
  end

  // Waits for the falling edge that drives slot s (s later than the current slot).
  task automatic wait_slot(input int s);
    do @(negedge clk); while (slot_now() < s);
    if (slot_now() != s) sb_error($sformatf("bench: slot %0d missed (now %0d)", s, slot_now()));
  endtask

  // Waits until toggle b may change, then changes it (at a falling edge).
  task automatic flip(input int b);
    int n;
    n = 0;
    do begin
      @(negedge clk);
      n++;
    end while (!allowed(b) && n < 400);
    if (!allowed(b)) sb_error($sformatf("bench: toggle %0d never allowed to change", b));
    else set_tgl(b, !tgl[b]);
  endtask

  // A random time between two edges, never on one: 0.2 to 2.3 ns or 2.7 to 4.7 ns after now.
  function automatic real rand_off();
    int ps;
    ps = $urandom_range(4300, 200);
    if (ps >= 2300) ps += 400;
    return ps / 1000.0;
  endfunction

  function automatic void set_en(input bit cl, input bit [N-1:0] dl);
    for (int x = 0; x < N; x++)
      if (cl != cl_enable || dl[x] != dl_enable[x]) begin
        if (slot_now() - last_tgl_slot[x] <= 2) cov_hit[CB_EN_NEAR] = 1'b1;
        last_en_slot[x] = slot_now();
        if (!(cl && dl[x]))
          for (int r = 0; r < 7; r++)
            if ((m_rw[r] & rmask(r)) != (RST_VAL[r] & rmask(r))) cov_hit[CB_DIS_CFG] = 1'b1;
      end
    cl_enable = cl;
    dl_enable = dl;
  endfunction

  // phy_core_rst pulse of ncyc rising edges: the toggles are first kept still for three cycles,
  // then phy_core_rst rises between two edges and the receiver core clears every toggle at once.
  task automatic core_rst(input int ncyc);
    while (!presetn || quiet_cnt > 0) @(negedge clk);
    freeze++;
    repeat (3) @(negedge clk);
    #($urandom_range(2200, 200) / 1000.0);
    for (int b = 0; b < 25; b++) begin
      if (ch_on(b) && tgl[b]) cov_hit[CB_PCR_T1] = 1'b1;
      if (ch_on(b) && m_flag[b]) cov_hit[CB_PCR_FLAGS] = 1'b1;
    end
    phy_core_rst = 1'b1;
    for (int b = 0; b < 25; b++) set_tgl(b, 1'b0);
    mdl_core_assert();
    repeat (ncyc) @(posedge clk);
    #(rand_off());
    phy_core_rst = 1'b0;
    freeze--;
  endtask

  // presetn pulse: asserted between two edges, held ncyc rising edges, released at a falling edge
  // (synchronized to pclk by the integration, Table 5-3); the manager leaves the bus at once.
  task automatic presetn_pulse(input int ncyc);
    bit all_moved;
    @(posedge clk);
    #(rand_off());
    if (psel) cov_hit[CB_PRST_ACC] = 1'b1;
    all_moved = 1'b1;
    for (int r = 0; r < 7; r++)
      if ((m_rw[r] & rmask(r)) == (RST_VAL[r] & rmask(r))) all_moved = 1'b0;
    if (all_moved) cov_hit[CB_RST_RW] = 1'b1;
    presetn   = 1'b0;
    psel      = 1'b0;
    penable   = 1'b0;
    apb_abort = 1'b1;
    mdl_presetn_assert();
    repeat (ncyc) @(posedge clk);
    @(negedge clk);
    if (phy_core_rst) cov_hit[CB_PRST_PCR] = 1'b1;
    else
      for (int b = 0; b < 25; b++) if (ch_on(b) && tgl[b]) cov_hit[CB_PRST_T1] = 1'b1;
    presetn   = 1'b1;
    quiet_cnt = QUIET;
  endtask

  // Waits for the end of the quiet window after a release of presetn.
  task automatic wait_quiet();
    while (!presetn || quiet_cnt > 0) @(negedge clk);
  endtask

  // ------------------------------------------------------------------ APB manager (§5.3)
  int a_s;   // setup edge of the current access

  // One access: setup cycle in slot s (or at the next falling edge), penable in the next, then
  // waits for pready (at most 8 access cycles). A read is compared with the model.
  task automatic apb(input bit wr, input bit [6:0] addr, input bit [31:0] wdata,
                     output bit [31:0] rdata, input int slot = 0);
    int n;
    rdata = '0;
    if (slot > 0) wait_slot(slot);
    else @(negedge clk);
    while (!presetn || quiet_cnt > 0) @(negedge clk);
    apb_abort = 1'b0;
    a_s       = slot_now();
    if (a_s == apb_last_end + 1) cov_hit[CB_B2B] = 1'b1;
    cv_lsb[addr[1:0]] = 1'b1;
    psel    = 1'b1;
    penable = 1'b0;
    paddr   = addr;
    pwrite  = wr;
    pwdata  = wr ? wdata : $urandom;   // a read carries random write data, to be ignored
    @(negedge clk);
    if (apb_abort) return;
    penable  = 1'b1;
    a1_valid = 1'b1;
    a1_wr    = wr;
    a1_w     = addr[6:2];
    a1_wdata = wdata;
    n = 0;
    do begin
      @(posedge clk);
      n++;
    end while (!apb_abort && pready !== 1'b1 && n < 8);
    rdata = prdata;
    if (apb_abort) return;
    psel    <= 1'b0;
    penable <= 1'b0;
    pwrite  <= 1'($urandom);
    paddr   <= 7'($urandom);
    pwdata  <= $urandom;
    apb_last_end = a_s + n;
    if (n != 2)
      sb_error($sformatf("APB %s 0x%h: %0d access cycles to pready High, 2 expected (§5.3)",
                         wr ? "write" : "read", addr, n));
    if (!wr) check_read(addr, rdata);
  endtask

  task automatic check_read(input bit [6:0] addr, input bit [31:0] d);
    int  w;
    bit  ok;
    w = addr[6:2];
    n_reads++;
    if (m_rd_cyc != a_s + 1) begin
      sb_error($sformatf("bench: read of 0x%h not captured at its first access cycle", addr));
      return;
    end
    if (w == 7) begin   // STS_STATE: old or new state in each field (§4.10)
      ok = ((d & ~STATE_RD) == 0) && (d[3:0] == m_rd_cl[0] || d[3:0] == m_rd_cl[1]);
      for (int x = 0; x < N; x++)
        ok &= (d[5*x+8 +: 5] == m_rd_dl[0][5*x +: 5]) || (d[5*x+8 +: 5] == m_rd_dl[1][5*x +: 5]);
      if (!ok || $isunknown(d))
        sb_error($sformatf("read STS_STATE %h: inputs cl %h then %h, dl %h then %h", d,
                           m_rd_cl[0], m_rd_cl[1], m_rd_dl[0], m_rd_dl[1]));
      else begin
        cv_cl_code[d[3:0]] = 1'b1;
        for (int x = 0; x < N; x++) cv_dl_code[x][d[5*x+8 +: 5]] = 1'b1;
      end
    end else if (d !== m_rd)
      sb_error($sformatf("read 0x%h: %h, model %h", addr, d, m_rd));
  endtask

  task automatic rd(input bit [6:0] a, output bit [31:0] d, input int slot = 0);
    apb(1'b0, a, 32'h0, d, slot);
  endtask

  task automatic wr(input bit [6:0] a, input bit [31:0] v, input int slot = 0);
    bit [31:0] t;
    apb(1'b1, a, v, t, slot);
  endtask

  // STS_STICKY then the seven counter registers: s[0] flags, s[1 + kind] counters
  task automatic rd_status(output bit [31:0] s [8]);
    for (int i = 0; i < 8; i++) rd(7'(A_STICKY + 4 * i), s[i]);
  endtask

  function automatic int cnt_of(input bit [31:0] s [8], input int b);
    return (b == 24) ? int'(s[7][7:0]) : int'(s[1 + b / 4][8 * (b % 4) +: 8]);
  endfunction

  // Explicit cfg_* of register r holding the written value v (Table 5-4, Part 4 section 2).
  function automatic void expect_cfg(input int r, input bit [31:0] v);
    case (r)
      0: expect_eq("cfg_hs_settle_cyc", 32'(cfg_hs_settle), v & 32'hFF);
      1: expect_eq("cfg_clk_settle_cyc", 32'(cfg_clk_settle), v & 32'hFF);
      2: expect_eq("cfg_tinit_cyc", 32'(cfg_tinit), v & 32'hFFFF);
      3: expect_eq("cfg_hs_rx_timeout_cyc", 32'(cfg_hs_to), v & 32'hF_FFFF);
      4: expect_eq("cfg_esc_timeout_cyc", 32'(cfg_esc_to), v & 32'hF_FFFF);
      5: expect_eq("cfg_eot_skip_bytes", 32'(cfg_eot), v & 32'h3F);
      default: begin
        bit [7:0] lm;
        lm = '0;
        if (N == 4) lm = v[7:0];
        if (N == 2) lm = {6'd0, v[2], v[0]};
        expect_eq("cfg_lane_map", 32'(cfg_lane_map), 32'(lm));
        expect_eq("cfg_lane_pol", 32'(cfg_lane_pol), 32'(v[8 +: N]));
      end
    endcase
  endfunction

  // Background random processes of the receiver core, used by TC-011 to TC-013
  bit rnd_on;
  task automatic rnd_states();   // state inputs: codes of Table 6-3 mostly, any value sometimes
    while (rnd_on) begin
      @(negedge clk);
      if ($urandom_range(99, 0) < 6) begin
        cl_state = ($urandom_range(9, 0) < 7) ? 4'($urandom_range(10, 0)) : 4'($urandom);
        for (int x = 0; x < N; x++)
          dl_state[5*x +: 5] = ($urandom_range(9, 0) < 7) ? 5'($urandom_range(16, 0)) :
                                                            5'($urandom);
      end
    end
  endtask

  task automatic rnd_enables(input int permille);   // enable changes at random times
    bit [N-1:0] dl;
    while (rnd_on) begin
      @(posedge clk);
      #(rand_off());
      if (presetn && quiet_cnt == 0 && $urandom_range(999, 0) < permille) begin
        dl = dl_enable;
        if ($urandom_range(3, 0) == 0) set_en(!cl_enable, dl);
        else begin
          dl[$urandom_range(N - 1, 0)] ^= 1'b1;
          set_en(cl_enable, dl);
        end
      end
    end
  endtask

  // ------------------------------------------------------------------ tests
`include "tests/tc_001.svh"
`include "tests/tc_002.svh"
`include "tests/tc_003.svh"
`include "tests/tc_004.svh"
`include "tests/tc_005.svh"
`include "tests/tc_006.svh"
`include "tests/tc_007.svh"
`include "tests/tc_008.svh"
`include "tests/tc_009.svh"
`include "tests/tc_010.svh"
`include "tests/tc_011.svh"
`include "tests/tc_012.svh"
`include "tests/tc_013.svh"

  initial begin : p_main
    if (!$value$plusargs("TC=%s", tc_name)) tc_name = "tc_001";
    $display("tb_cfg_status: %s, PARA_NUM_LANES %0d PARA_CNT_WIDTH %0d PARA_LANE_SEL_W %0d",
             tc_name, N, W, SW);
    // Power-up: presetn and phy_core_rst asserted, presetn released while phy_core_rst is High,
    // phy_core_rst released 44 cycles after its assertion (at least 40, Table 4-3), then the lane
    // clears are released (7 edges, Part 4 section 4).
    #1;
    presetn      = 1'b0;
    phy_core_rst = 1'b1;
    mdl_presetn_assert();
    mdl_core_assert();
    cfg_chk_on = 1'b1;
    repeat (4) @(posedge clk);
    @(negedge clk);
    cov_hit[CB_PRST_PCR] = 1'b1;
    presetn   = 1'b1;
    quiet_cnt = QUIET;
    repeat (40) @(posedge clk);
    #(rand_off());
    phy_core_rst = 1'b0;
    repeat (10) @(posedge clk);
    case (tc_name)
      "tc_001": tc_001();
      "tc_002": tc_002();
      "tc_003": tc_003();
      "tc_004": tc_004();
      "tc_005": tc_005();
      "tc_006": tc_006();
      "tc_007": tc_007();
      "tc_008": tc_008();
      "tc_009": tc_009();
      "tc_010": tc_010();
      "tc_011": tc_011();
      "tc_012": tc_012();
      "tc_013": tc_013();
      default: begin
        $display("RESULT: FAIL (unknown test %s)", tc_name);
        $fflush();
        exit(1);
      end
    endcase
    ev_permille = 0;
    rnd_on      = 1'b0;
    repeat (8) @(posedge clk);
    u_sva.report();
    cov_final();
    for (int i = 0; i < NB; i++)
      if (cov_hit[i]) $display("COVBIN %s", cov_name[i]);
    $display("COVCFG PARA_NUM_LANES %0d PARA_CNT_WIDTH %0d PARA_LANE_SEL_W %0d", N, W, SW);
    $display("reads compared with the model: %0d, last edge %0d", n_reads, cyc);
    if (errors == 0 && u_sva.fail_total() == 0 && u_sva.env_fail_total() == 0) begin
      $display("RESULT: ALL PASS (%s)", tc_name);
      $finish;
    end
    $display({"RESULT: FAIL (%s: %0d scoreboard errors, %0d assertion failures,",
              " %0d environment faults)"}, tc_name, errors, u_sva.fail_total(),
             u_sva.env_fail_total());
    $fflush();
    exit(1);
  end

  initial begin : p_watchdog
    #30ms;
    $display("RESULT: FAIL (%s: watchdog)", tc_name);
    $fflush();
    exit(1);
  end
endmodule
