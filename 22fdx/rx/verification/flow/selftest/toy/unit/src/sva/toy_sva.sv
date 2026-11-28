// Checker of the toy unit (verification/flow/selftest/toy_e2e.py): five properties on the ports of toy_dut,
// sampled at every rising edge of i_clk against the samples of the three edges before. Each property counts
// its triggers (hits) and its failures; report() prints one line per property in the form that
// verification/flow/build_report.py reads: "SVA  <id> <text> <requirements> hits <n> fails <n>".
`timescale 1ns/1ps
module toy_sva (
  input logic       i_clk,
  input logic       i_rst_n,
  input logic       i_en,
  input logic       i_clr,
  input logic [7:0] o_count,
  input logic       o_wrap
);
  localparam int LP_N = 5;
  string       id   [LP_N] = '{"SVA-001", "SVA-002", "SVA-003", "SVA-004", "SVA-005"};
  string       req  [LP_N] = '{"REQ-001", "REQ-002", "REQ-003", "REQ-004", "REQ-004"};
  string       text [LP_N] = '{"count 0 and wrap Low in reset", "count plus the enable of three edges before",
                               "count 0 and wrap Low after a clear", "wrap only after a count from 255",
                               "a count from 255 gives wrap"};
  int unsigned hits [LP_N];
  int unsigned fails[LP_N];
  // Samples of the edges before: index 0 is the edge just before
  logic [2:0] h_rst = '0;
  logic [2:0] h_en  = '0;
  logic       h_clr = 1'b0;
  logic [7:0] h_cnt = '0;

  task automatic check(input int k, input logic trig, input logic ok);
    if (trig === 1'b1) begin
      hits[k]++;
      if (ok !== 1'b1) begin
        fails[k]++;
        if (fails[k] <= 10) $error("SVA %s (%s) failed: count %0d wrap %0d", id[k], req[k], o_count, o_wrap);
      end
    end
  endtask

  always @(posedge i_clk) begin
    check(0, !i_rst_n, o_count == 8'd0 && !o_wrap);
    check(1, i_rst_n && (&h_rst) && !h_clr, o_count == 8'(h_cnt + h_en[2]));
    check(2, i_rst_n && h_rst[0] && h_clr, o_count == 8'd0 && !o_wrap);
    check(3, i_rst_n && h_rst[0] && o_wrap, o_count == 8'd0 && h_cnt == 8'hFF && !h_clr);
    check(4, i_rst_n && (&h_rst) && !h_clr && h_cnt == 8'hFF && h_en[2], o_wrap);
    h_rst <= {h_rst[1:0], i_rst_n};
    h_en  <= {h_en[1:0], i_en};
    h_clr <= i_clr;
    h_cnt <= o_count;
  end

  function automatic int unsigned fail_total();
    fail_total = 0;
    for (int k = 0; k < LP_N; k++) fail_total += fails[k];
  endfunction

  task automatic report();
    for (int k = 0; k < LP_N; k++)
      $display("SVA  %-8s %-46s %-8s hits %0d fails %0d%s", id[k], text[k], req[k], hits[k], fails[k],
               (hits[k] == 0) ? "  (not exercised in this test)" : "");
  endtask
endmodule
