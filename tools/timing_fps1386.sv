// SPDX-License-Identifier: MIT
module timing1386;
 bit [1:0] drop1386;
 bit commit,clk,reset,phase,source_release,source_start,first_offer,first_read,pop,pop_first;
 wire [6:0] stamp;
 nes_input_times1035 dut(.*);
 always #1 clk=!clk;
 task automatic tick; @(negedge clk);endtask
 task automatic event_edge(input bit s,input bit r);
    source_start=s;source_release=r;tick();source_start=0;source_release=0;repeat(3)tick();
 endtask
 task automatic delay_n(input int n);
    repeat(n)begin phase=1;tick();phase=0;tick();end
 endtask
 task automatic check(input int expect_end,input int expect_offer);
    first_offer=1;tick();delay_n(3);first_read=1;tick();first_read=0;first_offer=0;
    pop=1;pop_first=1;#0;if(stamp!=={drop1386,5'd3})$fatal(1,"D2 read");
    tick();pop_first=0;#0;if(stamp!==expect_end)$fatal(1,"END code %0d",stamp);
    tick();if(stamp!==expect_offer)$fatal(1,"offer");
    tick();pop=0;commit=1;tick();commit=0;tick();
 endtask
 initial begin
    reset=1;repeat(5)tick();reset=0;
    event_edge(1,0);delay_n(40);check(127,40);
    event_edge(0,1);delay_n(24);event_edge(1,0);delay_n(7);drop1386=1;event_edge(1,0);delay_n(39);check(24,39);
    drop1386=2;event_edge(1,1);delay_n(37);check(0,37);
    drop1386=3;event_edge(0,1);delay_n(80);event_edge(1,0);delay_n(45);check(80,45);
    event_edge(0,1);delay_n(160);event_edge(1,0);delay_n(45);check(127,45);
    $display("PASS timing1386 restart, missing, saturation, D2 order");$finish;
 end
endmodule
