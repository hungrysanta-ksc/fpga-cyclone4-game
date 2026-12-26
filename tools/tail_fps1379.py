# SPDX-License-Identifier: MIT
"""Compare capture validity and retirement during forced blank using actual PPUMASK and CHR stores."""
from prepare_fps1379 import REPO,TREE,RTL,OLD
from test_fps1372 import spi
import json

def check(root,case):
    src=root/TREE
    if case=='epoch':
        spi.run(case,src,'epoch1379',(REPO/'tools/epoch_fps1379.sv').read_text(),
            'nes_source_epoch207 nes_domain_reset124',OUT=root)
        print('PASS epoch',flush=True)
        return
    live=(src/'nes_live_joint.sv').read_text()
    frame=(src/'nes_native_frame201.sv').read_text()
    assert '.collecting(native_active && (|native_display_mask[4:3]))' in live
    edges=[]
    for sid,start in enumerate((846,3044)):
        for f,_,v,d,_ in json.loads((OLD/'capture/mask.json').read_bytes()):
            if start<=f<start+3:
                edges.append(f"if(scene=={sid} && stamp>={4*((f-start)*89342+d)})native_display_mask=8'd{v};")
    tb=(REPO/'tools/burst_fps1377.sv').read_text()
    tb=tb.replace('integer index,linear_dot,first_store;', 'integer index,linear_dot;').replace('integer stamp,','integer first_store,stamp,')
    tb=tb.replace('SOURCE','pins.txt').replace('ADMISSION',live[live.index(' reg seen1377'):live.index('nes_native_capture201 native_frame(')])
    tb=tb.replace('MASK_EDGES','\n'.join(edges))
    tb=tb.replace('i==2 ? GATE77 : GATE76',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0])
    tb=tb.replace('FRAME;',frame.split('wire start=')[1].split(';')[0]+';')
    tb=tb.replace('BEGIN_EXPR',frame.split('assign capture_begin=')[1].split(';')[0])
    # path 0 = unchanged 1378, path 1 = 1379, path 2 = forced re-enable without a subsequent store.
    tb=tb.replace('prior1375','prior1378').replace('shadow( \x60SNAP_PORTS );','shadow( \x60SNAP_PORTS ,.store_addr({1\'b0,addr}),.store_data(value));')
    tb=tb.replace('.collecting(active)', '.collecting(active && (i==0 || (|native_display_mask[4:3]) || (i==2 && stamp==first_store+2)))')
    tb=tb.replace('EARLY_DROP(i==2)','EARLY_DROP(1)').replace('owned && conflict && permit','owned && permit')
    tb=tb.replace('wire fetch_owned','wire done1379=retire || (i==1 && stamp==first_store+440000);\n   wire fetch_owned')
    tb=tb.replace('.retire_commit(retire)', '.retire_commit(done1379)').replace('.discard,.retire,','.discard,.retire(done1379),')
    tb=tb.replace('if(retire && !drain_ok)','if(done1379 && !drain_ok)').replace('1375+j','1378+j').replace('1375+i','1378+i')
    tb=tb.replace('started[j]!=1+dropped[j]','started[j]!=2')
    tb=tb[:tb.index('     // At 3046')]+'''     if(dropped[0]!=1 || dropped[1]!=0 || dropped[2]!=1)$fatal(1,"drops");
   end
   $display("PASS tail1379 retained, dirty and re-enable");
   $finish;
 end
endmodule
'''
    tb=tb.replace('       tick();','''       if(stamp==first_store+439999)begin
         if(!lease_vec[1])$fatal(1,"no tail");
         for(integer j=0;j<4096;j++)if(path[1].now.shadow.shadow[j]!==8'hcc)$fatal(1,"torn");
       end
       tick();''')
    old=(RTL/TREE/'nes_chr_snapshot.sv').read_text()
    tb=old.replace('module nes_mixed_snapshot1067','module prior1378')+'\n'+tb
    spi.run(case,src,'burst1377',tb,'nes_chr_snapshot nes_capture_lease201',pins=RTL/'bursts.hex',OUT=root)
    print('PASS tail',flush=True)
