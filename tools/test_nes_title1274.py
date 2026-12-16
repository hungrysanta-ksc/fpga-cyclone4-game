# SPDX-License-Identifier: MIT
"""Exercise the installed journal with recorded title fetches. No game data in Git."""
from pathlib import Path
from itertools import groupby
import struct, sys, shutil, tempfile, subprocess

def read(path,top_fine=None):
    data=path.read_bytes()
    at=0
    out={}
    for frame in range(11,441):
        i,n=struct.unpack_from('<HH',data,at)
        at+=4
        assert i==frame
        seq=struct.iter_unpack('<HH',data[at:at+4*n])
        at+=4*n
        if frame<13:continue  # rendering not yet stable
        # Pre-render plus 240 lines. The two prefetches after OBJ begin
        # the next line. Omit the mixed split line as a separate raw patch.
        runs=[list(g) for _,g in groupby(seq,key=lambda p:p[0]>=4096)]
        assert len(runs)==483 and all(len(r)==8 for r in runs[1::2])
        groups=[]
        for y in range(9,233):
            if y==194:continue
            assert len(runs[y*2])==34
            row=runs[y*2][:33]
            fine=row[0][0]&7
            if y==9 and top_fine is not None:top_fine[i]=fine
            tags=[k for a,k in row]
            assert all(a<4096 and (a&7)==fine for a,k in row)
            if not groups or tags!=groups[-1] or fine==0 or fine!=prev+1:
                groups.append(tags)
            prev=fine
        assert len(groups)==29
        out[i]=sum(groups,[])
    assert at==len(data)
    return out

SV=r"""// Replay the BG component alone. Both banks already have every CHR tile,
// identical attributes, aligned columns, immediate SRAM and no competing I/O.
module title1274;
 reg clk=0,reset=1,stop=0,start=0,seal=0,line=0,copying=0;
 wire fault;
 reg [23:0] bus=0;
 reg rd=1,wr=1;
 wire [7:0] dout;
 reg [7:0] b[0:6],num;
 reg consume;
 task get(input [23:0] addr,output [7:0] data);
 begin
   bus=addr;rd=0;repeat(2)@(negedge clk);
   data=dout;rd=1;@(negedge clk);
 end endtask
 integer q;
 // Model a reader faster than the real CPU. Consume each published prefix
 // using the seven required reads, including the second value check.
 initial begin
   consume=$test$plusargs("consume");
   forever begin
     @(negedge clk);
     if(consume && dut.available && dut.pending && !fault)begin
       get(24'h006069,num);
       if(num!==1)$fatal(1,"no batch");
       get(24'h410408,num);
       for(q=0;q<num;q++)begin
         get(24'h410000+2*q,b[0]);get(24'h410001+2*q,b[1]);
         get(24'h410100+2*q,b[2]);get(24'h410101+2*q,b[3]);
         get(24'h410200+2*q,b[4]);get(24'h410300+2*q,b[5]);
         get(24'h410300+2*q,b[6]);
         if(!fault && !stop && dut.running && ({b[0],b[1],b[4]}!=={b[2],b[3],b[5]} || b[5]!==b[6]))$fatal(1,"readback");
       end
       bus=24'h00606a;wr=0;repeat(2)@(negedge clk);wr=1;@(negedge clk);
     end
   end
 end
 reg [5:0] group_no=0,x=0;
 reg [14:0] cell_in=0;
 wire done,failed,active,map_put,needed,drained,writing,hwe,hreq,cold;
 wire [10:0] word_at;
 wire [15:0] value;
 wire [12:0] haddr;
 wire [7:0] hdata;
 reg [7:0] ram[0:8191];
 reg [12:0] tags[0:956],keys[0:231];
 wire [7:0] hrdata=ram[haddr];
 always #5 clk=~clk;
 nes_stream1206 #(.PACKED_SLOTS(1),.SHARED_OBJ(1)) slots(
   .clk(clk),.reset(reset),.stop(stop),.start(start),.seal(seal),.valid_geometry(1'b1),
   .line(line),.patched(1'b0),.changed(line),.y(8'd0),.group_no(group_no),.col(6'd0),
   .copying(copying),.x(x),.cell_in(cell_in),.count(8'd0),.sprite(1'b0),.spr_index(7'd0),
   .spr_data(49'd0),.shared_data(49'd0),.shared_grant(1'b1),.active(active),
   .needed(needed),.map_put(map_put),.word_at(word_at),.value(value),.done(done),.fault(failed));
 nes_window1207 #(.ROW_BUFFER(1)) dut(
  .clk(clk),.reset(reset),.stop(stop),.start(start),.seal(seal),.valid_geometry(1'b1),
  .finished(done),.failed(failed),.generation(16'd7),.groups(6'd29),
  .map_put(map_put),.word_at(word_at),.value(value),.active(active),
  .rebuilding(1'b0),.cold_commit(1'b0),.proof_valid(1'b0),.proof_byte(8'd0),
  .proof_offset(12'd0),.cold_owner(16'd0),.hdone(hreq),.hrdata(hrdata),
  .hwe(hwe),.haddr(haddr),.hreq(hreq),.hdata(hdata),.address(bus),.read_n(rd),.write_n(wr),.din(8'd1),.dout(dout),.fault(fault),.cold(cold),.drained(drained),.writing(writing));
 integer i,j,expected,seen=0;
 always @(posedge clk)begin
   if(hreq && hwe)ram[haddr]<=hdata;
   if(writing)seen<=seen+1;
   if(!reset && (needed || failed || dut.bad_row || dut.checker_fault))$fatal(1,"unexpected fault or miss");
 end
 initial begin
   if(!$value$plusargs("diff=%d",expected))$fatal;
   $readmemh("keys.hex",keys); $readmemh("ram.hex",ram); $readmemh("tags.hex",tags);
   repeat(6)@(negedge clk); reset=0;repeat(2060)@(negedge clk);
   dut.check_map.usable=3;dut.compact.rows.extent=29;dut.compact.rows.older=29;
   for(i=0;i<232;i++)slots.packed_lookup.entries[i+1]={2'b11,1'b0,8'hff,keys[i]};
   slots.bg_size=233;
   start=1;@(negedge clk);start=0;
   fork
    begin
     for(i=0;i<29;i++)begin
      group_no=i;line=1;@(negedge clk);line=0;
      for(j=0;j<33;j++)begin
       x=j;copying=1;cell_in={2'b00,tags[i*33+j]};@(negedge clk);
      end
      copying=0;repeat(10878)@(negedge clk);
     end
     group_no=29;seal=1;@(negedge clk);seal=0;
     repeat(10000)@(negedge clk); $fatal(1,"timeout");
    end
    begin
     wait(fault || drained);
     @(negedge clk);
     if(cold || (expected>128 ? !(dut.overflow && fault && seen==128) : (fault || seen!=expected)))$fatal(1,"bad result %d %d %d %d",seen,dut.overflow,fault,drained);
     if(consume && dut.head==0)$fatal(1,"reader did not advance");
     $display("RESULT1274 changes=%0d accepted=%0d overflow=%0d reader=%0d consumed=%0d",expected,seen,dut.overflow,consume,dut.head);
     stop=1;@(negedge clk);stop=0;repeat(2060)@(negedge clk);
     if(dut.check_map.usable || !cold || slots.bg_size!=1 || dut.tail!=0 || fault)$fatal(1,"STOP");
     $display("PASS1274");$finish;
    end
   join
 end
endmodule
"""
CASES=[(317,320),(316,320),(327,328),(328,330),(349,350)]
def run(root,tools,src):
    out=root/'prefix.log'
    flat=read(root/'fetches.bin')
    keys=sorted(set(t for row in flat.values() for t in row))
    assert len(keys)==232
    ids={k:i+1 for i,k in enumerate(keys)}
    with tempfile.TemporaryDirectory() as tmp,out.open('wb') as log:
        wd=Path(tmp)
        def write(name,values):
            (wd/(name+'.hex')).write_text(''.join(f'{v:x}\n' for v in values))
        def call(tool,*args):
            subprocess.run([tools/(tool+'.exe'),*args],cwd=wd,stdout=log,
                           stderr=subprocess.STDOUT,timeout=90,check=True)
        def page(f):
            p=bytearray(4096)
            for i,k in enumerate(flat[f]):
                r,c=divmod(i,33)
                struct.pack_into('<H',p,r*128+2*c,0x2000|ids[k])
            return p
        modules=['nes_stream1206.sv','nes_window1207.sv','nes_split1204.sv','nes_history1211.sv']
        for name in modules:shutil.copyfile(src/name,wd/name)
        (wd/'test.sv').write_text(SV)
        write('keys',keys)
        call('vlib','work')
        call('vlog','-sv',*modules,'test.sv')
        for a,b in CASES:
            write('tags',flat[b])
            write('ram',page(a)*2)
            diff=sum(i!=j for i,j in zip(page(a),page(b)))
            for mode in ('+still','+consume'):
                call('vsim','-c','-voptargs=+acc','work.title1274',f'+diff={diff}',mode,'-do','run -all; quit -f')
                log.flush()
                lines=out.read_text(errors='replace')
                assert 'Fatal:' not in lines and lines.count('PASS1274')==2*CASES.index((a,b))+1+(mode=='+consume')
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
