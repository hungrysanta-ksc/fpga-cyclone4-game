# SPDX-License-Identifier: MIT
from prepare_fps1394 import *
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
    if task=='backdrop':
        import test_fps1370 as cap
        import test_fps1391 as ref
        # 1827 is the last NMI snapshot before the fully blank upload.
        # Sample 7:257 two frames later, without relying on another NMI.
        original=cap.run
        def delayed(*args,**kwargs):
            adapt=kwargs['adapt']
            def skip(tb):
                tb=adapt(tb)
                assert tb.count('   recording=1;')==1
                return tb.replace('bit recording=0','integer skipped=0; bit recording=0').replace(
                  '   recording=1;','   if(skipped<2)skipped++;else recording=1;')
            kwargs['adapt']=skip
            return original(*args,**kwargs)
        folder=root/'wide1'
        if not (folder/'u1829-pins.txt').exists():
            with patch.object(cap,'state',lambda k:ref.state('u1827')),patch.object(cap,'run',delayed),patch.object(cap.mixed,'display',lambda k:None):
                cap.sample(root,'u1829',1)
        assert '# PASS pin capture' in (folder/'u1829-vsim.log').read_text(errors='replace')
        # The standard replay requires at least one enabled BG line. This
        # test requires exactly 224 backdrop lines and zero sprites instead.
        tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
        tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),").replace('!normal ||','normal!=0 || blanks!=224 || object_count!=0 || raw!=0 ||')
        tb=tb.replace('if(geometry_valid)begin','if(!geometry_valid)$fatal(1,"geometry");if(geometry_valid)begin')
        spi.run('replay-1117-u1829',folder/TREE,'replay1106',tb,
                'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
                OUT=folder,pins=folder/'u1829-pins.txt')
        with patch.object(sys,'argv',['test',root.name,'new','u1829']):
            ref.measure(root,'new')
    elif task in ('burst','prior'):
        import gate_fps1394
        gate_fps1394.test(root,prior=task=='prior')
    elif task=='edge':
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
