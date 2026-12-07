
// Live CHR in the high 64 KiB of the dedicated SRAM. Two free cycles
// copy one byte into the immutable display view. PPU access always wins.
module nes_pattern64(
 input wire clk,reset,clear_mem,input wire [17:0] boot,
 input wire live,rd,wr,render,input wire [15:0] addr,input wire [7:0] value,
 input wire service,restore,input wire [15:0] offset,input wire [7:0] payload,
 output reg [7:0] q,output wire [18:0] ram_addr,output wire oe_n,we_n,drive_data,
 input wire [7:0] ram_q,output reg [7:0] write_data,
 input wire held,output wire stable,invalid,input wire [12:0] read_addr,output reg [7:0] data);
 reg [15:0] bus;
 reg [1:0] phase;
 reg [2:0] bank;
 reg [12:0] cursor;
 reg valid,scan,previous;
 wire new_write=clear_mem ? boot[1:0]==0 : service ? restore : live && wr && !previous;
 wire active=live && rd;
 wire [15:0] target=clear_mem ? boot[17:2] : service ? offset : addr;
 wire switch_bank=active && render && addr[15:13]!=bank;
 wire update=new_write && target[15:13]==bank;
 assign invalid=update || switch_bank;
 assign stable=valid && !invalid;
 assign ram_addr={3'b111,bus};
 assign drive_data=!reset && phase!=0;
 assign we_n=reset || phase!=2;
 assign oe_n=reset || phase!=0;
 wire fill=!clear_mem && !held && !valid && phase==0 && !service && !active && !new_write;
 (* ramstyle="M9K" *) reg [7:0] image[0:8191];
 always @(posedge clk)begin
   data<=image[read_addr];
   q<=ram_q;
   if(fill && scan)image[cursor]<=ram_q;
 end
 always @(posedge clk)begin
   if(reset)begin
     bus<=0;phase<=0;previous<=0;valid<=0;bank<=0;cursor<=0;scan<=0;write_data<=0;
   end else begin
     previous<=live && wr;
     if(phase!=0)phase<=phase+1'b1;
     else if(new_write)begin
       bus<=target;write_data<=clear_mem?8'd0:service?payload:value;phase<=1;
     end else if(active || service)bus<=target;
     else bus<={bank,cursor};
     scan<=fill && !scan;
     if(clear_mem || invalid)begin
       valid<=0;cursor<=0;scan<=0;
       if(switch_bank)bank<=addr[15:13];
     end else if(fill && scan)begin
       cursor<=cursor+1'b1;
       if(&cursor)valid<=1;
     end
   end
 end
endmodule
