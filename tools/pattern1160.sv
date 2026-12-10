// The PPU and checkpoint walker access the low 256 KiB. Tile requests
// address the high half only. Mark 64-byte blocks dirty, never discard
// writes because a finite history buffer filled while a frame was held.
module nes_pattern256(
 input wire clk,reset,clear_mem,input wire [19:0] boot,
 input wire live,rd,wr,slot,input wire [17:0] addr,input wire [7:0] value,
 input wire service,restore,input wire [17:0] offset,input wire [7:0] payload,
 output reg [7:0] q,output reg [18:0] ram_addr,output wire oe_n,we_n,drive_data,
 input wire [7:0] ram_q,output reg [7:0] write_data,
 input wire held,output wire stable,invalid,input wire [17:0] read_addr,
 input wire request,output wire grant,output wire [7:0] data);
 reg [1:0] phase;
 reg previous,valid,copying,marked,dirty_q,scan,primed;
 reg [17:0] cursor;
 wire active=live && rd;
 wire changed=service ? restore : live && wr && !previous;
 wire new_write=clear_mem ? boot[1:0]==0 : changed;
 wire [17:0] target=clear_mem ? boot[19:2] : service ? offset : addr;
 wire free_bus=!clear_mem && !service && !active && !new_write && phase==0;
 assign grant=held && free_bus;
 assign invalid=changed;
 assign stable=valid && !changed && phase==0;
 assign drive_data=!reset && phase!=0;
 assign we_n=reset || phase!=2;
 assign oe_n=reset || phase!=0;
 assign data=ram_q;
 (* ramstyle="M9K" *) reg dirty[0:4095];
 wire search=!clear_mem && !held && !valid && !copying && !changed;
 wire clear_flag=search && scan && dirty_q;
 // Remove the mark before copying. Any later write marks the block
 // again, even if it refers to a byte already copied in this pass.
 always @(posedge clk)begin
   if(clear_mem || changed || clear_flag)
     dirty[clear_mem || changed ? target[17:6]:cursor[17:6]]<=!clear_flag;
   dirty_q<=dirty[cursor[17:6]];
   q<=ram_q;
 end
 wire commit=free_bus && copying && primed && slot && !held;
 always @(posedge clk)begin
   if(reset)begin
     ram_addr<=0;phase<=0;previous<=0;valid<=0;cursor<=0;scan<=0;
     write_data<=0;copying<=0;marked<=0;primed<=0;
   end else begin
     previous<=live && wr;
     if(phase!=0)phase<=phase+1'b1;
     else if(new_write)begin
       ram_addr<={1'b0,target};write_data<=clear_mem?8'd0:service?payload:value;phase<=1;
     end else if(active || service)ram_addr<={1'b0,target};
     else if(held && request)ram_addr<={1'b1,read_addr};
     else if(commit)begin
       ram_addr<={1'b1,cursor};write_data<=ram_q;phase<=1;
     end else ram_addr<={1'b0,cursor};
     primed<=free_bus && copying && !commit && !held;
     scan<=search && !scan;
     if(clear_mem)begin valid<=0;cursor<=0;marked<=0;copying<=0;end
     else if(changed)begin valid<=0;marked<=1;end
     else if(search && scan)begin
       if(dirty_q)copying<=1;
       else begin
         cursor[17:6]<=cursor[17:6]+1'b1;
         if(&cursor[17:6])begin valid<=!marked;marked<=0;end
       end
     end else if(commit)begin
       cursor<=cursor+1'b1;
       if(&cursor[5:0])copying<=0;
       if(&cursor)begin valid<=!marked;marked<=0;end
     end
   end
 end
endmodule
