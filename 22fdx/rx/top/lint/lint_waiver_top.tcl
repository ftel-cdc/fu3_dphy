# Scratch SpyGlass waivers of the macro top, each with its reason.
# Macro RTL (this work):
waive -du "m_ftel_dphy_rx_top_afe_core" -rule "W240" -comment "HAS of the macro 4.3: the AFE placeholder has no logic (black box of the PD flow, behavioural model in simulation)"
waive -du "m_ftel_dphy_rx_top_afe_core" -rule "WarnAnalyzeBBox" -comment "HAS of the macro 4.3: the AFE placeholder is empty on purpose"
waive -du "m_ftel_dphy_rx_top_wrap" -rule "W287b" -comment "HAS of the macro 4.4: LPDT outputs and rxclkesc_x of the core stay unconnected; 4.5: pslverr of Block No. 3 is always 0 and unused"
# Block No. 3, reused unchanged from the receiver core (imported register file of the in-house flow), not linted by the core flow:
waive -du "m_ftel_dphy_rx_csr" -rule "W415a" -comment "Block No. 3 reused unchanged (generated register file, one clock: i_clk_reg unused, slverr disabled); owner: receiver core"
waive -du "m_ftel_dphy_rx_csr" -rule "W528" -comment "Block No. 3 reused unchanged (generated register file, one clock: i_clk_reg unused, slverr disabled); owner: receiver core"
waive -du "m_ftel_dphy_rx_csr" -rule "FlopEConst" -comment "Block No. 3 reused unchanged (generated register file, one clock: i_clk_reg unused, slverr disabled); owner: receiver core"
waive -du "m_ftel_dphy_rx_csr" -rule "W240" -comment "Block No. 3 reused unchanged (generated register file, one clock: i_clk_reg unused, slverr disabled); owner: receiver core"
waive -du "m_ftel_dphy_rx_cfg_status" -rule "W287b" -comment "Block No. 3 reused unchanged: unused outputs of its register file left open by design"
