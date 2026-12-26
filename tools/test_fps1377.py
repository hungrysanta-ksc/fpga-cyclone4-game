# SPDX-License-Identifier: MIT
"""Exercise the read lease, exporter and the original E9/EA CDC together."""
from prepare_fps1377 import OUT,TREE,REPO,RTL
from unittest.mock import patch
import test_fps1373 as replay
import test_fps1372 as bench
import sys

def enable(tb):
    return tb.replace('nes_mixed_snapshot1067 #(', 'nes_mixed_snapshot1067 #(.SHARE_CLEAN(1),').replace('.collecting(start)', '.collecting(owned),.display_valid(lease204),.display_gen(owner),.live_gen(gen)')

def overlap(tb):
    tb=enable(tb).replace('.read_gen(gen)', '.read_gen(owner)')
    i=tb.index('   read_shadow(pattern);changed')
    return tb[:i]+"""
   read_shadow(pattern);
   if(!can_start || !lease204 || export_ok)$fatal(1,"missed overlap");
   start=1;tick();start=0;gen++;owned=1;tick();
   if(!clean || snap.reply_gen!=owner || snap.owner!=gen || can_start)$fatal(1,"pending");
   read_shadow(pattern);
   drained=0;done=1;tick();done=0;wait(plan_closed204);repeat(12)tick();
   if(snap.reply_gen!=owner || !snap.held || retire_permitted204)$fatal(1,"drain");
   drained=1;repeat(10)tick();
   if(!snap.held || snap.owner!=gen || export_ok)$fatal(1,"promotion");
   wait(export_dut.state==8 && ack_ready);repeat(40)tick();
   if(!snap.held || export_ok || owner==gen)$fatal(1,"stale END");
 endtask
 """+tb[tb.index(' task automatic ack;'):tb.index('   repeat(2)begin')]+"""
   repeat(3)begin
     finish_plan();ack();handoff();read_shadow(pattern);
   end
   finish_plan();cold();
   $display("PASS overlap1375 old E9 bytes, new D3, END drain, EA, wrap, STOP");
   $finish;
 end
endmodule
"""

def guards(root):
    run=bench.spi.run
    def active(name,src,top,tb,*a,**kw):
        if name.startswith('pages-'):
            tb=enable(tb).replace('.chr_unchanged(clean)', '.chr_unchanged(&clean_pages)')
        return run(name,src,top,tb,*a,**kw)
    with patch.object(bench.spi,'run',active):
        replay.checks(root)

def admission(root):
    for name,src in [('mxr',root/TREE),('192',root/TREE),('191',root/'shared/191'),('sh2u',root/'shared/sh2u')]:
        for phase in (1,2):
            bench.test(root,src,f'overlap-{name}-{phase}',1,phase,name=='192',overlap)

if __name__=='__main__':
    root=OUT/sys.argv[1]
    for task in sys.argv[2:]:
        if task=='guards':guards(root)
        elif task=='overlap':admission(root)
        elif task=='shared':
            run=bench.spi.run
            def coupled(name,src,top,tb,*a,**kw):
                tag='frame' if name.startswith('tile-') else 'gen'
                tb=enable(tb)
                assert '.SHARE_CLEAN(1)' in tb and '.start_gen('+tag+')' in tb
                tb=tb.replace('.start_gen('+tag+')',f".start_gen({tag}),.live_gen({tag}),.display_gen({tag}),.display_valid(1'b1)",1)
                if tag=='gen':
                    tb=tb.replace('.changed(change)',".changed(change),.store_addr(13'd0),.store_data(live[0])")
                run('shared-'+name,src,top,tb,*a,**kw)
            with patch.object(bench.spi,'run',coupled):
                for k in bench.CARTS:bench.mixed_path(root,k)
            print('PASS shared',flush=True)
        elif task=='receipts':
            # Compare exported whole-CHR flag to the physical page mask.
            run=bench.spi.run
            def receipts(name,src,top,tb,*a,**kw):
                if not name.startswith('pages-'):return
                tb=enable(tb).replace('.chr_unchanged(clean)', '.chr_unchanged(&clean_pages)')
                tb=tb.replace('if(tx[11:4] !==', 'if(tx[3]!==0 || tx[11:4] !==')
                run('mask-'+name,src,top,tb,*a,**kw)
            with patch.object(bench.spi,'run',receipts):
                replay.checks(root,pages_only=True)
        elif task=='burst':
            from burst_fps1377 import check
            check(root)
        elif task=='stores':
            import json
            rows=json.loads((OUT.parent/'nes-window1376/capture/writes.json').read_bytes())
            assert len(rows)==4096
            stamps=[((fr-846)*262*341+dot)*4 for fr,addr,v,dot in rows]
            assert max(stamps)<1<<20 and all(a<b for a,b in zip(stamps,stamps[1:]))
            fn=root/'stores.hex'
            fn.write_text(''.join(f'{stamp:05x}{addr:03x}{v:02x}\n' for stamp,(_,addr,v,_) in zip(stamps,rows)))
            tb=(REPO/'tools/stores_fps1376.sv').read_text().replace('STORES_FILE','pins.txt')
            from prepare_fps1376 import RTL as PREVIOUS
            old=(PREVIOUS/TREE/'nes_chr_snapshot.sv').read_text()
            tb=old.replace('module nes_mixed_snapshot1067','module control1375')+'\n'+tb
            bench.spi.run('stores',root/TREE,'stores1376',tb,'nes_chr_snapshot',pins=fn,OUT=root)
            print('PASS stores',flush=True)
        elif task=='dots':
            tb=(REPO/'tools/snapshot_fps1375.sv').read_text()
            live=(root/TREE/'nes_live_joint.sv').read_text()
            frame=(root/TREE/'nes_native_frame201.sv').read_text()
            tb=tb.replace('GATE_EXPR',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0])
            tb=tb.replace('wire ppu_ce=', "wire uploading1377=1'b0;wire ppu_ce=tap_ce && ")
            tb=tb.replace('FRAME_EXPR',frame.split('wire start=')[1].split(';')[0])
            tb=tb.replace('BEGIN_EXPR',frame.split('assign capture_begin=')[1].split(';')[0])
            # Compile the unmodified 1374 file as the control, only rename its module.
            from prepare_fps1375 import RTL as EARLY
            old=(EARLY/'fit01/fit/inputs/nes_chr_snapshot.sv').read_text()
            tb=old.replace('module nes_mixed_snapshot1067','module baseline1374')+'\n'+tb
            bench.spi.run('dots',root/TREE,'dots1375_tb',tb,'nes_chr_snapshot',OUT=root)
            print('PASS dots',flush=True)
        else:
            import capture_fps1370 as far
            key,phase=task.split(':')
            replay.test.state=far.state if int(key[1:])>1000 else replay.state
            replay.test.sample(root,key,int(phase))
