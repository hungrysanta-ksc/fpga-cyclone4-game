// SPDX-License-Identifier: MIT
// Same raw clock for the collector and cartridge window. Keep display
// ownership separate from the input buffer. Old transport still owns release.
module nes_port1207 #(parameter bit SHARED_OBJ=0)(
 input wire clk,reset,stop,start,seal,valid_geometry,
 input wire [15:0] generation,input wire [5:0] groups,
 input wire line,patched,changed,input wire [7:0] y,input wire [5:0] col,
 input wire copying,input wire [5:0] x,input wire [14:0] cell_in,
 input wire sprite,input wire [6:0] spr_index,input wire [48:0] spr_data,
 input wire [48:0] shared_data,input wire shared_grant,
 output wire shared_req,output wire [6:0] shared_index,
 input wire [7:0] count,input wire unsupported,
 input wire [23:0] address,input wire read_n,write_n,input wire [7:0] din,
 output wire [7:0] dout,output wire selected,source_free,fault,retired);
 wire map_put,obj_put,issue,finished,failed,busy,cold,active,writing,drained,primary;
 wire [7:0] slot,mask,data;
 wire [12:0] tag;
 wire [10:0] word_at;
 wire [15:0] value;
 wire [31:0] oam;
 wire [6:0] oam_index;
 wire staged_source,sampled;
 reg [5:0] frozen;
 reg reject;
 reg [7:0] plans;
 wire take=start&&!busy&&!fault;
 always @(posedge clk)begin
   if(reset||stop||take)begin reject<=0;plans<=0;end
   else if(unsupported || (issue && plans==128))reject<=1;
   else if(issue)plans<=plans+1'b1;
   if(seal && !staged_source)frozen<=groups;
 end
 assign source_free=staged_source && sampled;
 nes_stream1206 #(.SHARED_OBJ(SHARED_OBJ)) slots(.start(take),.group_no(groups),.done(finished),.fault(failed),.*);
 nes_window1207 journal(.source_free(staged_source),.groups(staged_source?frozen:groups),.failed(failed||reject),
    .dout(data),.selected(primary),.*);
 // Independent staging for issued slot identities and OAM. A consumer
 // may read these after completion and before the final display receipt.
 (* ramstyle="M9K" *) reg [31:0] descriptors[0:127],objects[0:127];
 reg [31:0] descriptor_q,object_q;
 wire [31:0] aux=address[9]?object_q:descriptor_q;
 wire side_select=address[23:10]==14'h1042;
 wire health=address==24'h41040c;
 always @(posedge clk)begin
   if(issue && plans<128)descriptors[plans[6:0]]<={2'b00,obj_put,slot,tag,mask};
   if(obj_put)objects[oam_index]<=oam;
   descriptor_q<=descriptors[address[8:2]];
   object_q<=objects[address[8:2]];
 end
 assign selected=primary||side_select;
 assign dout=health?{fault,busy,source_free,finished,cold,active,drained,writing}:
    side_select?aux[address[1:0]*8+:8]:data;
endmodule
