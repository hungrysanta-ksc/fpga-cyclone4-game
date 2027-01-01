# SPDX-License-Identifier: MIT
from arm_fps1478 import OUT
from loader_cart1102 import run

tb='''module capture;
reg clk=0,reset=1,rd=1,wr=1,pawr=1,ss=1,sck=0,mosi=0,head=0,ret=0;
reg [23:0] addr=0;
reg [7:0] pa=0;
wire miso;
always #5 clk=!clk;
nes_screen_status151 dut(.clk(clk),.reset(reset),.active(1'b1),.trace_cancel(1'b0),
 .pawr_n(pawr),.port_id(pa),.tr_head(head),.tr_retired(ret),.tr_data(8'd3),.tr_op(8'd3),
 .address(addr),.read_n(rd),.write_n(wr),.romsel_n(1'b1),.data_in(8'd0),.bus_drive(1'b0),
 .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.miso(miso));
task automatic tick(input integer n);repeat(n)@(negedge clk);endtask
task automatic read_byte(input [7:0] send,expected);
 reg [7:0] rx;
 for(integer i=7;i>=0;i--)begin
   mosi=send[i];tick(8);sck=1;rx[i]=miso;tick(8);sck=0;
 end
 if(!send && rx!==expected)$fatal(1,"unexpected SPI %h expected %h",rx,expected);
endtask
task automatic sample(input [13:0] bytes,input [11:0] checks);
 ss=0;tick(6);read_byte('h78,0);
 read_byte(0,bytes[7:0]);read_byte(0,{2'b10,bytes[13:8]});
 read_byte(0,checks[7:0]);read_byte(0,{4'hd,checks[11:8]});
 tick(6);ss=1;tick(12);
endtask
task automatic packet(input integer n,input integer p);
 head=1;tick(1);head=0;tick(4);
 addr='h6001;repeat(p)begin rd=0;tick(8);rd=1;tick(8);end
 addr='h402400;pa='h0d;tick(5);
 rd=0;pawr=0;tick(8);rd=1;pawr=1;tick(8);
 pa='h18;tick(5);
 repeat(n)begin rd=0;pawr=0;tick(8);pawr=1;rd=1;tick(8);end
 ret=1;tick(1);ret=0;tick(10);
 addr='h6001;rd=0;tick(8);rd=1;tick(8);
endtask
initial begin
 tick(5);reset=0;tick(20);sample(0,0);
 packet(3328,1727);sample(3328,1727);sample(3328,1727);
 packet(0,3);sample(0,3);
 packet(16385,4097);sample(16383,4095);
 reset=1;tick(10);reset=0;tick(24);sample(0,0);
 $display("PASS SPI78 counters, stable on retire, restart, saturation, reset");$finish;
end
endmodule
'''
if __name__=='__main__':
    for mode in ('trace','observer'):
        body=tb if mode=='observer' else tb.replace("addr='h402400;pa='h0d;", "addr='h7f2400;pa='h0d;")
        log=run(mode,(OUT/mode/'v47').resolve(),'capture',body,
            'nes_display1010 nes_screen_status151 nes_menu_reply',OUT=OUT)
        print(mode,next(x for x in log.splitlines() if '# PASS ' in x))
