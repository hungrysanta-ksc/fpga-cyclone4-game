# SPDX-License-Identifier: MIT
"""Replay actual CHR store dots on both sides of the screen-off END.
The read completion instant is swept, not a pin trace."""
from prepare_fps1394 import OUT,TREE,REPO
from test_fps1372 import spi
import json
LAST=OUT.parent/'nes-window1390'

def test(root,prior=False):
    from prepare_fps1394 import RTL
    src=(RTL if prior else root)/TREE
    live=(src/'nes_live_joint.sv').read_text()
    frame=(src/'nes_native_frame201.sv').read_text()
    receipt=live.split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
    code=(REPO/'tools/repair_fps1387.sv').read_text().split(' initial begin')[0].replace('// INSERT_RECEIPT',receipt)
    events=json.loads((LAST/'capture/writes.json').read_bytes())
    masks=json.loads((LAST/'capture/mask.json').read_bytes())
    data=root/'burst.hex'
    lines=[]
    for n in (846,1580,1828,2316,3044):
        stores=[q for q in events if n<=q[0]<=n+2 and q[1]>=0]
        assert [q[1] for q in stores]==list(range(4096))
        assert all(m&24==0 for f,a,v,d,m in stores)
        assert not any(m&24 for f,_,v,d,m in masks if n<f<=n+2 and (f==n+1 or d<232*341))
        for f,a,v,d,m in stores:lines.append(f'{(f-n)*89342+d:06x}{v:02x}')
    data.write_text('\n'.join(lines)+'\n')
    code+="""
 bit tap_ce,hold_core,active,fetch_owned,owned,release_frame,initialized=1;
 bit [8:0] scanline,cycle;
 bit [7:0] native_display_mask;
 wire [8:0] dot=cycle;
 STREAM
 wire ppu_ce=tap_ce && GATE;
 wire eligible=FRAME;
 wire observed=BEGIN_EXPR;
 bit [31:0] ev[0:20479];
 integer pos,index,off;
 integer release_dot[0:3]='{500,5000,60000,80000};
 initial begin
   $readmemh("FILE",ev);
   for(int j=0;j<5;j++)for(int phase=0;phase<6;phase++)begin
     for(int k=0;k<4096;k++)mem[k]=k[7:0]^8'hac;
     off=j*4096;pos=0;
     reset=1;repeat(3)tick();reset=0;#0;await_ready(4097);
     admit();if(phase!=4)close_reader();
     for(int d=76000;d<=3*89342+2644;d++)begin
       index=d%89342;scanline=index/341;cycle=index%341;
       tap_ce=1;changed=pos<4096 && ev[off+pos][31:8]==d;
       if(changed)begin store_addr=pos;store_data=ev[off+pos][7:0];pos++;end
       if(index==2644)begin
         hold_core=(phase==5 && d/89342==1);
         #0;
         if(observed!==(d/89342==3 || (phase>=4 ? (d/89342==2 && !changed) : d/89342==1)) ||
            uploading1377!==(d/89342==2 && phase<4))
           $fatal(1,"gate %d %d %d %d",j,phase,d,observed);
         start=observed;
       end
       tick();tap_ce=0;changed=0;
       if(start)begin
         start=0;live_gen++;display_gen=live_gen;retire_gen=live_gen;
         for(int k=0;k<4096;k++)if(dut.shadow[k]!==mem[k])$fatal(1,"stale %d",k);
       end
       if((phase<4 && d==2*89342+release_dot[phase%4]) ||
          (phase==4 && d==89342+48000) ||
          (phase>=4 && j!=4 && d==2*89342+80000))begin
          close_reader();tick();
       end else repeat(3)tick();
       if(conflict)$fatal(1,"unexpected conflict");
     end
     if(pos!=4096 || !dut.held)$fatal(1,"missing data");
     put(18);collecting=1;tick();if(!conflict)$fatal(1,"re-enable");
     collecting=0;discard=1;tick();discard=0;
     $display("PASS burst1394 case=%d phase=%d writes=%d",j,phase,pos);
   end
   $finish;
 end
endmodule
"""
    code=code.replace('STREAM',live[live.index(' reg seen1377'):live.index('nes_native_capture201 native_frame')])
    code=code.replace('GATE;',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0]+';')
    code=code.replace('FRAME;',frame.split('wire start=')[1].split(';')[0]+';')
    code=code.replace('BEGIN_EXPR;',frame.split('assign capture_begin=')[1].split(';')[0].replace('start','eligible')+';')
    if prior:
        # Same masked writes and two blocked first-start conditions. The
        # previous board marks the opportunity used even without admission.
        code=code.replace('int phase=0','int phase=4').replace('(d/89342==2 && !changed)',"1'b0")
        code=code.replace('d/89342==2 && phase<4','d/89342==2').replace('phase>=4 && j!=4',"1'b0")
    from tempfile import TemporaryDirectory
    from pathlib import Path
    with TemporaryDirectory() as td:
        stage=Path(td)/data.name
        stage.write_bytes(data.read_bytes())
        code=code.replace('FILE',stage.as_posix())
        spi.run('prior' if prior else 'burst',src,'repair1387',code,'nes_chr_snapshot',OUT=root)
