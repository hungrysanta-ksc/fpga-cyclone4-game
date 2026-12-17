// SPDX-License-Identifier: MIT
// The second phase takes the very same live capture taps. Only bus traffic
// differs. Both banks are initialized through the primary cold transfers.
 integer epoch,acks6=0,acks24=0;
 reg [23:0] alt_addr;
 reg alt_rd=1,alt_wr=1;
 reg [7:0] alt_in;
 wire [7:0] alt_out;
 wire alt_hit,alt_free,alt_fault;
 wire dual=f>=907;
 `ifdef OBJ1209
 wire [6:0] alt_index;
 wire alt_req;
 `ifdef SLOTS1210
 nes_port1207 #(.SHARED_OBJ(1),.PACKED_SLOTS(1))
 `else
 nes_port1207 #(.SHARED_OBJ(1))
 `endif
 other(.shared_req(alt_req),.shared_index(alt_index),
  .shared_data(frame.shared_data),.shared_grant(frame.shared_grant),
 `else
 nes_port1207 other(.shared_data(49'd0),.shared_grant(1'b0),
 `endif
  .clk(clk),.reset(reset),.stop(cart_stop),.start(capture_begin),
  .seal(owned),.valid_geometry(frame.cart.valid_geometry),.generation(generation+16'd1),
  .groups(frame.real_groups),.line(frame.row_commit),.patched(frame.row_patched),
  .changed(group_we),.y(frame.committed_row),.col(column1187),.copying(cell_we),
  .x(frame.stream_bus[9:4]),.cell_in({raw_cell[15:14],raw_cell[12:0]}),
  .sprite(frame.stream_bus[66]),.spr_index(frame.stream_bus[65:59]),.spr_data(frame.stream_bus[58:10]),
  .count(object_count),.unsupported(frame.cart.unsupported),
  .address(dual?alt_addr:cart_addr),.read_n(dual?alt_rd:cart_rd),.write_n(dual?alt_wr:cart_wr),
  .din(dual?alt_in:cart_in),.dout(alt_out),.selected(alt_hit),.source_free(alt_free),
  .fault(alt_fault),.retired());
 always @(posedge clk)if(!reset)begin
   `ifdef OBJ1209
   if(alt_req!==frame.shared_req || (alt_req && alt_index!==frame.shared_index))
     $fatal(1,"divergent OBJ request");
   `endif
   if(alt_fault || alt_free!==frame.cart.source_free && owned)$fatal(1,"phase release %d",f);

 end
 task automatic cpu(input integer phase);
   integer fd_cpu,tm,op,a,v,g,amount;
   reg [7:0] actual;
   begin
     fd_cpu=$fopen($sformatf("trace%0d.txt",phase),"r");
     amount=0;
     wait(f==907 && capture_begin);@(negedge clk);
     while($fscanf(fd_cpu,"%d %d %d %d %d",tm,op,a,v,g)==5)begin
       while(ticks+1-epoch<tm)cycle();
       if(ticks+1-epoch!=tm)$fatal(1,"bus overlap %d",tm);
       if(phase==6)begin
         cart_addr=a;cart_in=v;cart_rd=op!=1;cart_wr=op!=2;
       end else begin
         alt_addr=a;alt_in=v;alt_rd=op!=1;alt_wr=op!=2;
       end
       cycle();
       actual=phase==6?cart_out:alt_out;
       if(!(phase==6?cart_hit:alt_hit) || (op==1 && actual!==v[7:0]))
         $fatal(1,"bus phase=%d g=%d t=%d addr=%h got=%h want=%h",phase,g,tm,a,actual,v);
       if(a=='h6062)begin
         if(!(phase==6?frame.cart.retired:other.retired))$fatal(1,"not retired");
         if(phase==6)acks6++;else acks24++;
       end
       if(phase==6)begin cart_rd=1;cart_wr=1;end
       else begin alt_rd=1;alt_wr=1;end
       amount++;
     end
     $display("BUS1207 %0d %0d",phase,amount);
   end
 endtask
 initial cpu(6);
 initial cpu(24);
