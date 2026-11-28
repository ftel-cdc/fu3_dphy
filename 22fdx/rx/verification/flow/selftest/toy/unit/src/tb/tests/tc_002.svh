// TC-002 Random: the enable High three cycles in four and a clear one cycle in thirty-two, random, for 4000
// cycles, with one reset while counting (REQ-001 to REQ-004).
task automatic tc_002();
  for (int i = 0; i < 4000; i++) begin
    en  <= ($urandom % 4) != 0;
    clr <= ($urandom % 32) == 0;
    @(posedge clk);
    if (i == 1500) begin
      clr <= 1'b0;
      reset_pulse(3);
    end
  end
  en  <= 1'b0;
  clr <= 1'b0;
  cycles(6);
endtask
