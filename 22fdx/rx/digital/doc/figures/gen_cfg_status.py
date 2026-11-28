#!/usr/bin/env python3
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Author          : Ho Khanh Linh
# Email           : linhhk26@fpt.com
# Created Date    : 2026-11-26
# Description     : Write ftel_dphy_rx_cfg_status.drawio, Figure 4-13 of the HAS: Block No. 8,
#                   Configuration & Status, an APB subordinate on core_clk (ADR-005).
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-11-26   0.1        Ho Khanh Linh Initial creation; replaces the hand-drawn figure of v0.6.
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
"""Write Figure 4-13 of the HAS (section 4.10): Block No. 8, Configuration & Status.

APB requests and the status inputs enter on the left, the configuration fields and the read data leave
on the right. The status part repeats for each of the seven events (dashed frame).

  python3 gen_cfg_status.py
  python3 render_drawio.py ftel_dphy_rx_cfg_status.drawio
  python3 check_figures.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drawio_fig import Fig, BOX, CONT, BLUE, WHITE, E_DATA, E_CTRL, E_CLK, E_CFG  # noqa: E402

FRAME_REP = CONT.format(align="left") + "dashed=1;dashPattern=8 4;"


def main():
    f = Fig("ftel_dphy_rx_cfg_status", "dphy-rx-cfg-status", out_dir=HERE)
    # boundary of the block; port names stay outside it (B2)
    f.cont("bnd", "<b>No.8 Configuration & Status</b>: m_ftel_dphy_rx_cfg_status, detail of Figure 2-4",
           240, 40, 1050, 880, align="left")

    # configuration path
    f.box("apb", "<b>APB subordinate</b><br>address decode,<br>write strobes", 290, 110, 220, 140, BLUE)
    f.wire("w_apb", "psel, penable, pwrite,<br>paddr[6:0], pwdata[31:0]", E_DATA, (10, 180), (290, 180),
           off=(0, -34), pos=-0.35)
    f.box("cfg", "<b>configuration registers</b><br>hs_settle_cyc, clk_settle_cyc, tinit_cyc,<br>"
          "hs_rx_timeout_cyc, esc_timeout_cyc,<br>eot_skip_bytes, lane_map, lane_pol,<br>deskew_bypass (R2)",
          600, 90, 400, 180, BLUE)
    f.edge("e_wr", "write", E_CTRL, "apb", (510, 150), "cfg", (600, 150))
    f.wire("w_cfg", "cfg_* to No.1, No.4,<br>No.5, No.6", E_CFG, (1000, 150), (1500, 150),
           off=(0, -34), pos=0.62)

    # status path, repeated for each event
    f.vertex("rep", "<b>per event, x 7</b>", FRAME_REP, 280, 320, 560, 300)
    f.box("tsync", "toggle sync<br>(Figure 4-1)", 310, 400, 180, 120, BLUE)
    f.wire("w_evt", "event toggles<br>(No.2, No.3, No.4, No.6)", E_CTRL, (10, 440), (310, 440),
           off=(0, -34), pos=-0.4)
    f.wire("w_tclr", "clear: phy_core_rst,<br>cl_enable, dl_enable_x", E_CTRL, (10, 500), (310, 500),
           off=(0, 34), pos=-0.4)
    f.box("stk", "sticky flag", 620, 360, 180, 70, BLUE)
    f.box("cnt", "counter<br>(PARA_CNT_WIDTH,<br>saturating)", 620, 480, 180, 100, BLUE)
    f.edge("e_set", "set", E_CTRL, "tsync", (490, 430), "stk", (620, 395), points=[(555, 430), (555, 395)],
           pos=0.6, off=(0, -16))
    f.edge("e_inc", "+1", E_CTRL, "tsync", (490, 490), "cnt", (620, 530), points=[(555, 490), (555, 530)],
           pos=0.6, off=(0, -16))
    f.edge("e_clr", "clear (write 1)", E_CTRL, "apb", (400, 250), "stk", (710, 360),
           points=[(400, 290), (710, 290)], pos=-0.2)
    f.edge("e_clr2", "clear", E_CTRL, "stk", (710, 430), "cnt", (710, 480), off=(30, 0))

    # read path
    f.box("rmux", "<b>read<br>mux</b>", 1110, 300, 120, 420, BLUE)
    f.edge("e_sel", "paddr", E_CTRL, "apb", (360, 110), "rmux", (1170, 300),
           points=[(360, 78), (1170, 78)], pos=0.6)
    f.edge("e_rcfg", "fields", E_CTRL, "cfg", (980, 270), "rmux", (1110, 340), points=[(980, 340)], pos=0.3)
    f.edge("e_rstk", "flags", E_CTRL, "stk", (800, 395), "rmux", (1110, 395), pos=0.3)
    f.edge("e_rcnt", "counts", E_CTRL, "cnt", (800, 530), "rmux", (1110, 530), pos=0.3)
    f.wire("w_state", "lane FSM states<br>(No.2, No.3)", E_CTRL, (10, 680), (1110, 680), off=(0, -34), pos=-0.82)
    f.wire("w_rd", "prdata[31:0]", E_DATA, (1230, 510), (1500, 510), pos=0.45)
    f.box("tie", "tie-offs", 1110, 780, 120, 60, WHITE)
    f.wire("w_tie", "pready = 1,<br>pslverr = 0", E_CTRL, (1230, 810), (1500, 810), off=(0, -34), pos=0.45)

    # clock and reset of every register
    f.text("t_clk", "to every register of this block", 300, 860, 420, 40)
    f.wire("w_clk", "pclk (core_clk), presetn", E_CLK, (10, 880), (300, 880), pos=-0.3)

    f.legend(240, 950, [(BLUE, "core_clk domain"), (WHITE, "no register")],
             [(E_DATA, "data"), (E_CTRL, "control and status"), (E_CLK, "clock and reset"),
              (E_CFG, "configuration")], col_w=312, frame_w=1260)
    print(f.write())


if __name__ == "__main__":
    main()
