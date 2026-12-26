# SPDX-License-Identifier: MIT
from prepare_fps1388 import *
import test_fps1372 as bench
from test_fps1377 import enable
from unittest.mock import patch
from test_fps1372 import spi
import runpy
root=OUT/sys.argv[1]

def pages(tb,src):
    live=(src/'nes_live_joint.sv').read_text()
    fine='// receipt1386 begin' in live
    if fine:
        logic=live.split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
    else:
        logic=live[live.index(' assign fine_receipt='):live.index(' nes_mixed_snapshot1067 #')]
    tb=tb.replace(" wire [95:0] tx;","")
    wiring="""
 wire [95:0] tx;
 wire [7:0] clean_pages;
 wire fine_receipt;
 wire capture_begin611=start,snapshot_ready=can_start,chr_changed=changed;
 wire native_release_frame=release_in,native_geometry_valid=1;
 wire [3:0] native_export_error=0;
 wire [5:0] changed_group=6;
 integer captures;
 always @(posedge clk)if(reset)captures<=0;else if(start)captures<=captures+1;
 always @(negedge clk)if(!reset && tx_valid && export_dut.state==1)
   if({tx[48],tx[11:3]} !== (captures==1 ? 10'h0 : 10'hEXPECTED))$fatal(1,"receipt %h",tx);
 """.replace('EXPECTED','24c' if "BASE(18'h3b000)" in live else '20c' if fine else '154')
    tb=enable(tb).replace('.chr_unchanged(clean)', '.chr_unchanged(&clean_pages)').replace(".fine_receipt(1'b0)",'.fine_receipt(fine_receipt)').replace('.clean_pages({8{clean}})', '.clean_pages(clean_pages)')
    if fine:
        tb=tb.replace('.fine_receipt(fine_receipt)',".fine_receipt(1'b1)").replace('.chr_unchanged(&clean_pages)', '.chr_unchanged(!fine_receipt)')
        wiring=wiring.replace("10'h0 :", "10'h201 :")
    return tb.replace(' nes_mixed_snapshot1067 #(',wiring+logic+'\n nes_mixed_snapshot1067 #(').replace('q<=pattern^',"q<=(scan[10:7]==6?pattern:8'h31)^")

def clean(tb):
    # Demand eligibility only after plan END and reader drain.
    tb=enable(tb).replace('.read_gen(gen)', '.read_gen(owner)')
    i=tb.index('   read_shadow(pattern);changed')
    return tb[:i]+"""
   read_shadow(pattern);
   if(can_start || !lease204 || export_ok)$fatal(1,"unconfirmed");
   drained=0;done=1;tick();done=0;wait(plan_closed204);repeat(12)tick();
   if(!snap.held || can_start || retire_permitted204)$fatal(1,"undrained");
   drained=1;#0;
   if(!can_start||!retire_permitted204)$fatal(1,"late");
   start=1;tick();start=0;gen++;owned=1;tick();
   if(!snap.held || !clean || snap.owner!=gen || export_ok)$fatal(1,"generation");
   wait(export_dut.state==8 && ack_ready);repeat(40)tick();
   if(!snap.held || export_ok || owner==gen)$fatal(1,"stale END");
 endtask
 """+tb[tb.index(' task automatic ack;'):tb.index('   repeat(2)begin')]+"""
   repeat(3)begin
     finish_plan();ack();handoff();read_shadow(pattern);
   end
   finish_plan();cold();
   $display("PASS clean1386 END drain EA wrap STOP");
   $finish;
 end
endmodule
"""

if __name__=='__main__':
 for task in sys.argv[2:]:
    if task=='edge':
        import edge_fps1388
        edge_fps1388.test(root)
    elif task=='gate':
        import gate_fps1387
        gate_fps1387.test(root)
    elif task in ('pins','old','new','repair'):
        from bus_fps1387 import measure
        measure(root,task)
    elif task in ('pages','clean'):
        for name,src in [('mxr',root/TREE),('192',root/TREE),('191',root/'shared/191'),('sh2u',root/'shared/sh2u')]:
            for phase in (1,2):
                bench.test(root,src,f'{task}-{name}-{phase}',1,phase,name=='192',
                           clean if task=='clean' else lambda tb:pages(tb,src))
    elif task=='legacy':
        for k in bench.CARTS:bench.mixed_path(root,k)
        bench.boundary(root)
        from prepare_fps1373 import RTL as old
        shutil.copyfile(old/'kuro-gameplay.bin',root/'kuro-gameplay.bin')
        spi.checkpoint(OUT=root,CARTS={TREE:bench.CARTS['mx195s']},cart_name=TREE,scene='kuro',words=2146)
    elif task=='shared':
        import prepare_fps1377 as old
        with patch.object(old,'OUT',OUT),patch.object(sys,'argv',['test_fps1377.py',root.name,task]):
            runpy.run_module('test_fps1377',run_name='__main__')
    elif task=='epoch':
        from tail_fps1379 import check
        check(root,task)
    else:
        import trace_fps1388 as trace
        with patch.object(trace,'OUT',OUT):
            trace.check(root,task)
