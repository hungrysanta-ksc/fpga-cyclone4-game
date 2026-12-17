// SPDX-License-Identifier: MIT
// $42:8000 and $42:8080. The plan excludes the unconditional zero tile.
// The DMA receiver reads full little-endian keys after $606e.
wire list_hit=address[23:8]==16'h4280;
wire [5:0] list_word=address[6:1];
wire [4:0] list_index=list_word[4:0]-5'd6;
wire mirror=address[7];
reg [8:0] scroll_a,scroll_b;
reg [7:0] now_objects,old_objects;
reg [7:0] issued_objects;
reg [8:0] check_q;
(* ramstyle="M9K" *) reg [8:0] checks[0:31];
// Save the emitted map/OAM destination separately from the descriptor.
// Never derive this copy from a read of the potentially damaged plan.
always @(posedge clk)begin
  if(!reset && !stop && !take && !fault && needed && plans<31)
    checks[plans[4:0]]<=map_put ? {1'b0,value[7:0]} : {1'b1,oam[23:16]};
  check_q<=checks[list_index];
  if(line && y==0)scroll_a<={col,line_fine};
  if(line && y==1)scroll_b<={col,line_fine};
  if(seal && !staged_source)now_objects<=count;
  if(reset || stop || take)issued_objects<=0;
  else if(obj_put)issued_objects<={1'b0,oam_index}+8'd1;
  if(reset || stop)old_objects<=0;
  else if(retired)old_objects<=now_objects;
end
wire [8:0] key_slot=mirror ? check_q : aux[29:21];
wire [15:0] key_value=key_slot[8] ?
   {4'h9,key_slot[6:0],5'd1} : {4'h0,key_slot[7:0],4'h0};
reg [15:0] list_value;
always @*begin
  case(list_word)
    0:list_value=ref_gen;
    1:list_value={8'd0,plans}+16'd1;
    2:list_value={7'd0,mirror ? scroll_b : scroll_a};
    3:list_value={8'd0,mirror ? issued_objects : now_objects};
    4:list_value={8'd0,old_objects};
    5:list_value=0;
    default:list_value=key_value;
  endcase
end
wire valid_list=ref_live && finished && !cold && staged_source &&
                plans<32 && (list_word<6 || list_word-6'd6<plans);
wire [7:0] list_byte=!valid_list ? 8'hff :
                     address[0] ? list_value[15:8] : list_value[7:0];
