# SPDX-License-Identifier: MIT
"""Exercise the LAG 1a save in two independent paths.

The Mesen route walks to the ladder and back. The native RTL probe holds
Right from the saved scene for seven consecutive frames (including wall
contact and moving NPCs). A separate three-frame RTL run starts from an
NMI state taken from Mesen after returning to the complex room. Run seed,
then rtl and return under Starter FLOAT, then compare. Intermediate
Mesen frames are not clocked through the RTL.
"""
from pathlib import Path
from unittest.mock import patch
import hashlib
import struct
import shutil
import sys
import test_cart1446 as restore
import test_cart1445 as retro
import scene_cart1445 as scene
from prepare_lag1447 import OUT as PREV, DEST

ROOT=PREV.parent/'nes-window1449/ladder'
COUNT=7
RETURN_COUNT=3
ROUTE='u125,l16,u40,l145,n125,d30,n110,r92,n50'


def rtl(reentry=False):
    root=ROOT/'return' if reentry else ROOT
    count=RETURN_COUNT if reentry else COUNT
    seq,seed=restore.slot('lag','a')
    assert seq==3
    if reentry:
        seed=(root/'return.bin').read_bytes()
        assert len(seed)==22280
    base=root/'run'
    shutil.copytree(DEST,base/'lag',dirs_exist_ok=True)
    original=restore.play.run
    def dispatch(k,**opts):
        adapt=opts['adapt']
        def run(tb):
            tb=adapt(tb).replace('reg tracking=0;','').replace(" wire [7:0] buttons=8'h80;", """ reg tracking=0;
 integer nf1449=0;
 wire [7:0] buttons=8'h80;
 integer out1449;
 initial out1449=$fopen("writes.txt","w");
 always @(posedge clk) if(tracking && pw && pa[21:13]==9'h100)
   $fdisplay(out1449,"%d %h %h %h",nf1449,core.scanline,pa[12:0],pd);""")
            assert 'integer nf1449=0;' in tb
            tb=tb.replace('recording=0;complete=1;$fclose(pins_fd);',f"""recording=0; delayed_ce=0; nf1449=nf1449+1;
       $display("FRAME %0d",nf1449); $fflush();
       if(nf1449=={count})begin complete=1;$fclose(pins_fd);$fclose(out1449);end""")
            tb=tb.replace('delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
            return tb.replace('repeat(5200000)','repeat(10000000)')
        return original(k,**dict(opts,pins_only=True,buttons=128,adapt=run,extra_output='writes.txt'))
    with patch.object(scene,'working',lambda _:base),patch.object(scene,'snapshot',lambda _:seed),patch.object(restore.play,'run',dispatch):
        scene.scene('lag','play')
    split(seed,root,count)


def split(seed,root,count):
    base=root/'run'
    n=0
    rows=[]
    payload=bytearray(seed)
    for line in (base/'lag-pins.txt').read_bytes().splitlines(keepends=True):
        rows.append(line)
        if line.split()[2]==b'0ea':
            assert len(rows)==77151 and rows[0].split()[2:4]==[b'007',b'101']
            dest=root/'captures'/f'lag{n:02d}'
            shutil.copytree(DEST,dest/'lag',dirs_exist_ok=True)
            (dest/'lag-pins.txt').write_bytes(b''.join(rows))
            for w in (base/'lag-writes.txt').read_bytes().splitlines():
                index,y,addr,val=w.split()
                if int(index)!=n:continue
                assert not 8<=int(y,16)<232
                payload[1800+int(addr,16)]=int(val,16)
            (dest/'lag-gameplay.bin').write_bytes(payload)
            with patch.object(retro,'folder',lambda _:dest):retro.display('lag')
            print('PASS',dest.name,flush=True)
            n+=1
            rows=[]
    assert n==count and not rows


def story():
    init=Path(__file__).with_name('survey_slot_cart1426.lua').read_text()
    init=init.replace('11024','12040').replace('8976','9992').replace('13072','14088')
    init=init.replace('{m.nesSpriteRam,520,256}', '{m.nesSpriteRam,520,256},{m.nesChrRam,1800,8192}')
    # Restore on the first VBlank to avoid importing a pending host APU IRQ.
    init=init.replace('preroll==30','preroll==1').replace('preroll>=32','preroll>=3')
    init=init[:init.index(' local regs=')]+"""
 put(0x8000,bits(33,0,63));put(0x8010,bits(33,6,63));put(0x9000,bits(33,12,63))
 for i=0,7 do put(0xa000+(i//2)*4096+(i%2)*16,bits(34,i*8,7)) end
 put(0xe000,bits(33,47,3)+bits(33,49,1)*128+bits(33,50,1)*64)
 put(0xe010,bits(33,18,255));put(0xf000,bits(33,43,7));put(0x4015,0);put(0x4017,64)
"""+init[init.index(' put(0x4017'):]
    init=init[:init.index(" s['mapper.irqCounter']")]+init[init.index(' local pc='):]
    # Native checkpoint resumes at EA09 (ADC $f3), not the previous LDA.
    init=init.replace('65535)-2','65535)').replace(
        'assert(emu.read(pc,m.nesMemory)==bits(1,16,255))',"""assert(pc==0xea09 and emu.read(pc,m.nesMemory)==0x65)
 s['apu.frameCounter.inhibitIRQ']=true
 s['apu.frameCounter.irqFlag']=false
 s['apu.frameCounter.newValue']=64""")
    return init.replace('return bits(1,16,255)','return 0x65')


def images(raw):
    while raw:
        tag,index,length_bytes,rest=raw.split(b' ',3)
        assert tag==b'PICTURE'
        block,raw=rest[:int(length_bytes)],rest[int(length_bytes):]
        assert len(block)==int(length_bytes) and block.startswith(b'\x89PNG')
        yield int(index),block


def path(directions):
    import probe_surom1085 as ref
    ref.ROOT=ROOT
    d=ROOT/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    length=0
    inputs=[]
    actions=dict(r='right',l='left',u='up',d='down',s='start',a='a',b='b')
    for stage in directions.split(','):
        count=int(stage[1:])
        if stage[0]!='n':
            inputs.append('if frame>='+str(length)+' and frame<'+str(length+count)+' then btn.'+actions[stage[0]]+'=true end')
        length+=count
    control="""local out=assert(io.open(@OUT@,"wb"))
"""+story()+"""
local frame=0
emu.addEventCallback(function()
 if not restored then return end
 local btn={}
 """+'\n '.join(inputs)+"""
 emu.setInput(btn,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame==1 or frame%15==0 or frame==@LAST@ then
   local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==@LAST@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'lag.lua').write_text(control)
    _,data=restore.slot('lag','a')
    raw=ref.run_script('route',restore.rom('lag'),'lag',ROOT,disable_db=True,HEX=data.hex(),LAST=length)
    assert not raw.startswith(b'FAIL'),raw[:150]
    shots={}
    for num,block in images(raw):
        shots[num]=hashlib.sha256(block).hexdigest()
        (ROOT/(str(num)+'.png')).write_bytes(block)
    if directions==ROUTE:
        # With the project Mesen build, these previews show the west ladder,
        # small blue room, return to the starting room, and horizontal movement.
        expected={315:'4cae35fdcee0',450:'926b22b6c06e',555:'242da0d237cf',
                  615:'e14b467c065d',690:'57c22abff5db'}
        for index,marker in expected.items():
            assert shots[index].startswith(marker),(index,shots[index])
    print('Mesen',directions,length)


def reentry_seed():
    import probe_surom1085 as ref
    ref.ROOT=ROOT
    folder=ROOT/'tests/nes-functional'
    base=(Path(__file__).resolve().parents[1]/'tests/nes-functional/play1102.lua').read_text()
    control=(folder/'lag.lua').read_text()
    control=control[:control.index('emu.addEventCallback(function()',control.index('emu.eventType.inputPolled)'))]+"""
local ctrl,mask,sel,mir,ram,latch,irq,bank=0,0,0,0,0,0,0,0
local regs={0,0,0,0,0,0,0,0}
local shots={}
local history={}
emu.addMemoryCallback(function(a,v)
 if a<0x4000 then
   if a%8==0 then ctrl=v elseif a%8==1 then mask=v end
 elseif a>=0x8000 then history[a]=v end
end,emu.callbackType.write,0x2000,0xffff)
"""+base[base.index('local function dump(kind,n)'):]
    control=control.replace('frame=frame+1','if not restored then return end; frame=frame+1').replace('@FRAME@','615').replace('@BLANK_NMI@','false')
    control=control.replace('out:write(png,table.concat(shots))','out:write(string.rep(string.char(0),1024))\n out:write("HISTORY")\n for a,v in pairs(history) do out:write(string.pack("<I2I2B",frame,a,v)) end\n out:write(png)')
    (folder/'return.lua').write_text(control)
    raw=ref.run_script('return',restore.rom('lag'),'return',ROOT,disable_db=True,HEX=restore.slot('lag','a')[1].hex())
    state,rest=raw.rsplit(b'HISTORY',1)
    events,png=rest.split(b'\x89PNG',1)
    assert state.startswith(b'615 ')
    cap=ROOT/'return/ref/lag7800'
    cap.mkdir(parents=True,exist_ok=True)
    (cap/'state').write_bytes(state)
    (cap/'events').write_bytes(events)
    (ROOT/'return-nmi.png').write_bytes(b'\x89PNG'+png)
    assert all(f==615 for f,a,v in struct.iter_unpack('<HHB',events))
    with patch.object(scene,'working',lambda _:ROOT/'return'),patch.object(scene,'OUT',ROOT/'return'):
        body=scene.snapshot('lag')
    (ROOT/'return/return.bin').write_bytes(body)


def compare():
    """Test whether a shared indexed-to-RGB palette explains all visible pixels."""
    from PIL import Image
    from io import BytesIO
    import probe_surom1085 as ref
    import json
    ref.ROOT=ROOT
    folder=ROOT/'tests/nes-functional'
    lua=(folder/'lag.lua').read_text()
    report={}
    # The Mesen callback reports the completed video frame and the native
    # collector starts after restoring CPU/PPU state. On these captures the
    # first complete pairs are frames 3 and 617, respectively.
    palette={}
    for key,top,first,count in [('wall',ROOT,3,COUNT),('detail',ROOT/'return',617,RETURN_COUNT)]:
        control=lua.replace('frame%15==0',f'(frame>={first} and frame<{first+count})')
        if key=='wall':
            control=control.replace('btn.up=true','btn.right=true')
        (folder/(key+'.lua')).write_text(control)
        blob=ref.run_script(key,restore.rom('lag'),key,ROOT,disable_db=True,
                            HEX=restore.slot('lag','a')[1].hex(),LAST=first+count)
        shots=dict(images(blob))
        rows=[]
        for i in range(count):
            cap=top/'captures'/f'lag{i:02d}'
            data=(cap/'lag-pins.txt').read_bytes()
            pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,data.splitlines())
                         if 8<=int(y,16)<232 and 2<=int(x,16)<258)
            image=Image.open(BytesIO(shots[first+i])).convert('RGB')
            assert image.size==(256,240) and len(pixels)==256*224
            rgb=image.tobytes()[8*768:232*768]
            mismatches=0
            for j,c in enumerate(pixels):
                value=rgb[j*3:j*3+3]
                if palette.setdefault(c,value)!=value:mismatches+=1
            rows.append(dict(mesen=first+i,rtl=i,colors=len(set(pixels)),mismatch=mismatches,
                             pixels_sha256=hashlib.sha256(pixels).hexdigest()))
            print(key,i,first+i,mismatches,flush=True)
        report[key]=rows
    (ROOT/'compare.json').write_text(json.dumps(report,indent=2)+'\n')
    assert all(not v['mismatch'] for group in report.values() for v in group)


if __name__=='__main__':
    if sys.argv[1]=='rtl':rtl()
    elif sys.argv[1]=='return':
        rtl(True)
    elif sys.argv[1]=='seed':
        path(ROUTE)
        reentry_seed()
    elif sys.argv[1]=='route':path(sys.argv[2] if len(sys.argv)>2 else ROUTE)
    elif sys.argv[1]=='compare':compare()
    else:raise SystemExit('expected seed, rtl, return, route or compare')
