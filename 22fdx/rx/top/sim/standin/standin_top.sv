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
// Description     : Bench of the DPHY-RX macro: STAND-IN of m_ftel_dphy_rx_top_wrap written from
//                   HAS top v0.5 only, to check the bench before the RTL exists. Not design RTL.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//------------------------------------------------------------------------------
// Stand-in of the macro, written by the bench author from HAS top v0.5 (no design RTL read). Only the
// receiver core m_ftel_dphy_rx_wrap is the real one (compiled from digital/logical/filelist_rtl.f); the
// blocks around it are behavioural readings of the spec:
// - sb_clk_div: core_clk = pll_clk / 2 (section 4.1), reset synchronizer on pll_clk;
// - reset synchronizers (section 4.2), phy_core_rst_n = rst_n AND NOT phy_rst_pulse;
// - sb_afe_pair x5 (instances u_afe_pair_cl, u_afe_pair_d0..d3), simulation view: pad -> analog net ->
//   m_ftel_dphy_rx_top_afe_core u_dont_touch_afe_core (the bench model);
// - sb_spi: SPI subordinate sampled by core_clk, APB manager (sections 4.6, 5.4);
// - sb_top_regs (Table 6-2), sb_cfg_status (Tables 6-3, 6-4, section 4.5), APB decoder (section 4.6);
// - sb_gpio_out (section 4.7, Tables 4-3, 4-4).
// Compiled only in the bench mode "standin" (run.sh); the mode "rtl" compiles the design file list instead.
`timescale 1ns/1ps
module sb_clk_div (
  input  logic i_pll_clk,
  input  logic i_rst_n,
  output logic o_core_clk
);
  logic [1:0] rs;
  always_ff @(posedge i_pll_clk or negedge i_rst_n)
    if (!i_rst_n) rs <= 2'b00;
    else          rs <= {rs[0], 1'b1};
  always_ff @(posedge i_pll_clk or negedge rs[1])
    if (!rs[1]) o_core_clk <= 1'b0;
    else        o_core_clk <= ~o_core_clk;
endmodule

module sb_rst_sync (
  input  logic i_clk,
  input  logic i_rst_n,
  output logic o_rst_n
);
  logic [1:0] r;
  always_ff @(posedge i_clk or negedge i_rst_n)
    if (!i_rst_n) r <= 2'b00;
    else          r <= {r[0], 1'b1};
  assign o_rst_n = r[1];
endmodule

module sb_afe_pair #(
  parameter int PARA_CLOCK_LANE = 0
) (
  inout  wire  pad_p,
  inout  wire  pad_n,
  input  logic i_hs_en,
  input  logic i_term_en,
  input  logic i_dly_tap,
  output logic o_lp_dp,
  output logic o_lp_dn,
  output logic o_hs
);
  m_ftel_dphy_rx_top_afe_core #(.PARA_CLOCK_LANE(PARA_CLOCK_LANE)) u_dont_touch_afe_core (
    .i_ana_p (pad_p), .i_ana_n (pad_n), .i_hs_en (i_hs_en), .i_term_en (i_term_en), .i_dly_tap (i_dly_tap),
    .o_lp_dp (o_lp_dp), .o_lp_dn (o_lp_dn), .o_hs (o_hs)
  );
endmodule

// SPI subordinate and APB manager (section 4.6)
module sb_spi (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        sck,
  input  logic        cs_n,
  input  logic        mosi,
  output logic        miso,
  output logic        miso_oe,
  output logic        psel,
  output logic        penable,
  output logic        pwrite,
  output logic [8:0]  paddr,
  output logic [31:0] pwdata,
  input  logic [31:0] prdata,
  input  logic        pready
);
  logic [1:0]  s_sck, s_cs, s_mo;
  logic        sck_d;
  logic [5:0]  cnt;
  logic [38:0] sh;
  logic        rd;
  logic [31:0] rdat;
  logic        busy;
  wire         sck_s = s_sck[1], cs_s = s_cs[1], mo_s = s_mo[1];

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      s_sck <= 2'b00; s_cs <= 2'b11; s_mo <= 2'b00;
    end else begin
      s_sck <= {s_sck[0], sck}; s_cs <= {s_cs[0], cs_n}; s_mo <= {s_mo[0], mosi};
    end

`ifdef SB_MUT_OE
  logic [3:0] oe_dly;
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) oe_dly <= '0; else oe_dly <= {oe_dly[2:0], ~cs_s};
  assign miso_oe = oe_dly[3];
`else
  assign miso_oe = ~cs_s;
`endif

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      sck_d <= 1'b0; cnt <= '0; sh <= '0; rd <= 1'b0; rdat <= '0; miso <= 1'b0;
      psel <= 1'b0; penable <= 1'b0; pwrite <= 1'b0; paddr <= '0; pwdata <= '0; busy <= 1'b0;
    end else begin
      sck_d <= sck_s;
      if (busy) begin
        if (!penable) penable <= 1'b1;
        else if (pready) begin
          psel <= 1'b0; penable <= 1'b0; busy <= 1'b0;
          if (!pwrite) rdat <= prdata;
        end
      end
      if (cs_s) begin
        cnt  <= '0;
        miso <= 1'b0;
      end else if (sck_s && !sck_d) begin
        sh <= {sh[37:0], mo_s};
        if (cnt != 6'd63) cnt <= cnt + 6'd1;
        if (cnt == 6'd7) begin
          rd <= sh[6];
          if (sh[6]) begin
            psel <= 1'b1; penable <= 1'b0; pwrite <= 1'b0; paddr <= {sh[5:0], mo_s, 2'b00}; busy <= 1'b1;
          end
        end
`ifdef SB_MUT_CUT
        if (cnt == 6'd38 && !rd) begin
`else
        if (cnt == 6'd39 && !rd) begin
`endif
          psel <= 1'b1; penable <= 1'b0; pwrite <= 1'b1; paddr <= {sh[37:31], 2'b00};
          pwdata <= {sh[30:0], mo_s}; busy <= 1'b1;
        end
`ifdef SB_MUT_MISO
        miso <= (rd && cnt >= 6'd16 && cnt <= 6'd47) ? rdat[6'd47 - cnt] : 1'b0;
`else
        miso <= (rd && cnt >= 6'd15 && cnt <= 6'd46) ? rdat[6'd46 - cnt] : 1'b0;
`endif
      end
    end
endmodule

// Top registers, Block No. 5 (Table 6-2)
module sb_top_regs #(
  parameter int PARA_PHY_RST_CYCLES = 64
) (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        psel,
  input  logic        penable,
  input  logic        pwrite,
  input  logic [6:0]  paddr,
  input  logic [31:0] pwdata,
  output logic [31:0] prdata,
  output logic        pready,
  output logic        cl_enable,
  output logic [3:0]  dl_enable,
  output logic [3:0]  forcerxmode,
  output logic        phy_rst_pulse,
  output logic        gpio_out_en,
  input  logic [31:0] ppi_status_a,
  input  logic [31:0] ppi_esc_status_a
);
  logic [31:0] st1, st2, es1, es2;
  logic [7:0]  rcnt;
  logic        acc1;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      cl_enable <= 1'b0; dl_enable <= '0; forcerxmode <= '0; gpio_out_en <= 1'b1; rcnt <= '0;
      st1 <= '0; st2 <= '0; es1 <= '0; es2 <= '0; acc1 <= 1'b0; prdata <= '0;
    end else begin
      st1 <= ppi_status_a; st2 <= st1; es1 <= ppi_esc_status_a; es2 <= es1;
      if (rcnt != 0) rcnt <= rcnt - 8'd1;
      acc1 <= psel && penable && !acc1;
      if (psel && penable && !acc1) begin
        if (pwrite)
          case (paddr[6:2])
            5'd1: begin cl_enable <= pwdata[0]; dl_enable <= pwdata[7:4]; forcerxmode <= pwdata[11:8]; end
            5'd2: if (pwdata[0]) rcnt <= 8'(PARA_PHY_RST_CYCLES);
            5'd3: gpio_out_en <= pwdata[0];
            default: ;
          endcase
        else
          case (paddr[6:2])
            5'd0: prdata <= 32'h4452_0001;
            5'd1: prdata <= {20'h0, forcerxmode, dl_enable, 3'b000, cl_enable};
            5'd2: prdata <= {31'h0, rcnt != 0};
            5'd3: prdata <= {31'h0, gpio_out_en};
            5'd4: prdata <= st2;
            5'd5: prdata <= es2;
            default: prdata <= '0;
          endcase
      end
    end
  assign pready        = acc1;
  assign phy_rst_pulse = (rcnt != 0);
endmodule

// Configuration & Status, Block No. 3 (Tables 6-3, 6-4, section 4.5)
module sb_cfg_status (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        psel,
  input  logic        penable,
  input  logic        pwrite,
  input  logic [6:0]  paddr,
  input  logic [31:0] pwdata,
  output logic [31:0] prdata,
  output logic        pready,
  output logic [7:0]  cfg_hs_settle,
  output logic [7:0]  cfg_clk_settle,
  output logic [15:0] cfg_tinit,
  output logic [19:0] cfg_hs_rx_timeout,
  output logic [19:0] cfg_esc_timeout,
  output logic [5:0]  cfg_eot_skip,
  output logic [7:0]  cfg_lane_map,
  output logic [3:0]  cfg_lane_pol,
  input  logic [3:0]  sts_cl_state,
  input  logic [19:0] sts_dl_state,
  input  logic [24:0] sts_tgl,       // event order of STS_STICKY bits 24:0
  input  logic        phy_core_rst,
  input  logic        cl_enable,
  input  logic [3:0]  dl_enable
);
  logic [24:0] t1, t2, t3, sticky, ev, clr;
  logic [7:0]  cnt [25];
  logic [1:0]  en1 [4];
  logic [3:0]  en_and;
  logic [24:0] tclr_n;
  logic        acc1;

  // clears of the destination halves: phy_core_rst for all, the disabled lane for the three Block No. 4 events
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      foreach (en1[x]) en1[x] <= '0;
      en_and <= '0;
    end else begin
      for (int x = 0; x < 4; x++) begin
        en1[x]    <= {en1[x][0], dl_enable[x] & cl_enable};
        en_and[x] <= en1[x][1];
      end
    end
  for (genvar b = 0; b < 25; b++) begin : g_tgl
    wire clr_a = phy_core_rst | ((b < 12) ? ~en_and[b % 4] : 1'b0) | ~rst_n;
    logic [1:0] rr;
    always_ff @(posedge clk or posedge clr_a)
      if (clr_a) rr <= 2'b00;
      else       rr <= {rr[0], 1'b1};
    always_ff @(posedge clk or negedge rr[1])
      if (!rr[1]) begin t1[b] <= 1'b0; t2[b] <= 1'b0; t3[b] <= 1'b0; end
      else begin t1[b] <= sts_tgl[b]; t2[b] <= t1[b]; t3[b] <= t2[b]; end
`ifdef SB_MUT_EVT
    assign ev[b] = (b == 5) ? 1'b0 : t2[b] ^ t3[b];
`else
    assign ev[b] = t2[b] ^ t3[b];
`endif
  end

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      cfg_hs_settle <= 8'd19; cfg_clk_settle <= 8'd33; cfg_tinit <= 16'd20000; cfg_hs_rx_timeout <= 20'h40000;
      cfg_esc_timeout <= 20'h40000; cfg_eot_skip <= 6'd14; cfg_lane_map <= 8'hE4; cfg_lane_pol <= '0;
      sticky <= '0; foreach (cnt[b]) cnt[b] <= '0; acc1 <= 1'b0; prdata <= '0;
    end else begin
      clr = '0;
      acc1 <= psel && penable && !acc1;
      if (psel && penable && !acc1) begin
        if (pwrite)
          case (paddr[6:2])
            5'd0: cfg_hs_settle     <= pwdata[7:0];
            5'd1: cfg_clk_settle    <= pwdata[7:0];
            5'd2: cfg_tinit         <= pwdata[15:0];
            5'd3: cfg_hs_rx_timeout <= pwdata[19:0];
            5'd4: cfg_esc_timeout   <= pwdata[19:0];
            5'd5: cfg_eot_skip      <= pwdata[5:0];
            5'd6: begin cfg_lane_map <= pwdata[7:0]; cfg_lane_pol <= pwdata[11:8]; end
`ifdef SB_MUT_W1C
            5'd8: clr = (pwdata[24:0] != 0) ? '1 : '0;
`else
            5'd8: clr = pwdata[24:0];
`endif
            default: ;
          endcase
        else
          case (paddr[6:2])
            5'd0: prdata <= {24'h0, cfg_hs_settle};
            5'd1: prdata <= {24'h0, cfg_clk_settle};
            5'd2: prdata <= {16'h0, cfg_tinit};
            5'd3: prdata <= {12'h0, cfg_hs_rx_timeout};
            5'd4: prdata <= {12'h0, cfg_esc_timeout};
            5'd5: prdata <= {26'h0, cfg_eot_skip};
            5'd6: prdata <= {20'h0, cfg_lane_pol, cfg_lane_map};
            5'd7: prdata <= {4'h0, sts_dl_state, 4'h0, sts_cl_state};
            5'd8: prdata <= {7'h0, sticky};
            5'd9, 5'd10, 5'd11, 5'd12, 5'd13, 5'd14:
                  prdata <= {cnt[4 * (paddr[6:2] - 9) + 3], cnt[4 * (paddr[6:2] - 9) + 2],
                             cnt[4 * (paddr[6:2] - 9) + 1], cnt[4 * (paddr[6:2] - 9)]};
            5'd15: prdata <= {24'h0, cnt[24]};
            default: prdata <= '0;
          endcase
      end
      for (int b = 0; b < 25; b++) begin
        if (ev[b]) begin
          sticky[b] <= 1'b1;
          cnt[b]    <= clr[b] ? 8'd1 : ((cnt[b] == 8'hFF) ? cnt[b] : cnt[b] + 8'd1);
        end else if (clr[b]) begin
          sticky[b] <= 1'b0;
          cnt[b]    <= '0;
        end
      end
    end
  assign pready = acc1;
endmodule

// GPIO output, Block No. 6 (section 4.7)
module sb_gpio_out (
  input  logic             bclk,
  input  logic             rst_n,         // pin rst_n (asynchronous)
  input  logic             gpio_out_en,   // core_clk level
  input  logic [3:0][7:0]  rxdatahs,
  input  logic [3:0]       rxvalidhs,
  input  logic [3:0]       rxactivehs,
  input  logic [3:0]       rxsynchs,
  input  logic [3:0]       errsoths,
  input  logic [3:0]       errsotsynchs,
  input  logic [3:0]       rxskewcalhs,
  input  logic [3:0][7:0]  lpw,           // LP flags in the order of Table 4-4
  input  logic [3:0]       stopstate,
  output logic             fwd_clk,
  output logic [31:0]      pin_data,
  output logic [11:0]      pin_code,
  output logic [3:0]       pin_stop
);
  logic             rst_b_n;
  logic [1:0]       rb, en_s;
  logic [3:0][2:0]  code_a;
  logic [3:0][7:0]  data_a, lp1, lp2, lp3;
  logic [3:0]       st1, st2, st3;
  logic             en_l;

  always_ff @(posedge bclk or negedge rst_n)
    if (!rst_n) rb <= 2'b00;
    else        rb <= {rb[0], 1'b1};
  assign rst_b_n = rb[1];

  function automatic logic [2:0] enc(input logic act, val, syn, esot, esync, skew);
    case ({act, val, syn, esot, esync, skew})
      6'b000000: return 3'b000;
      6'b100000: return 3'b001;
      6'b000001: return 3'b010;
      6'b100010: return 3'b011;
      6'b110000: return 3'b100;
`ifdef SB_MUT_CODE
      6'b111000: return 3'b100;
`else
      6'b111000: return 3'b101;
`endif
      6'b111100: return 3'b110;
      default:   return 3'b111;
    endcase
  endfunction

  always_ff @(posedge bclk or negedge rst_b_n)
    if (!rst_b_n) begin
      en_s <= '0; code_a <= '0; data_a <= '0; lp1 <= '0; lp2 <= '0; lp3 <= '0; st1 <= '0; st2 <= '0; st3 <= '0;
      pin_data <= '0; pin_code <= '0; pin_stop <= '0;
    end else begin
      en_s <= {en_s[0], gpio_out_en};
      lp1 <= lpw; lp2 <= lp1; lp3 <= lp2; st1 <= stopstate; st2 <= st1; st3 <= st2;
      for (int x = 0; x < 4; x++) begin
        code_a[x] <= enc(rxactivehs[x], rxvalidhs[x], rxsynchs[x], errsoths[x], errsotsynchs[x], rxskewcalhs[x]);
        data_a[x] <= rxdatahs[x];
      end
      for (int x = 0; x < 4; x++) begin
        pin_code[3 * x +: 3] <= en_s[1] ? code_a[x] : 3'b000;
        pin_data[8 * x +: 8] <= !en_s[1] ? 8'h00 :
                                ((code_a[x][2] && code_a[x] != 3'b111) ?
`ifdef SB_MUT_DATA
                                 ((x == 2) ? {<<{data_a[x]}} : data_a[x])
`else
                                 data_a[x]
`endif
                                 : lp3[x]);
`ifdef SB_MUT_STOP
        pin_stop[x]          <= en_s[1] ? ~st3[x] : 1'b0;
`else
        pin_stop[x]          <= en_s[1] ? st3[x] : 1'b0;
`endif
      end
    end

  // clock-gating cell: latch transparent while the clock is Low
  always @(bclk or en_s[1] or rst_b_n) if (!bclk) en_l = en_s[1] & rst_b_n;
`ifdef SB_MUT_GATE_EN
  assign fwd_clk = bclk;
`elsif SB_MUT_GATE_GLITCH
  assign fwd_clk = bclk & en_s[1];
`else
  assign fwd_clk = bclk & en_l;
`endif
endmodule

module m_ftel_dphy_rx_top_wrap (
  inout  wire         io_dphy_rx_top_pad_cl_p,
  inout  wire         io_dphy_rx_top_pad_cl_n,
  inout  wire  [3:0]  io_dphy_rx_top_pad_dp,
  inout  wire  [3:0]  io_dphy_rx_top_pad_dn,
  input  logic        i_dphy_rx_top_pll_clk,
  input  logic        i_dphy_rx_top_rst_n,
  output logic        o_dphy_rx_top_rxbyteclkhs,
  output logic [31:0] o_dphy_rx_top_lane_data,
  output logic [11:0] o_dphy_rx_top_lane_code,
  output logic [3:0]  o_dphy_rx_top_lane_stop,
  input  logic        i_dphy_rx_top_spi_sck,
  input  logic        i_dphy_rx_top_spi_cs_n,
  input  logic        i_dphy_rx_top_spi_mosi,
  output logic        o_dphy_rx_top_spi_miso,
  output logic        o_dphy_rx_top_spi_miso_oe
);
  localparam int NL = 4;
  logic core_clk, rst_core_n, phy_rst_pulse, phy_core_rst_n;
  logic psel, penable, pwrite, pready, psel5, psel3, pready5, pready3;
  logic [8:0]  paddr;
  logic [31:0] pwdata, prdata, prdata5, prdata3;
  logic        cl_enable, gpio_out_en;
  logic [3:0]  dl_enable, forcerxmode;
  // core signals
  logic [NL-1:0]      lp_dp, lp_dn, hs_bit, hs_en, term_en;
  logic               cl_lp_dp, cl_lp_dn, cl_hs_clk, cl_hs_en, cl_term_en;
  logic               init_done, cl_stop, cl_ulpsactivenot, bclk, cl_rxclkactivehs, cl_ulpsclknot;
  logic [NL-1:0]      stopstate, ulpsactivenot, rxvalidhs, rxactivehs, rxsynchs, rxskewcalhs, rxulpsesc;
  logic [NL-1:0]      errsoths, errsotsynchs, erresc, errsyncesc, errcontrol;
  logic [NL-1:0][7:0] rxdatahs, lpw;
  logic [NL-1:0][3:0] rxtriggeresc;
  logic [3:0]         sts_cl_state;
  logic [NL-1:0][4:0] sts_dl_state;
  logic               sts_cl_abort_tgl;
  logic [NL-1:0]      t_errsoths, t_errsotsynchs, t_erreotsync, t_hs_rx_timeout, t_erresc, t_esc_timeout;
  logic [7:0]         c_hs_settle, c_clk_settle, c_lane_map;
  logic [15:0]        c_tinit;
  logic [19:0]        c_hs_rx_timeout, c_esc_timeout;
  logic [5:0]         c_eot_skip;
  logic [3:0]         c_lane_pol;

  sb_clk_div  u_clk_div  (.i_pll_clk (i_dphy_rx_top_pll_clk), .i_rst_n (i_dphy_rx_top_rst_n), .o_core_clk (core_clk));
  sb_rst_sync u_rst_core (.i_clk (core_clk), .i_rst_n (i_dphy_rx_top_rst_n), .o_rst_n (rst_core_n));
  assign phy_core_rst_n = i_dphy_rx_top_rst_n & ~phy_rst_pulse;

  sb_afe_pair #(.PARA_CLOCK_LANE(1)) u_afe_pair_cl (
    .pad_p (io_dphy_rx_top_pad_cl_p), .pad_n (io_dphy_rx_top_pad_cl_n), .i_hs_en (cl_hs_en), .i_term_en (cl_term_en),
    .i_dly_tap (1'b0), .o_lp_dp (cl_lp_dp), .o_lp_dn (cl_lp_dn), .o_hs (cl_hs_clk));
  sb_afe_pair #(.PARA_CLOCK_LANE(0)) u_afe_pair_d0 (
    .pad_p (io_dphy_rx_top_pad_dp[0]), .pad_n (io_dphy_rx_top_pad_dn[0]), .i_hs_en (hs_en[0]), .i_term_en (term_en[0]),
    .i_dly_tap (1'b0), .o_lp_dp (lp_dp[0]), .o_lp_dn (lp_dn[0]), .o_hs (hs_bit[0]));
  sb_afe_pair #(.PARA_CLOCK_LANE(0)) u_afe_pair_d1 (
    .pad_p (io_dphy_rx_top_pad_dp[1]), .pad_n (io_dphy_rx_top_pad_dn[1]), .i_hs_en (hs_en[1]), .i_term_en (term_en[1]),
    .i_dly_tap (1'b0), .o_lp_dp (lp_dp[1]), .o_lp_dn (lp_dn[1]), .o_hs (hs_bit[1]));
  sb_afe_pair #(.PARA_CLOCK_LANE(0)) u_afe_pair_d2 (
    .pad_p (io_dphy_rx_top_pad_dp[2]), .pad_n (io_dphy_rx_top_pad_dn[2]), .i_hs_en (hs_en[2]), .i_term_en (term_en[2]),
    .i_dly_tap (1'b0), .o_lp_dp (lp_dp[2]), .o_lp_dn (lp_dn[2]), .o_hs (hs_bit[2]));
  sb_afe_pair #(.PARA_CLOCK_LANE(0)) u_afe_pair_d3 (
    .pad_p (io_dphy_rx_top_pad_dp[3]), .pad_n (io_dphy_rx_top_pad_dn[3]), .i_hs_en (hs_en[3]), .i_term_en (term_en[3]),
    .i_dly_tap (1'b0), .o_lp_dp (lp_dp[3]), .o_lp_dn (lp_dn[3]), .o_hs (hs_bit[3]));

  sb_spi u_spi (
    .clk (core_clk), .rst_n (rst_core_n), .sck (i_dphy_rx_top_spi_sck), .cs_n (i_dphy_rx_top_spi_cs_n),
    .mosi (i_dphy_rx_top_spi_mosi), .miso (o_dphy_rx_top_spi_miso), .miso_oe (o_dphy_rx_top_spi_miso_oe),
    .psel (psel), .penable (penable), .pwrite (pwrite), .paddr (paddr), .pwdata (pwdata), .prdata (prdata),
    .pready (pready));

  // APB decoder: 0x000-0x07C Block No. 5, 0x080-0x0FC Block No. 3, above: read 0, write ignored
  logic acc_none;
  always_ff @(posedge core_clk or negedge rst_core_n)
    if (!rst_core_n) acc_none <= 1'b0;
    else acc_none <= psel && penable && !acc_none && paddr[8];
  assign psel5  = psel && paddr[8:7] == 2'b00;
  assign psel3  = psel && paddr[8:7] == 2'b01;
  assign pready = psel5 ? pready5 : (psel3 ? pready3 : acc_none);
`ifdef SB_MUT_UNMAPPED
  assign prdata = psel5 ? prdata5 : (psel3 ? prdata3 : 32'hDEAD_0000);
`else
  assign prdata = psel5 ? prdata5 : (psel3 ? prdata3 : 32'h0);
`endif

  sb_top_regs u_top_regs (
    .clk (core_clk), .rst_n (rst_core_n), .psel (psel5), .penable (penable), .pwrite (pwrite), .paddr (paddr[6:0]),
    .pwdata (pwdata), .prdata (prdata5), .pready (pready5), .cl_enable (cl_enable), .dl_enable (dl_enable),
    .forcerxmode (forcerxmode), .phy_rst_pulse (phy_rst_pulse), .gpio_out_en (gpio_out_en),
    .ppi_status_a ({12'h0, rxulpsesc, ulpsactivenot, stopstate, 3'b000, cl_ulpsclknot, cl_rxclkactivehs,
                    cl_ulpsactivenot, cl_stop, init_done}),
    .ppi_esc_status_a ({4'h0, errsyncesc, errcontrol, erresc, rxtriggeresc}));

  sb_cfg_status u_cfg_status (
`ifdef SB_MUT_PHYRST_CFG
    .clk (core_clk), .rst_n (rst_core_n & phy_core_rst_n), .psel (psel3),
`else
    .clk (core_clk), .rst_n (rst_core_n), .psel (psel3),
`endif .penable (penable), .pwrite (pwrite), .paddr (paddr[6:0]),
    .pwdata (pwdata), .prdata (prdata3), .pready (pready3),
    .cfg_hs_settle (c_hs_settle), .cfg_clk_settle (c_clk_settle), .cfg_tinit (c_tinit),
    .cfg_hs_rx_timeout (c_hs_rx_timeout), .cfg_esc_timeout (c_esc_timeout), .cfg_eot_skip (c_eot_skip),
    .cfg_lane_map (c_lane_map), .cfg_lane_pol (c_lane_pol), .sts_cl_state (sts_cl_state), .sts_dl_state (sts_dl_state),
    .sts_tgl ({sts_cl_abort_tgl, t_esc_timeout, t_erresc, t_hs_rx_timeout, t_erreotsync, t_errsotsynchs, t_errsoths}),
    .phy_core_rst (~phy_core_rst_n), .cl_enable (cl_enable), .dl_enable (dl_enable));

  m_ftel_dphy_rx_wrap #(.PARA_NUM_LANES(NL)) u_core (
    .i_dphy_rx_core_clk              (core_clk),
    .i_dphy_rx_phy_core_rst_n        (phy_core_rst_n),
    .i_dphy_rx_cl_enable             (cl_enable),
    .i_dphy_rx_dl_enable             (dl_enable),
    .i_dphy_rx_forcerxmode           (forcerxmode),
    .o_dphy_rx_init_done             (init_done),
    .o_dphy_rx_cl_stopstate          (cl_stop),
    .o_dphy_rx_stopstate             (stopstate),
    .o_dphy_rx_cl_ulpsactivenot      (cl_ulpsactivenot),
    .o_dphy_rx_ulpsactivenot         (ulpsactivenot),
    .o_dphy_rx_rxbyteclkhs           (bclk),
    .o_dphy_rx_cl_rxclkactivehs      (cl_rxclkactivehs),
    .o_dphy_rx_cl_ulpsclknot         (cl_ulpsclknot),
    .o_dphy_rx_rxdatahs              (rxdatahs),
    .o_dphy_rx_rxvalidhs             (rxvalidhs),
    .o_dphy_rx_rxactivehs            (rxactivehs),
    .o_dphy_rx_rxsynchs              (rxsynchs),
    .o_dphy_rx_rxskewcalhs           (rxskewcalhs),
    .o_dphy_rx_rxclkesc              (),
    .o_dphy_rx_rxlpdtesc             (),
    .o_dphy_rx_rxulpsesc             (rxulpsesc),
    .o_dphy_rx_rxtriggeresc          (rxtriggeresc),
    .o_dphy_rx_rxdataesc             (),
    .o_dphy_rx_rxvalidesc            (),
    .o_dphy_rx_errsoths              (errsoths),
    .o_dphy_rx_errsotsynchs          (errsotsynchs),
    .o_dphy_rx_erresc                (erresc),
    .o_dphy_rx_errsyncesc            (errsyncesc),
    .o_dphy_rx_errcontrol            (errcontrol),
    .o_dphy_rx_sts_cl_state          (sts_cl_state),
    .o_dphy_rx_sts_dl_state          (sts_dl_state),
    .o_dphy_rx_sts_cl_abort_tgl      (sts_cl_abort_tgl),
    .o_dphy_rx_sts_errsoths_tgl      (t_errsoths),
    .o_dphy_rx_sts_errsotsynchs_tgl  (t_errsotsynchs),
    .o_dphy_rx_sts_erreotsync_tgl    (t_erreotsync),
    .o_dphy_rx_sts_hs_rx_timeout_tgl (t_hs_rx_timeout),
    .o_dphy_rx_sts_erresc_tgl        (t_erresc),
    .o_dphy_rx_sts_esc_timeout_tgl   (t_esc_timeout),
    .i_dphy_rx_afe_lp_dp             (lp_dp),
    .i_dphy_rx_afe_lp_dn             (lp_dn),
    .i_dphy_rx_afe_cl_lp_dp          (cl_lp_dp),
    .i_dphy_rx_afe_cl_lp_dn          (cl_lp_dn),
    .i_dphy_rx_afe_cl_hs_clk         (cl_hs_clk),
    .i_dphy_rx_afe_hs_bit            (hs_bit),
    .o_dphy_rx_afe_hs_en             (hs_en),
    .o_dphy_rx_afe_term_en           (term_en),
    .o_dphy_rx_afe_cl_hs_en          (cl_hs_en),
    .o_dphy_rx_afe_cl_term_en        (cl_term_en),
    .o_dphy_rx_afe_dly_tap           (),
    .i_dphy_rx_cfg_hs_settle_cyc     (c_hs_settle),
    .i_dphy_rx_cfg_clk_settle_cyc    (c_clk_settle),
    .i_dphy_rx_cfg_tinit_cyc         (c_tinit),
    .i_dphy_rx_cfg_hs_rx_timeout_cyc (c_hs_rx_timeout),
    .i_dphy_rx_cfg_esc_timeout_cyc   (c_esc_timeout),
    .i_dphy_rx_cfg_eot_skip_bytes    (c_eot_skip),
    .i_dphy_rx_cfg_lane_map          (c_lane_map),
    .i_dphy_rx_cfg_lane_pol          (c_lane_pol)
  );

  for (genvar x = 0; x < NL; x++) begin : g_lpw
`ifdef SB_MUT_LPBIT
    assign lpw[x] = {errcontrol[x], erresc[x], rxtriggeresc[x][3:2], rxtriggeresc[x][0], rxtriggeresc[x][1], rxulpsesc[x], ulpsactivenot[x]};
`else
    assign lpw[x] = {errcontrol[x], erresc[x], rxtriggeresc[x], rxulpsesc[x], ulpsactivenot[x]};
`endif
  end

  sb_gpio_out u_gpio_out (
    .bclk (bclk), .rst_n (i_dphy_rx_top_rst_n), .gpio_out_en (gpio_out_en), .rxdatahs (rxdatahs), .rxvalidhs (rxvalidhs),
    .rxactivehs (rxactivehs), .rxsynchs (rxsynchs), .errsoths (errsoths), .errsotsynchs (errsotsynchs),
    .rxskewcalhs (rxskewcalhs), .lpw (lpw), .stopstate (stopstate), .fwd_clk (o_dphy_rx_top_rxbyteclkhs),
    .pin_data (o_dphy_rx_top_lane_data), .pin_code (o_dphy_rx_top_lane_code), .pin_stop (o_dphy_rx_top_lane_stop));
endmodule
