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
# Description     : Write the block diagrams of the HAS of ftel_dphy_rx_top (the D-PHY receiver macro).
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-11-26   0.1        Ho Khanh Linh Initial creation: Figure 2-1, top level of the macro.
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
"""Write the block diagrams of the HAS of ftel_dphy_rx_top.

Figure 2-1 (ftel_dphy_rx_top_top.drawio): the six blocks of Table 2-1, the high-speed pads of the
macro on the left, the pins towards the GPIO pads of MIPI-TOP on the right, clock and reset at the
bottom.

  python3 gen_figures.py
  python3 render_drawio.py ftel_dphy_rx_top_top.drawio
  python3 check_figures.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drawio_fig import (Fig, CONT, BLUE, ORANGE, GREY, WHITE, E_DATA, E_CTRL, E_BIDIR, E_CLK,  # noqa: E402
                        E_CFG, WIRE)

FRAME_REP = CONT.format(align="left") + "dashed=1;dashPattern=8 4;"
RIGHT = 1530   # x of the free ends of the pins on the right (over 1500 px: landscape page, rule B17)


def pads(f, cid, box_y, label):
    """Two pad glyphs (P and N) left of an AFE pair box at box_y, wired to it, named outside."""
    for k, dy in enumerate((22, 72)):
        f.pad(f"{cid}_pad{k}", 150, box_y + dy)
        f.line(f"{cid}_w{k}", WIRE, 178, box_y + dy + 14, 220, box_y + dy + 14)
    f.text(f"{cid}_t", label, 0, box_y + 10, 140, 110, align="right")


def fig_top():
    f = Fig("ftel_dphy_rx_top_top", "dphy-rx-top-top", out_dir=HERE)
    f.cont("bnd", "<b>ftel_dphy_rx_top</b>: m_ftel_dphy_rx_top_wrap, the D-PHY receiver macro",
           140, 40, 1090, 730, align="left")

    # No.1 AFE pairs with their pads
    f.box("afe_cl", "<b>No.1 AFE Pair</b><br>clock lane", 220, 100, 220, 120, GREY)
    pads(f, "cl", 100, "pad_p,<br>pad_n<br>(clock lane)")
    f.vertex("rep", "<b>x 4</b>: data lanes 0 to 3", FRAME_REP, 200, 250, 250, 200)
    f.box("afe_dl", "<b>No.1 AFE Pair</b><br>data lane x", 220, 300, 220, 120, GREY)
    pads(f, "dl", 300, "pad_p,<br>pad_n<br>(lane x)")
    f.text("t_hs", "HS path stays in the macro;<br>samplers placed by hand next<br>to the AFE pairs (section 4.3)",
           200, 460, 330, 90)

    # No.2 receiver core
    f.box("core", "<b>No.2 Receiver Core</b><br>ftel_dphy_rx<br>m_ftel_dphy_rx_wrap<br>(unchanged)",
          540, 100, 220, 380, WHITE)
    f.edge("e_afe_cl", "AFE<br>signals", E_BIDIR, "afe_cl", (440, 160), "core", (540, 160), off=(0, -30))
    f.edge("e_afe_dl", "AFE<br>signals", E_BIDIR, "afe_dl", (440, 360), "core", (540, 360), off=(0, -30))

    # No.6 GPIO output and its pins
    f.box("gpio", "<b>No.6 GPIO Output</b><br>code, data multiplexer,<br>Stop, output registers",
          960, 100, 220, 200, ORANGE)
    f.edge("e_ppi", "HS outputs,<br>LP flags,<br>stopstate_x", E_DATA, "core", (760, 200), "gpio", (960, 200),
           off=(0, -46))
    f.edge("e_bclk", "rxbyteclkhs", E_CLK, "core", (760, 270), "gpio", (960, 270))
    f.wire("w_data", "lane_data (4 x 8)", E_DATA, (1180, 130), (RIGHT, 130), pos=0.3)
    f.wire("w_code", "lane_code (4 x 3)", E_CTRL, (1180, 185), (RIGHT, 185), pos=0.3)
    f.wire("w_stop", "lane_stop (4)", E_CTRL, (1180, 235), (RIGHT, 235), pos=0.3)
    f.wire("w_fclk", "rxbyteclkhs", E_CLK, (1180, 285), (RIGHT, 285), pos=0.3)

    # No.5 top registers
    f.box("regs", "<b>No.5 Top Registers</b><br>PPI_CTRL, PHY_RST,<br>GPIO_CTRL, PPI status",
          960, 380, 220, 150, BLUE)
    f.edge("e_en", "cl_enable,<br>dl_enable_x,<br>forcerxmode_x,<br>phy_core_rst_n", E_CTRL, "regs", (960, 420),
           "core", (760, 420), off=(0, -56))
    f.edge("e_sts", "PPI status", E_CTRL, "core", (760, 470), "regs", (960, 470))
    f.edge("e_gen", "gpio_out_en", E_CTRL, "regs", (1070, 380), "gpio", (1070, 300), off=(60, 0))

    # No.3 configuration and status
    f.box("cfg", "<b>No.3 Configuration<br>& Status</b><br>m_ftel_dphy_rx_cfg_status", 520, 570, 260, 130, BLUE)
    f.edge("e_cfg", "cfg_*", E_CFG, "cfg", (600, 570), "core", (600, 480), off=(-36, 0))
    f.edge("e_stsc", "sts_*", E_CTRL, "core", (700, 480), "cfg", (700, 570), off=(36, 0))
    f.edge("e_tclr", "enables, phy_core_rst", E_CTRL, "regs", (960, 515), "cfg", (760, 570),
           points=[(760, 515)], pos=-0.25, off=(0, 18))

    # No.4 SPI subordinate and its pins
    f.box("spi", "<b>No.4 SPI Subordinate</b><br>APB manager", 960, 590, 220, 120, BLUE)
    f.edge("e_apb_r", "APB", E_BIDIR, "spi", (1070, 590), "regs", (1070, 530), off=(36, 0))
    f.edge("e_apb_c", "APB", E_BIDIR, "spi", (960, 650), "cfg", (780, 650))
    f.wire("w_spi_i", "spi_sck, spi_cs_n,<br>spi_mosi", E_CTRL, (1070, 830), (1070, 710), pos=-0.55, off=(90, 0))
    f.wire("w_spi_o", "spi_miso, spi_miso_oe", E_CTRL, (1180, 670), (RIGHT, 670), pos=0.3)

    # reset synchronizers, clock and reset pins
    f.box("rsync", "clock divider,<br>reset<br>synchronizers", 220, 590, 220, 100, BLUE)
    f.edge("e_rst", "resets", E_CLK, "rsync", (440, 640), "cfg", (520, 640), off=(0, -30))
    f.wire("w_rst", "rst_n", E_CLK, (280, 830), (280, 690), pos=-0.55, off=(30, 0))
    f.wire("w_clk", "pll_clk (400 MHz) / 2 = core_clk", E_CLK, (380, 830), (380, 690), pos=-0.55, off=(120, 0))
    f.text("t_clk", "core_clk (clock divider) and the resets reach every block", 520, 720, 420, 40)

    f.legend(140, 870, [(BLUE, "core_clk domain"), (ORANGE, "rxbyteclkhs domain"), (GREY, "analog (AFE pair)"),
                        (WHITE, "several clock domains")],
             [(E_DATA, "data"), (E_CTRL, "control and status"), (E_CLK, "clock and reset"),
              (E_CFG, "configuration")], col_w=340, frame_w=1390)
    print(f.write())


if __name__ == "__main__":
    fig_top()
