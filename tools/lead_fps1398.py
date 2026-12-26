# SPDX-License-Identifier: MIT
"""Test the idle grant before END with a live display and late reads."""
import json
from prepare_fps1397 import PRIOR,RTL,TREE,REPO
from test_fps1372 import spi

def check(root):
    stores=[q for q in json.loads((root.parent.parent/'nes-window1390/capture/writes.json').read_bytes()) if q[0]==1860]
    assert [q[1] for q in stores]==list(range(1248,1280)) and all(80000<q[3]<89342 for q in stores)
    for label,src in [('before',PRIOR/TREE),('after',RTL/TREE)]:
        live=(src/'nes_live_joint.sv').read_text()
        logic=live.split('// receipt1386 begin')[1].split('// receipt1386 end')[0]
        frame=(src/'nes_native_frame201.sv').read_text()
        code=(REPO/'tools/repair_fps1387.sv').read_text().split(' initial begin')[0].replace('// INSERT_RECEIPT',logic)
        code=code.replace('bit clk,reset','bit drained; bit clk,reset')
        if label=='after':
            assert '.idle1397(reader_drained204)' in live
            code=code.replace('.mx_192(','.idle1397(drained),.mx_192(')
        code+="""
 bit hold_core,active,fetch_owned,owned,release_frame,initialized=1;
 bit [8:0] scanline,cycle;
 bit [7:0] native_display_mask=8'h1e;
 wire tap_ce=1;
 wire [8:0] dot=cycle;
 STREAM
 wire ppu_ce=tap_ce && GATE;
 wire eligible=FRAME;
 wire observed=BEGIN_EXPR;
 task automatic old_read;
   read_addr=18'd1248;read_gen=display_gen;read_req=1;tick();read_req=0;
   if(!response || data!==(8'hac^8'he0) || error || dut.reply_gen!=display_gen)$fatal(1,"old reader");
   tick();
 endtask
 initial begin
   for(int phase=0;phase<2;phase++)for(int c=0;c<5;c++)begin
     for(int j=0;j<4096;j++)mem[j]=j[7:0]^8'hac;
     reset=1;changed=0;start=0;retire=0;discard=0;collecting=0;drained=0;cycle=0;
     repeat(3)tick();reset=0;#0;await_ready(4097);admit();
     if(c==1)begin
       STORES
     end
     old_read();
     drained=c!=2;
     scanline=7;cycle=256;#0;if(observed)$fatal(1,"early dot");
     tick();cycle=257;changed=c==3;#0;
     if(observed!==(NEW && (c==0 || c==4)))$fatal(1,"gate %d",c);
     start=observed;tick();cycle=258;changed=0;
     if(start)begin start=0;live_gen++;collecting=1;end
     if(c==4)begin put(1248);if(NEW && !conflict)$fatal(1,"unreported write");end
     old_read();
     repeat(phase?8192:512)tick();drained=1;retire=1;tick();retire=0;tick();
     if(NEW && c==0)begin
       if(!dut.held || conflict || dut.owner!=live_gen)$fatal(1,"stale END");
     end else if(NEW && c==4)begin
       collecting=0;discard=1;tick();discard=0;
       repeat(4105)tick();admit();
     end else begin
       repeat(4105)tick();cycle=257;#0;
       if(!observed)$fatal(1,"retry");
       admit();
     end
     $display("PASS lead1398 phase=%d test=%d",phase,c);
   end
   $finish;
 end
endmodule
"""
        # Actual recorded values and addresses, accelerated strobe intervals.
        # Reproduce two full updates followed by a clean opportunity.
        raw=json.loads((root.parent.parent/'nes-window1390/capture/writes.json').read_bytes())
        code=code.replace("bit drained;", "integer scene; bit [7:0] image[0:8191]; bit drained;")
        code=code.replace("for(int phase=0;", """$readmemh("pins.txt",image);
   for(scene=0;scene<2;scene++)
   for(int phase=0;""")
        code=code.replace("await_ready(4097);admit();","""await_ready(4097);
     for(int q=0;q<4096;q++)begin
       store_addr=q;store_data=image[4096*scene+q];changed=1;tick();changed=0;tick();
     end
     admit();
     if (clean_pages!==0)$fatal(1,"full dirty missing");
     for(int q=0;q<4096;q++)begin
       read_addr=q;read_gen=display_gen;read_req=1;tick();read_req=0;
       if(!response || data!==image[4096*scene+q] || error)$fatal(1,"shadow mismatch");
       tick();
     end""").replace("(8'hac^8'he0)","image[4096*scene+1248]")
        code=code.replace("start=0;live_gen++;collecting=1;end","start=0;live_gen++;collecting=1;if(clean_pages!==255)$fatal(1,\"duplicate dirty\");end")
        images=[]
        for first in [846,1580]:
            block=[q for q in raw if first<=q[0]<=first+2]
            assert [q[1] for q in block]==list(range(4096))
            images.extend(q[2] for q in block)
        pin=root/'updates.hex'
        pin.write_text(''.join('%02x\n'%v for v in images))
        lines=''.join(f"store_addr={a};store_data={v};changed=1;tick();changed=0;tick();\n" for _,a,v,_,_ in stores)
        code=code.replace('STORES',lines).replace('NEW',str(int(label=='after')))
        code=code.replace('STREAM',live[live.index(' reg seen1377'):live.index('nes_native_capture201 native_frame')])
        code=code.replace('GATE;',live.split('.ppu_ce(tap_ce && ')[1].split('),.rom_fault')[0]+';')
        code=code.replace('FRAME;',frame.split('wire start=')[1].split(';')[0]+';')
        code=code.replace('BEGIN_EXPR;',frame.split('assign capture_begin=')[1].split(';')[0].replace('start','eligible')+';')
        spi.run('lead-'+label,src,'repair1387',code,'nes_chr_snapshot',OUT=root,pins=pin)
