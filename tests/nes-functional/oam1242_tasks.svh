// SPDX-License-Identifier: MIT
// Drive the last tile edge and the tail using different strobe lengths.
task automatic last_tile;
  tile_covered=0;address='h42a01f;read_n=0;step();
  tile_covered=1;step();
  if(oam_hit || oam_done)$fatal(1,"stole last tile");
  read_n=1;step();
endtask
task automatic read_tail(input integer offset,input [7:0] v);
  address='h42a020+offset;read_n=0;
  repeat(1+(offset%4))begin
    step();
    if(!oam_hit || oam_byte!==v || bad_oam || oam_done)
      $fatal(1,"OAM mismatch %d %d %h expected %h",g,offset,oam_byte,v);
  end
  read_n=1;step();
endtask
task automatic restart_tail;
  take=1;tile_covered=0;read_n=1;step();take=0;
  issued_objects=now_objects;
  last_tile();
endtask
task automatic reject_tail(input integer offset);
  address='h42a020+offset;read_n=0;step();read_n=1;step();
  if(!bad_oam || oam_done)$fatal(1,"bad order");
endtask
task automatic test_tail;
  integer j;
  last_tile();
  for(j=0;j<4*extent;j++)begin
    if(j%4==0 && $fscanf(fd,"%h",exp)!=1)$fatal(1,"missing OAM word");
    read_tail(j,exp[(j%4)*8+:8]);
    if(oam_done!==(j==4*extent-1))$fatal(1,"wrong completion");
    checked_bytes++;
  end
  if(g==975)begin
    reject_tail(4*extent);
    restart_tail();reject_tail(1);
    restart_tail();read_tail(0,side.storage[128][7:0]);reject_tail(0);
    restart_tail();address='h006070;write_n=0;#1;
    if(!premature)$fatal(1,"early publish");
    address='h006062;#1;
    if(!premature)$fatal(1,"early ACK");
    write_n=1;
    for(j=0;j<4*extent-1;j++)read_tail(j,side.storage[128+j/4][(j%4)*8+:8]);
    address='h42a020+j;read_n=0;step();
    if(oam_done)$fatal(1,"early receipt");
    stop=1;step();read_n=1;step();
    if(oam_done || consumed_oam!=0 || old_objects!=0)$fatal(1,"stop");
    stop=0;
    // A full bank transitioning to zero still needs 128 hide bytes.
    staged_source=0;seal=1;count=32;step();seal=0;
    retired=1;step();retired=0;
    seal=1;count=0;step();seal=0;staged_source=1;
    restart_tail();
    for(j=0;j<128;j++)read_tail(j,j%4==1 ? 8'hf0 : 8'h00);
    if(!oam_done || consumed_oam!=128)$fatal(1,"full hide");
    retired=1;step();retired=0;
    restart_tail();reject_tail(0); // both empty
    staged_source=0;seal=1;count=33;step();seal=0;staged_source=1;
    restart_tail();reject_tail(0); // beyond direct capacity
    staged_source=0;seal=1;count=1;step();seal=0;staged_source=1;
    restart_tail();issued_objects=0;reject_tail(0);
    restart_tail();cold=1;reject_tail(0);cold=0;
    $display("PASS1242 tail=%0d faults=10 hide=128",checked_bytes);
  end
endtask
