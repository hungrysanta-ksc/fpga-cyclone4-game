// SPDX-License-Identifier: MIT
module cart_wait1094_tb;
 bit clk,reset=1,eligible,rv,core,req,stop,reply;
 bit [21:0] address;
 wire hold,ready,issued,idle,response,fault;
 wire [21:0] physical,returned;
 wire [15:0] generation;
 always #5 clk=!clk;
 nes_sprite_wait1069 w(clk,reset,eligible,rv,hold);
 nes_native_arbiter165 arb(.clk,.reset,.slot(1'b1),.core_safe(1'b1),
   .core_request(core),.core_address(22'h07fe69),.fill_request(req),.fill_abort(stop),
   .fill_address(22'h2fffff),.fill_generation(16'hfffe),.fill_ready(ready),.fill_idle(idle),
   .fill_response(response),.fill_response_address(returned),.fill_response_generation(generation),
   .mem_ready(1'b1),.mem_response(reply),.mem_error(1'b0),.mem_response_address(address),.mem_data(8'h5a),
   .mem_request(issued),.mem_address(physical),.fault);
 task tick; @(negedge clk);endtask
 task launch;
   req=1;core=1;#1;if(ready||physical!='h07fe69||!issued)$fatal;
   tick();core=0;#1;if(!ready||!issued||physical!='h2fffff)$fatal;
   tick();req=0;#1;if(idle||ready)$fatal;
 endtask
 initial begin
   tick();reset=0;eligible=1;
   repeat(15)begin #1;if(!hold)$fatal;tick();end
   if(hold)$fatal;
   rv=1;tick();rv=0;#1;if(!hold)$fatal;
   eligible=0;#1;if(hold)$fatal;
   for(int d=0;d<7;d++)for(int a=0;a<=d+1;a++)begin
     launch();
     for(int j=0;j<=d;j++)begin
       stop=j==a;reply=j==d;address='h2fffff;#1;
       if(response!==(j==d&&a>d))$fatal;
       if(response&&(returned!=address||generation!='hfffe))$fatal;
       tick();
     end
     stop=0;reply=0;#1;if(!idle||fault)$fatal;
   end
   launch();address='h2bffff;reply=1;tick();reply=0;if(!fault||ready)$fatal;
   reset=1;tick();reset=0;launch();repeat(7)tick();if(!fault||idle)$fatal;
   reset=1;tick();reset=0;#1;if(fault||!idle)$fatal;
   $display("PASS common wait, priority, 35 delay/STOP cases, wrong bank and timeout");$finish;
 end
 initial begin #30000;$fatal;end
endmodule
