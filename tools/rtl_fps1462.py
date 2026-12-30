# SPDX-License-Identifier: MIT
"""Bind the actual batch/lease/export and each CHR reader. Model the external buses."""
import sys
from pathlib import Path
from prepare_fps1462 import OUT,TARGETS,MIXED
from lease_fps1414 import simulate,PARTS

def bench(k,board):
    live=(board/'nes_live_joint.sv').read_text()
    tb=(Path(__file__).with_name('snapshot_fps1372.sv')).read_text()
    tb=tb.replace('module snapshot1372_tb;', 'module test #(parameter P=1)(output bit passed);')
    tb=tb.replace('#PHASE;', '#(P);').replace('EARLY','1').replace('#1500000','#9000000')
    tb=tb.replace('$finish;', 'passed=1;').replace('PASS export1372','PASS '+k).replace(',PHASE);',',P);')
    tb+="""
module snapshot1372_tb;
 wire a,b;
 test #(1) a1(a);
 test #(2) a2(b);
 initial begin wait(a && b);$finish;end
endmodule
"""
    front,rest=tb.split(' nes_mixed_snapshot1067 #',1)
    rest=' nes_capture_lease201 lease'+rest.split(' nes_capture_lease201 lease')[1]
    kind=(board/'nes_chr_snapshot.sv').read_text()
    is_grant='stable,invalid' in kind
    jbk=k=='jbk'
    ext=k=='ex5r'
    if jbk:
        assert '.display_owned(display_owned && !(plan_closed204 && retire_permitted204))' in live
    else:
        assert '.retire(plan_closed204 && retire_permitted204)' in live
    width=14 if k=='sxu' else 13
    front=front.replace('wire [12:0] scan;',f'wire [{width-1}:0] scan;')
    front=front.replace("q<=pattern^scan[7:0];", "q<=(scan=='h345 ? pattern : 8'h31)^scan[7:0];")
    ports="""
 wire fence=plan_closed204 && retire_permitted204;
 bit finish;
 wire ready;
 wire [17:0] returned;
 wire [15:0] tag;
 wire [18:0] addr;
 wire [7:0] wb;
 wire oe,we,drive;
 bit [7:0] mirror[0:32767];
"""
    if ext or not (is_grant or k in MIXED):
        ports+="""
 always @(posedge clk)begin
   if(!we)begin
     if(!oe || !drive || reset)$fatal(1,"SRAM conflict");
     mirror[addr[14:0]]<=wb;
   end
 end
"""
    if ext:
        ports+="""
 wire blocked;
 bit store;
 nes_chr_jump1098 snap(.clk(clk),.reset(reset),.paused(1'b0),.first(1'b1),.rendering(1'b1),
   .live_read(1'b0),.live_write(store),.live_address(15'h345),.live_data(pattern^8'h45),
   .state_address(25'b0),.state_write(1'b0),.state_data(8'd0),
   .start(start),.finish(finish),.discard(1'b0),.retire(fence),.generation(gen+16'd1),.retire_gen(retire_gen204),
   .req(rd),.cancel(1'b0),.addr(18'h345),.gen(gen),.ready(ready),.idle(idle),.response(reply),
   .error(err),.data(data),.reply_addr(returned),.reply_gen(tag),.can_start(can_start),
   .blocked(blocked),.conflict(conflict),.unchanged(clean),.ram_addr(addr),.oe_n(oe),.we_n(we),
   .drive(drive),.out_data(wb),.ram_q(mirror[addr[14:0]]));
"""
        rest=rest.replace('capture();handoff();read_shadow(pattern);',"""wait(can_start);tick();
   store=1;tick();store=0;repeat(4)tick();capture();handoff();read_shadow(pattern);""")
    else:
        module='nes_chr_snapshot'
        key="18'h345"
        if k in MIXED:
            size,base=(11,'20000') if k=='191' else (12,'3b000')
            module=f"nes_mixed_snapshot1067 #(.WIDTH({size}),.BASE(18'h{base}))"
            assert module in live
            key="18'h"+format(int(base,16)+0x345,'x')
        ports+=f" {module} snap(.clk(clk),.reset(reset),.changed(changed),.start(start),.collecting(start),.discard(1'b0),"
        if jbk:
            ports+='.release_capture(release_in),.display_owned(lease204 && !fence),.display_gen(owner),'
        else:
            ports+=".retire(fence),.start_gen(gen+16'd1),.retire_gen(retire_gen204),"
        ports+="""
  .frame_unchanged(clean),.can_start(can_start),.conflict(conflict),.scan_addr(scan),.scan_data(q),
  .read_req(rd),.cancel(1'b0),.read_addr(KEY),.read_gen(gen),.ready(ready),.idle(idle),
  .data(data),.response(reply),.error(err),.reply_addr(returned),.reply_gen(tag)""".replace("KEY",key)
        if is_grant:
            # Model the checkpoint shadow as unavailable from the first write
            # until both ownership and the copy latency have expired.
            ports+=""",.changed_group(6'd6),.held(lock),.stable(!pending && !changed),
              .invalid(changed),.grant(lock));
 wire lock;
 bit pending;
 bit [7:0] frozen;
 always @(posedge clk) begin
   if(reset || changed)pending<=1;
   else if(!lock)begin pending<=0;frozen<=pattern;end
 end
"""
            if 'stable,invalid,grant' not in kind:ports=ports.replace(', .grant(lock)','').replace(',.grant(lock)','')
            front=front.replace("q<=(scan=='h345 ? pattern : 8'h31)^scan[7:0];","q<=frozen^scan[7:0];")
            ports=' wire lock; bit pending; bit [7:0] frozen;\n'+ports.replace(' wire lock;\n bit pending;\n bit [7:0] frozen;','')
            front=front.replace(' always @(posedge clk)q<=',' bit [7:0] frozen;\n always @(posedge clk)q<=')
            ports=ports.replace('bit [7:0] frozen;','')
        elif k in MIXED:
            ports+=");\n"
        else:
            if 'input wire rendering,capture_end' in kind:ports+=", .rendering(1'b1),.capture_end(finish)"
            if 'input wire slot,' in kind:ports+=", .slot(1'b1)"
            if 'bg_lookup' in kind:ports+=", .bg_lookup(9'b0)"
            group="7'd13" if k in ('chrram','chrram-debug','m5f') else "7'd6" if k=='sxu' else "6'd6"
            ports+=", .changed_group("+group+"),.ram_q(mirror[addr[14:0]]),.ram_addr(addr),.oe_n(oe),.we_n(we),.drive_data(drive),.write_data(wb));\n"
    rest=rest.replace('start=0;gen++;owned=1;tick();','''start=0;gen++;tick();
   finish=1;tick();finish=0;owned=1;tick();''')
    if 'input wire rendering,capture_end' in kind:
        rest=rest.replace('finish=1;tick();','wait(snap.state==4 && !snap.dirty);repeat(8)tick();finish=1;tick();')
    rest=rest.replace('||conflict||clean' ,'||conflict')
    rest=rest.replace('rd=1;tick();rd=0;', '''wait(ready);tick();rd=1;tick();rd=0;
   wait(reply);if(tag!==gen || returned[10:0]!==11'h345)$fatal(1,"wrong read");''')
    rest=rest.replace('repeat(4105)tick();','repeat(2)tick();wait(can_start);tick();')
    rest=rest.replace('if(lease204||can_start||plan_closed204','if(lease204||plan_closed204')
    if jbk:
        rest=rest.replace('snap.owner==owner','gen==owner')
    if ext:
        rest=rest.replace('changed=1;pattern=pattern+1\'b1;tick();changed=0;',"""store=1;pattern=pattern+1'b1;tick();
   if(!blocked)$fatal(1,"write must wait");""")
        rest=rest.replace('drained=1;tick();repeat(2)tick();', 'drained=1;tick();if(blocked)$fatal(1,"blocked after drain");tick();store=0;repeat(3)tick();')
    return front+ports+rest

def check(k):
    b=OUT/k/'board'
    log=simulate('lease-'+k,b,'snapshot1372_tb',bench(k,b),PARTS,OUT=OUT,timeout=300)
    rows=[l for l in log.splitlines() if l.startswith('# PASS ')]
    assert len(rows)==2 and {int(l.split('phase=')[1][0]) for l in rows}=={1,2}
    print('PASS',k,flush=True)

if __name__=='__main__':
    failures=[]
    for k in sys.argv[1:] or TARGETS:
        try:check(k)
        except Exception as e:
            failures.append(k)
            print(k,str(e)[-400:],flush=True)
    if failures:raise ValueError(failures)
