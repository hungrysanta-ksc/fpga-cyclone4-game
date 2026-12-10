 // One literal run covers all 1..84 map cells. The host's existing geometry
 // decoder verifies the restored bytes and their CRC before admitting the block.
 localparam IDLE=0, HEADER=1, COMMAND=2, READ_CELL=3, COPY_CELL=4,
            READ_PACKET=5, CRC_PACKET=6, FINISHED=7;
 reg [2:0] state;
 reg [7:0] pos;
 wire [7:0] prefix=has_header ? 12 : 0;
 wire [7:0] data_start=prefix+8'd11;
 wire [7:0] cell_bytes={cells,1'b0};
 assign size={1'b0,data_start}+{1'b0,cell_bytes};
 assign done=state==FINISHED;
 assign raw_load=0; assign raw_emit=0; assign cell_word=0;
 assign group_start=0; assign group_count=0;
 always @* begin
   raw=0;address=state==READ_CELL || state==COPY_CELL ? {1'b1,pos} : {1'b0,pos};
   write_en=run && !reset && (state==HEADER || state==COMMAND || state==COPY_CELL);
   case(state)
     HEADER:case(pos)
       0,1:write_data=8'hff;
       2:write_data=generation[15:8]; 3:write_data=generation[7:0];
       4:write_data={3'd0,base[12:8]}; 5:write_data=base[7:0];
       6:write_data=0;7:write_data=cells;
       8:write_data=crc[15:8];default:write_data=crc[7:0];
     endcase
     COMMAND:write_data=cells-1'b1;
     default:write_data=q;
   endcase
 end
 assign write_address=state==HEADER ? prefix+pos : state==COMMAND ? prefix+8'd10 : data_start+pos;
 assign crc_arg=first_cell && cell_write ? 16'hffff : crc;
 assign crc_data=cell_write ? input_byte : q;
 always @(posedge clk)begin
   if(reset || !run)begin
     state<=IDLE;pos<=0;
     if(!reset && cell_write)crc<=folded;
   end else case(state)
     IDLE:begin pos<=0;state<=HEADER;end
     HEADER:if(pos==9)state<=COMMAND;else pos<=pos+1'b1;
     COMMAND:begin pos<=0;state<=READ_CELL;end
     READ_CELL:state<=COPY_CELL;
     COPY_CELL:if(pos+8'd1==cell_bytes)begin pos<=0;crc<=16'hffff;state<=READ_PACKET;end
               else begin pos<=pos+1'b1;state<=READ_CELL;end
     READ_PACKET:state<=CRC_PACKET;
     CRC_PACKET:begin
       crc<=folded;
       if({1'b0,pos}+9'd1==size)state<=FINISHED;
       else begin pos<=pos+1'b1;state<=READ_PACKET;end
     end
     default:state<=FINISHED;
   endcase
 end
endmodule
