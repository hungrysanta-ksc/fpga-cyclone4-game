# SPDX-License-Identifier: MIT
"""Restore the local Korean Tenchi 2 (MMC5) slot and trace a field encounter.

Run from the repository root with tools/battle1450.py and the following arguments
in order: route 610, isolate, report, scene 600, check, prepare. Run the included
battle1450.ps1 via the project FLOAT wrapper, then use compare shared.
Only derived measurements belong in the repository. The slot, game, pictures,
event logs and derived checkpoints remain in the local probe directory.
The fixed image implements the observed descending four-page CHR swaps only.
"""
from pathlib import Path
from zlib import crc32
from struct import unpack,pack_into
from collections import Counter
import re,sys,shutil
import probe_surom1085 as ref
from prepare_fps1435 import OUT as OLD, RTL, TREE

ROOT=OLD.parent/'nes-window1450/battle'
DL=Path.home()/'Downloads'
ROM=DL/'test/Tenchi o Kurau 2 - Shokatsu Koumei Den (K).nes'
CRC=0xf0bb7202
def slot():
    raw=(DL/'f0bb7202-100000-1b-Tenchi o K.nsv').read_bytes()
    s=raw[36:]
    assert len(s)==22280 and unpack('<9I',raw[:36])==(0x5353454e,1,CRC,0x100000,1,22280,4,crc32(s),crc32(raw[:32]))
    assert crc32(ROM.read_bytes())==CRC and s[8:11]==bytes.fromhex('b9c2b5')
    return s

def story():
    init=Path(__file__).with_name('survey_slot_cart1426.lua').read_text()
    init=init.replace('11024','12040').replace('8976','9992').replace('13072','14088').replace('{m.nesInternalRam','{m.nesChrRam,1800,8192},{m.nesInternalRam')
    init=init[:init.index(' local regs=')]+""" put(0x5100,bits(33,0,3));put(0x5101,3);put(0x5102,bits(33,2,3));put(0x5103,bits(33,4,3))
 put(0x5104,2)
 for i=0,1023 do put(0x5c00+i,data:byte(777+i)) end
 put(0x5104,bits(33,6,3));put(0x5105,bits(33,8,255));put(0x5113,0)
 for i=0,3 do put(0x5114+i,bits(33,16+i*8,255)) end
 for i=0,7 do put(0x5120+i,i) end
 put(0x5203,0);put(0x5204,0)
"""+init[init.index(' put(0x4017'):]
    init=re.sub(r" s\['mapper.*\n",'',init).replace('assert(elapsed<=24)','assert(elapsed<=1200)').replace('preroll==30','preroll==25')
    init=init.replace('local function put(a,v) emu.write(a,v,m.nesMemory) end',"""
local history,exram={},{}
local function watch(a,v)
 if a>=0x5c00 then exram[a-0x5c00]=v end
 history[#history+1]=string.pack('<I2I2B',frame,a,v)
end
local function put(a,v)
 if a>=0x5100 and a<=0x5fff then watch(a,v) end
 emu.write(a,v,m.nesMemory)
end
emu.addMemoryCallback(function(a,v) if active1450 then watch(a,v) end end,emu.callbackType.write,0x5000,0x5fff)
""").replace('restored=true','restored=true;active1450=true')
    return init

def route(number=900,scene=False,mask=""):
    target=ROOT/mask
    target.mkdir(parents=True,exist_ok=True)
    ref.ROOT=ROOT
    d=ROOT/'tests/nes-functional'
    d.mkdir(parents=True,exist_ok=True)
    base=Path('tests/nes-functional/play1102.lua').read_text()
    script=base[:base.index(' local dq=')]+"""
 local t=frame%240
 emu.setInput({right=t<60,down=t>=60 and t<120,left=t>=120 and t<180,up=t>=180},0)
end,emu.eventType.inputPolled)
"""+story()
    if scene:
        script+=base[base.index('local function dump(kind,n)'):]
        script=script.replace('frame=frame+1','if not restored then return end;frame=frame+1')
        script=script.replace('out:write(png,table.concat(shots))',"""for i=0,1023 do out:write(string.char(exram[i] or 0)) end
 out:write('HISTORY',table.concat(history),png)""")
    else:
        script+="""
local function reg(a,v)
 if not restored then return end
 if a>=0x2000 and a<0x4000 and (a%8==4 or a%8==7) then return end
 local s=emu.getState()
 out:write(string.format('%d %d %d %04x %02x %04x\\n',frame,s['ppu.scanline'],s['ppu.cycle'],a,v,s['cpu.pc']))
end
emu.addMemoryCallback(reg,emu.callbackType.write,0x2000,0x2007)
emu.addMemoryCallback(reg,emu.callbackType.write,0x4000,0x4017)
emu.addMemoryCallback(reg,emu.callbackType.write,0x5000,0x5206)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame==1 or frame%15==0 or (frame>=598 and frame<=605) then
  local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==@FRAME@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    if mask:
        assert not scene and mask in ('noirq','linear','stock')
        script+="""
emu.addMemoryCallback(function(a,v)
 if a==0x5204 and @NOIRQ@ then return 0 end
 if a>=0x5124 and a<=0x5127 and @LINEAR@ then return a-0x5120 end
end,emu.callbackType.write,0x5124,0x5204)
""".replace('@NOIRQ@',str(mask!='linear').lower()).replace('@LINEAR@',str(mask!='noirq').lower())
    lua='battle'+mask
    (d/(lua+'.lua')).write_text(script)
    raw=ref.run_script('battle'+str(number),ROM,lua,target,disable_db=True,HEX=slot().hex(),FRAME=number,SU='false',HKROM='false',BLANK_NMI='false')
    assert not raw.startswith(b'FAIL'),raw[:80]
    if scene:
        state,h=raw.split(b'HISTORY')
        events,png=h.split(b'\x89PNG',1)
        (ROOT/'dqk.trace').write_bytes(state+b'\x89PNG'+png)
        (ROOT/'events').write_bytes(events)
        (ROOT/f'nmi{number}.png').write_bytes(b'\x89PNG'+png)
        print(state[:80],len(state),len(events))
        return
    entries=raw.split(b'PICTURE ')
    text=entries.pop(0)
    for v in entries:
        i,n,data=v.split(b' ',2)
        (target/(i.decode()+'.png')).write_bytes(data[:int(n)])
        text+=data[int(n):]
    (target/'events.txt').write_bytes(text)
    print(Counter(v.split()[3] for v in text.decode().splitlines() if v.split()[3]>='5000'))

def prepare():
    # M5U still uses 8 KiB of CHR RAM and a single work-RAM page. The last write
    # of a descending 4 KiB bank transfer selects the upper half. Do not
    # honor lone $5127=0 writes in 8 KiB mode. Old saves stay linear.
    target=ROOT/'shared'/TREE
    shutil.copytree(RTL/TREE,target,dirs_exist_ok=True)
    def change(file,edits):
        path=target/file
        data=path.read_bytes()
        for src,dst in edits:
            assert data.count(src.encode())==1,src
            data=data.replace(src.encode(),dst.encode())
        path.write_bytes(data)
    change('rtl/nes.v',[('cart_top multi_mapper (','cart_top multi_mapper (.line(scanline_ppu),.dot(ppu_cycle),.render(ppu_ce && |native_display_mask[4:3]),')])
    change('cart_nrom.sv',[
       ('module cart_top(', 'module cart_top(input [8:0] line,dot,input render,'),
       ('nes_exrom1056 cartridge(','''wire mirror_hi;
nes_exrom1056 cartridge(.line(line),.dot(dot),.rd(prg_read),.irq(irq),.render(render),.mirror_hi(mirror_hi),'''),
       ("assign chr={5'd0,chr_ain_orig[12:0]};","assign chr={5'd0,chr_ain_orig[12] && !mirror_hi,chr_ain_orig[11:0]};"),
       ("assign prediction={5'd0,game148_hint_logic[12:0]};","assign prediction={5'd0,game148_hint_logic[12] && !mirror_hi,game148_hint_logic[11:0]};"),
       ("assign irq=0;",""),
       ('input wire clk,reset,ce,wr,','input wire [8:0] line,dot,input wire render,rd,output wire irq,output reg mirror_hi,input wire clk,reset,ce,wr,'),
       ("wire [63:0] regs={16'd0,bank7", """// Keep the original 48 bits intact. The old reserved field was zero.
 reg pending,enabled;
 reg [7:0] compare_line;
 assign irq=enabled && pending;
 always @(posedge clk)begin
   if(reset)begin compare_line<=0;pending<=0;enabled<=0;mirror_hi<=0;end
   else if(state_write){mirror_hi,pending,enabled,compare_line}<=state_word[58:48];
   else begin
     if(render && dot==3 && line<240 && line[7:0]==compare_line && |compare_line)pending<=1;
     if(ce && rd && cpu==16'h5204)pending<=0;
     if(ce && wr && cpu==16'h5204)enabled<=data[7];
     if(ce && wr && cpu==16'h5203)compare_line<=data;
     if(ce && wr && cpu==16'h5124)mirror_hi<=!data[2];
   end
 end
 wire [63:0] regs={5'd0,mirror_hi,pending,enabled,compare_line,bank7"""),
       ("cpu==16'h5204 ? 8'd0","cpu==16'h5204 ? {pending,line<240,6'd0}")])
    print(target)

def native():
    import struct
    from test_cart1102 import seed
    state=seed('dqk',OUT=ROOT)
    state[20]&=~8
    v={a:d for _,a,d in struct.iter_unpack('<HHB',(ROOT/'events').read_bytes())}
    regs=sum((v.get(a+0x5100,0)&mask)<<offset for a,offset,mask in
         [(0,0,3),(2,2,3),(3,4,3),(4,6,3),(5,8,255),(20,16,255),(21,24,255),(22,32,255),(23,40,255),(259,48,255)])
    assert all(v[0x5120+i]==i for i in range(8)) and v[0x5204]==0
    pack_into('<Q',state,264,regs)
    assert len(state)==22280
    return state

def rtl():
    import test_boards1338 as games
    for source in (sys.argv[2:] or ['shared']):
        root=ROOT/source
        if source=='base':shutil.copytree(RTL/TREE,root/TREE,dirs_exist_ok=True)
        state=native()
        # The battlefield checkpoint uses the exact original slot mapper word.
        original=slot()[264:272]
        assert state[264:270]==original[:6] and original[6:]==bytes(2)
        state[264:272]=original
        def adapt(tb):
            for unit in ('nes_probe core(', 'nes_rom_early service('):
                tb=games.change(tb,unit,unit+".mu_small(1'b0),")
            return games.change(tb,"reg tracking=0;", """reg tracking=0;
 integer out1450;
 initial out1450=$fopen("events.txt","w");
 always @(posedge clk) if(tracking && core.core.cart_ce && core.core.prg_write &&
    ((core.core.prg_addr>=16'h4000 && core.core.prg_addr<=16'h4017) ||
     (core.core.prg_addr>=16'h5000 && core.core.prg_addr<=16'h5206) ||
      core.core.prg_addr==16'h2000 || core.core.prg_addr==16'h2001))
    $fdisplay(out1450,"%0d %0d %04x %02x",core.scanline, core.core.ppu_cycle, core.core.prg_addr, core.core.prg_din);""")
        print(source, 'capture', state[264:272].hex(),flush=True)
        games.run('dqk',OUT=root,GAMES={'dqk':(TREE,CRC)},CARTS={TREE:games.CARTS['m5']},
              seed=lambda _:state,rom=lambda _:ROM,buttons=0x40,adapt=adapt,
              record_trace=True,pins_only=True,extra_output='events.txt')
        print(source,'replay', flush=True)
        games.replay('dqk',root/TREE,root)

def check():
    from play_boards1338 import rom
    ref.ROOT=ROOT
    d=ROOT/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    (d/'regs.lua').write_text("""
local out=assert(io.open(@OUT@,"wb"))
local f=0
emu.addMemoryCallback(function(a,v)
 out:write(string.format('%04x %02x %d\\n',a,v,f))
end,emu.callbackType.write,0x5120,0x5204)
emu.addMemoryCallback(function(a,v)
 out:write(string.format('r%04x %02x %d\\n',a,v,f))
end,emu.callbackType.read,0x5204,0x5204)
emu.addEventCallback(function()
 f=f+1
 if f==1500 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
emu.addEventCallback(function()
 emu.setInput({start=f%50<2,A=f%12<3,right=f%80<40},0)
end,emu.eventType.inputPolled)
""")
    for k,p in [('dqk',DL/'test/Dragon Quest IV (K1.2).nes'),('dq3',rom('dq3')),('encounter',ROM)]:
        raw=ref.run_script('mapcheck-'+k,p,'regs',ROOT,disable_db=True)
        hits=Counter(tuple(r.split()[:2]) for r in raw.decode().splitlines())
        if k in ('dqk','dq3'):
            assert ('5127','00') in hits
            assert all(a!='5124' and (a!='5204' or int(v,16)<128) for a,v in hits)
        else:
            assert ('5124','04') in hits
        print(k,p.name,hits.most_common(16),flush=True)

def compare():
    from PIL import Image
    import json
    report={}
    samples={n:Image.open(ROOT/f'{n}.png').convert('RGB').tobytes()[8*768:232*768] for n in range(598,606)}
    for source in (sys.argv[2:] or ['shared']):
        root=ROOT/source
        pins=(root/'dqk-pins.txt').read_bytes().splitlines()
        pix=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pix)==256*224
        def match(rgb):
            hist={}
            for j,c in enumerate(pix):hist.setdefault(c,Counter())[rgb[3*j:3*j+3]]+=1
            palette={k:v.most_common(1)[0][0] for k,v in hist.items()}
            mismatches=Counter(j//256+8 for j,c in enumerate(pix) if palette[c]!=rgb[3*j:3*j+3])
            return dict(mismatch=sum(mismatches.values()),lines=len(mismatches),first=min(mismatches,default=None),last=max(mismatches,default=None))
        results={n:match(rgb) for n,rgb in samples.items()}
        events=(root/'dqk-events.txt').read_text().splitlines()
        writes=[line.split() for line in events]
        audio=[(a,d) for y,x,a,d in writes if 0x4000<=int(a,16)<=0x4015 and a!='4014']
        ref=[(a,d) for f,y,x,a,d,pc in map(str.split,(ROOT/'events.txt').read_text().splitlines()) if f=='600' and 0x4000<=int(a,16)<=0x4015 and a!='4014']
        report[source]=dict(reference_frame=601,visual=results,apu_writes=len(audio),apu_matched=audio==ref,irq_off=[int(y) for y,x,a,d in writes if a=='5204' and d=='00'])
        if source=='shared':
            assert results[601]['mismatch']==0 and report[source]['irq_off']==[138]
            timing=[(int(y),int(x),a,d) for y,x,a,d in writes]
            control=[(int(y),int(x),a,d) for f,y,x,a,d,pc in map(str.split,(ROOT/'events.txt').read_text().splitlines())
                     if f=='600' and (a in ('2000','2001') or '4000'<=a<='4017' or '5000'<=a<='5206')]
            report[source]['timing_matched']=timing==control
            assert audio==ref and len(audio)==10 and timing==control
            replay=(root/'replay-1338-dqk-vsim.log').read_text(errors='replace')
            assert 'PASS replay normal=224 blank=0 raw=0 clip=0 valid=1' in replay
        print(source,report[source],flush=True)
    (ROOT/'compare.json').write_text(json.dumps(report,indent=2))

def report():
    from PIL import Image
    import json
    checks={}
    for mask in ('stock','linear','noirq',''):
        path=ROOT/mask
        events=[s.split() for s in (path/'events.txt').read_text().splitlines()]
        irq={f for f,y,x,a,d,pc in events if int(f)>=386 and a=='5204' and int(y)==138}
        audio=[f for f,y,x,a,d,pc in events if int(f)>=386 and 0x4000<=int(a,16)<=0x4015 and a!='4014']
        def difference(n):
            a=Image.open(ROOT/f'{n}.png').convert('RGB').tobytes()
            b=Image.open(path/f'{n}.png').convert('RGB').tobytes()
            return [sum(a[i:i+3]!=b[i:i+3] for i in range(top*768,bot*768,3)) for top,bot in [(8,139),(139,232)]]
        checks[mask or 'native']=dict(irq_frames=len(irq),audio_frames=len(set(audio)),writes=len(audio),diff_pixels_601=difference(601),diff_pixels_450=difference(450))
    assert checks['native']['irq_frames']==checks['native']['audio_frames']==224
    assert checks['linear']['writes']==checks['native']['writes']
    assert checks['linear']['diff_pixels_601'][1]==0 and checks['linear']['diff_pixels_601'][0]>0
    assert checks['stock']['writes']==checks['noirq']['writes']==0
    assert checks['stock']['diff_pixels_601'][1]>0
    print(checks)
    (ROOT/'isolated.json').write_text(json.dumps(checks,indent=2))

if __name__=='__main__':
    if sys.argv[1]=='check':check()
    if sys.argv[1]=='compare':compare()
    if sys.argv[1]=='route':route(int(sys.argv[2]))
    if sys.argv[1]=='isolate':
        for case in ('stock','linear','noirq'):route(610,mask=case)
    if sys.argv[1]=='report':report()
    if sys.argv[1]=='scene':route(int(sys.argv[2]),True)
    if sys.argv[1]=='rtl':rtl()
    if sys.argv[1]=='prepare':prepare();print(native()[264:272].hex())
