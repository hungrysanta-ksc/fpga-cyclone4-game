# SPDX-License-Identifier: MIT
from prepare_fps1397 import *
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
    from test_fps1377 import overlap
    tb=overlap(tb).replace(' snap(', ' snap(.idle1397(drained&&idle),')
    return tb.replace('if(!can_start || !lease204', """drained=0;#0;
   if(can_start!==0)$fatal(1,"undrained");
   drained=1;rd=1;#0;
   if(can_start!==0)$fatal(1,"request");
   tick();rd=0;#0;
   if(can_start!==0)$fatal(1,"response");
   tick();#0;
   if(can_start!==1 || !lease204""").replace('PASS overlap1375','PASS clean1386 idle1397')

original_run=spi.run
def connected(name,folder,top,tb,*args,**kw):
    if name=='timing':
        tb=tb.replace("check(80,45)", "check(63,45)").replace("check(127,45)", "check(63,45)").replace(
            'event_edge(1,0);delay_n(40);', 'event_edge(1,0);delay_n(6);event_edge(0,1);delay_n(35);check(70,41);event_edge(1,0);delay_n(40);')
    # Legacy isolated snapshot tests exercise the conservative busy path.
    if 'idle1397' not in tb and 'nes_mixed_snapshot1067 #' in tb and (folder/'nes_chr_snapshot.sv').exists() and 'idle1397' in (folder/'nes_chr_snapshot.sv').read_text():
        import re
        tb=re.sub(r'(nes_mixed_snapshot1067 #.*?\)\s*\w+\s*\()',r"\g<1>.idle1397(1'b0),",tb,flags=re.S)
    return original_run(name,folder,top,tb,*args,**kw)
spi.run=connected

if __name__=='__main__':
 for task in sys.argv[2:]:
    if task=='lead':
        from lead_fps1397 import check
        check(root)
    elif task=='backdrop':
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
