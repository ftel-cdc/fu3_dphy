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
// Description     : RTL of the receiver macro for simulation, without the AFE placeholder: the
//                   bench supplies its behavioural model of m_ftel_dphy_rx_top_afe_core.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
// Simulation view (no FTEL_SIGNOFF): the pads connect straight to the analog nets and the bench adds
// its model of m_ftel_dphy_rx_top_afe_core (HAS of the macro §4.3) and its own files.
-f $DPHY_RX_TOP_PATH/logical/filelist_rtl.f
