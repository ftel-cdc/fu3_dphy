// TC-003 Clear first: count to 255, then the clear and the enable together, so no wrap; the clear held with
// the enable High for 20 cycles, then released (REQ-003, REQ-004).
task automatic tc_003();
  en <= 1'b1;
  wait (count == 8'hFE);
  @(posedge clk);
  clr <= 1'b1;
  cycles(20);
  clr <= 1'b0;
  cycles(10);
  en <= 1'b0;
  cycles(6);
endtask
