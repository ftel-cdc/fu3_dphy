//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-04
// Module          : ftel_dphy_rx_pkg
// Description     : Package of the toy unit verified in place
//                   (verification/flow/selftest/toy_e2e.py, RULE_DELTA RD-20): the name of the
//                   package of the IP, the constants of the toy only.
// Clock domains   : none
//------------------------------------------------------------------------------
`timescale 1ns/1ps
package ftel_dphy_rx_pkg;

  import ftel_dphy_rx_config_pkg::*;

  // Levels of the synchronizer on the enable (REQ-002)
  localparam int C_SYNC_LEVELS = 2;

endpackage
