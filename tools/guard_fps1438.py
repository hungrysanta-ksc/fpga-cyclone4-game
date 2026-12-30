# SPDX-License-Identifier: MIT
"""Check 2234 page receipts at generation, restore, and discard boundaries."""
from test_fps1438 import OUT,ROOT,COUNT
from loader_cart1102 import run
from test_boards1338 import replay

TB="""module receipt;
 bit clk,reset=1,start,invalid,discard,retire,collecting;
 bit [15:0] gen,done;
 bit [5:0] group_id;
 wire [7:0] clean;
 wire held,ready,conflict;
 nes_chr_snapshot s(.clk(clk),.reset(reset),.start(start),.changed(1'b0),.collecting(collecting),
 .discard(discard),.retire(retire),.start_gen(gen),.retire_gen(done),.changed_group(group_id),
 .clean_pages(clean),.can_start(ready),.conflict(conflict),.held(held),.stable(!invalid),
 .invalid(invalid),.read_req(1'b0),.cancel(1'b0),.grant(1'b0),.scan_data(8'd0),
 .read_addr(18'd0),.read_gen(16'd0));
 task tick; #5;clk=1;#5;clk=0;#1;endtask
 task capture(input [7:0] dirty);
   if(!ready)$fatal;
   gen=gen+1;start=1;tick();start=0;
   if(!held || clean!==~dirty || ready || conflict)$fatal(1,"dirty %h clean %h",dirty,clean);
 endtask
 task finish_frame;
   done=gen;retire=1;tick();retire=0;if(held)$fatal;
 endtask
 initial begin
   tick();reset=0;tick();capture(255);finish_frame();
   capture(0);finish_frame();
   for(int i=0;i<64;i++)begin
     group_id=i;invalid=1;start=1;tick();if(ready || held)$fatal;
     start=0;invalid=0;tick();capture(1<<(i>>3));
     done=gen-1;retire=1;tick();retire=0;if(!held)$fatal;
     invalid=1;group_id=56;tick();if(clean!==(8'hff^(8'd1<<(i>>3))))$fatal;
     group_id=0;finish_frame();invalid=0;tick();capture(129);finish_frame();
   end
   capture(0);invalid=1;collecting=1;tick();if(!conflict)$fatal;
   discard=1;tick();discard=0;invalid=0;collecting=0;tick();capture(255);
   reset=1;tick();reset=0;tick();capture(255);
   $display("PASS dirty coverage, held, late write, stale retire, discard, reset");
   $finish;
 end
endmodule"""

def split():
    n=0
    rows=[]
    with (ROOT/'ten-pins.txt').open('rb') as f:
        for line in f:
            rows.append(line)
            if line.split()[2]==b'0ea':
                assert len(rows)==77151 and rows[0].split()[2:4]==[b'007',b'101']
                key=f'ten{n:02d}'
                (ROOT/(key+'-pins.txt')).write_bytes(b''.join(rows))
                replay(key,OUT/'trial/cool',ROOT)
                print('PASS',key,flush=True)
                rows=[]
                n+=1
    assert not rows and n==COUNT

if __name__=='__main__':
    run('receipt',OUT/'trial/cool','receipt',TB,'nes_chr_snapshot',OUT=OUT)
    for tree in ('m5j','m5w','fk','n19r'):
        assert (OUT/tree/tree/'nes_chr_snapshot.sv').read_bytes()==(OUT/'trial/cool/nes_chr_snapshot.sv').read_bytes()
    window=(TB.replace(".grant(1'b0),","").replace("capture(1<<(i>>3))","capture(255)")
            .replace("clean!==(8'hff^(8'd1<<(i>>3)))","clean!==0").replace("capture(129)","capture(255)"))
    run('window',OUT/'m5d/m5d','receipt',window,'nes_chr_snapshot',OUT=OUT)
    split()
