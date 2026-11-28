// Bench of the toy unit (verification/flow/selftest/toy_e2e.py). A reference model of the counter in this file,
// cycle by cycle, the reset included; the scoreboard compares count and wrap with it at every falling edge of
// the clock. The checker toy_sva runs beside it.
// Ends with "RESULT: ALL PASS" and exit status 0, or "RESULT: FAIL" and exit status 1: VCS ends with status 0
// even after $fatal, so a failed run calls exit() of the C library after its log is flushed (VER-08).
// Run: simv +TC=tc_001 (seed: +ntb_random_seed=<n>)
`timescale 1ns/1ps
module tb_toy;
  import "DPI-C" function void exit(input int status);

  logic       clk   = 1'b0;
  logic       rst_n = 1'b0;
  logic       en    = 1'b0;
  logic       clr   = 1'b0;
  logic [7:0] count;
  logic       wrap;
  always #5 clk = ~clk;

  toy_dut u_dut (.i_clk(clk), .i_rst_n(rst_n), .i_en(en), .i_clr(clr), .o_count(count), .o_wrap(wrap));
  toy_sva u_sva (.i_clk(clk), .i_rst_n(rst_n), .i_en(en), .i_clr(clr), .o_count(count), .o_wrap(wrap));

  // ---------------------------------------------------------------- reference model (Table A-1 of the HAS)
  logic [1:0] m_sync;
  logic [7:0] m_count;
  logic       m_wrap;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      m_sync  <= '0;
      m_count <= '0;
      m_wrap  <= 1'b0;
    end else begin
      m_sync  <= {m_sync[0], en};
      m_count <= clr ? 8'd0 : (m_sync[1] ? m_count + 8'd1 : m_count);
      m_wrap  <= !clr && m_sync[1] && (m_count == 8'hFF);
    end
  end

  int errors = 0;
  always @(negedge clk) begin
    if (count !== m_count || wrap !== m_wrap) begin
      errors++;
      if (errors <= 10) $display("ERROR at %0t: count %0d wrap %0d, model %0d %0d", $time, count, wrap, m_count, m_wrap);
    end
  end

  // ---------------------------------------------------------------- coverage of the stimulus (COVBIN lines)
  bit cov_wrap, cov_clr_en, cov_clr_255, cov_rst_count;
  always @(posedge clk) begin
    if (rst_n && wrap) cov_wrap = 1;
    if (rst_n && clr && m_sync[1]) cov_clr_en = 1;
    if (rst_n && clr && count == 8'hFF) cov_clr_255 = 1;
  end
  always @(negedge rst_n) if (count != 8'd0) cov_rst_count = 1;

  // ---------------------------------------------------------------- tests
  string tc_name;
  task automatic cycles(input int n);
    repeat (n) @(posedge clk);
  endtask
  task automatic reset_pulse(input int n);    // asynchronous assertion at a falling edge, n cycles long
    @(negedge clk);
    rst_n = 1'b0;
    repeat (n) @(negedge clk);
    rst_n = 1'b1;
  endtask
`include "tests/tc_001.svh"
`include "tests/tc_002.svh"
`include "tests/tc_003.svh"

  initial begin : p_main
    if (!$value$plusargs("TC=%s", tc_name)) tc_name = "tc_001";
    cycles(3);
    rst_n <= 1'b1;
    cycles(2);
    case (tc_name)
      "tc_001": tc_001();
      "tc_002": tc_002();
      "tc_003": tc_003();
      default: begin
        $display("RESULT: FAIL (unknown test %s)", tc_name);
        $fflush();
        exit(1);
      end
    endcase
    cycles(4);
    u_sva.report();
    if (cov_wrap) $display("COVBIN wrap after 255");
    if (cov_clr_en) $display("COVBIN clear with the enable High");
    if (cov_clr_255) $display("COVBIN clear at 255");
    if (cov_rst_count) $display("COVBIN reset while the count is not 0");
    if (errors == 0 && u_sva.fail_total() == 0) begin
      $display("RESULT: ALL PASS (%s)", tc_name);
      $finish;
    end
    $display("RESULT: FAIL (%s: %0d scoreboard errors, %0d assertion failures)", tc_name, errors, u_sva.fail_total());
    $fflush();
    exit(1);
  end

  initial begin : p_watchdog
    #2ms;
    $display("RESULT: FAIL (%s: watchdog)", tc_name);
    $fflush();
    exit(1);
  end
endmodule
