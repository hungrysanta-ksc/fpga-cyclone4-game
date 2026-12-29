# SPDX-License-Identifier: MIT
"""Check the second Tenchi 2 battle slot with repeated A during text updates.

From the project root run "route 640", "extended" and "scene 162" first.
Run the included PowerShell job using the authorized Questa wrapper.
Then use "compare" and "verify 1450 beta" with the project's ARM libraries.
The IRQ split from the first picture is measured. The second split and
a missing write to the HDMA scroll registers are diagnostic models.
"""
import battle1450 as old
from battle1450 import CRC,DL,ROM,TREE,crc32,unpack,ref
from pathlib import Path
import sys,shutil,collections
ROOT=old.ROOT.parent.parent/'nes-window1451/battle'
BOARD=old.ROOT/'shared'/TREE
def slot():
    raw=(DL/'f0bb7202-100000-1b-Tenchi o K (1).nsv').read_bytes()
    s=raw[36:]
    assert len(s)==22280 and unpack('<9I',raw[:36])==(0x5353454e,1,CRC,0x100000,1,22280,8,crc32(s),crc32(raw[:32]))
    assert crc32(ROM.read_bytes())==CRC and s[8:11]==bytes.fromhex('bac2c9')
    return s

def story():
    # The one-byte advance in this slot points at the CMP operand.
    return old.story().replace('bits(1,0,65535)-2','bits(1,0,65535)-1').replace('put(0x5203,0)','put(0x5203,bits(33,48,255))')

def route(number=640,scene=False,mask=""):
    target=ROOT/mask
    target.mkdir(parents=True,exist_ok=True)
    ref.ROOT=ROOT
    d=ROOT/'tests/nes-functional'
    d.mkdir(parents=True,exist_ok=True)
    base=Path('tests/nes-functional/play1102.lua').read_text()
    script=base[:base.index(' local dq=')]+"""
 emu.setInput({a=frame%12<3},0)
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
 if a>=0x2000 and a<0x4000 and a%8==4 then return end
 local s=emu.getState()
 out:write(string.format('%d %d %d %04x %02x %04x\\n',frame,s['ppu.scanline'],s['ppu.cycle'],a,v,s['cpu.pc']))
end
emu.addMemoryCallback(reg,emu.callbackType.write,0x2000,0x2007)

emu.addMemoryCallback(reg,emu.callbackType.write,0x5000,0x5206)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame<=640 or frame%15==0 then
  local png=emu.takeScreenshot();out:write('PICTURE '..frame..' '..#png..' ',png)
 end
 if frame==@FRAME@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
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
    print(collections.Counter(v.split()[3] for v in text.decode().splitlines() if v.split()[3]>='5000'))


def extended():
    route(3000,mask='extra')
    return check_irq()

def check_irq():
    events=(ROOT/'extra/events.txt').read_text().splitlines()
    armed=[]
    cleared=[]
    disabled=[]
    for f,y,x,a,v,pc in map(str.split,events):
        if a=='2001' and int(f)>=2497 and v!='00':disabled.append((int(f),v))
        if a!='5204':continue
        if v=='8a':armed.append(int(f))
        else:
            assert v=='00' and int(y)==138
            cleared.append(int(f))
    # Mask 06 turns rendering off on encounter exit. The final compare
    # cannot fire during forced blank. It fires on the first unblank.
    assert armed==list(range(1,2498))
    assert cleared==armed[:-1]+[2527]
    assert disabled[:5]==[(2497,'06'),(2507,'06'),(2525,'06'),(2526,'06'),(2527,'1e')]
    print('3000 pictures, 2496 immediate IRQ acknowledgements and 1 after unblank')


def native():
    before=old.ROOT
    try:
        old.ROOT=ROOT
        return old.native()
    finally:
        old.ROOT=before

def rtl():
    import test_boards1338 as games
    root=ROOT/'live'
    shutil.copytree(BOARD,root/TREE,dirs_exist_ok=True)
    state=native()
    def adapt(tb):
        for unit in ('nes_probe core(', 'nes_rom_early service('):
            tb=games.change(tb,unit,unit+".mu_small(1'b0),")
        return games.change(tb,"reg tracking=0;", """reg tracking=0;
 integer out1451;
 initial out1451=$fopen("events.txt","w");
 always @(posedge clk) if(tracking)begin
   if(pw && pa[21:13]==9'h100)$fdisplay(out1451,"C %0d %0d %h %h",core.scanline,core.cycle,pa[12:0],pd);
   if(core.core.cart_ce && core.core.prg_write &&
    ((core.core.prg_addr>=16'h5000 && core.core.prg_addr<=16'h5206) ||
     (core.core.prg_addr>=16'h2000 && core.core.prg_addr<=16'h2007 && core.core.prg_addr!=16'h2004)))
    $fdisplay(out1451,"W %0d %0d %04x %02x",core.scanline, core.core.ppu_cycle, core.core.prg_addr, core.core.prg_din);
 end""")
    print('capture', state[264:272].hex(), flush=True)
    games.run('dqk',OUT=root,GAMES={'dqk':(TREE,CRC)},CARTS={TREE:games.CARTS['m5']},
              seed=lambda _:state,rom=lambda _:ROM,buttons=0,adapt=adapt,
              record_trace=True,pins_only=True,extra_output='events.txt')
    print('replay',flush=True)
    games.replay('dqk',root/TREE,root)


def compare():
    from PIL import Image
    root=ROOT/'live'
    lines=[s.split() for s in (root/'dqk-events.txt').read_text().splitlines()]
    ref=[(y,d,a,v) for f,y,d,a,v,pc in map(str.split,(ROOT/'events.txt').read_text().splitlines()) if f=='162']
    assert [(y,d,a,v) for k,y,d,a,v in lines if k=='W']==ref
    state=native()
    writes={int(a,16):int(v,16) for k,y,d,a,v in lines if k=='C'}
    assert len(writes)==16
    for a,v in writes.items():state[1800+a]=v
    pix=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(root/'dqk-pins.txt').read_bytes().splitlines())
              if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    # The Mesen end-frame callback exposes the completed picture on its
    # next invocation. This NMI changes both the nametable and 16 CHR bytes.
    img=Image.open(ROOT/'164.png').convert('RGB').tobytes()[8*768:232*768]
    assert len(pix)==57344
    colors={}
    wrong=[j for j,c in enumerate(pix) if colors.setdefault(c,img[3*j:3*j+3])!=img[3*j:3*j+3]]
    print('pixels',len(pix),'mismatch',len(wrong),'bus events',len(ref))
    assert len(ref)==107 and not wrong
    log=(root/'replay-1338-dqk-vsim.log').read_text(errors='replace')
    assert 'PASS replay normal=224 blank=0 raw=0 clip=0 valid=1' in log
    return bytes(state[1800:9992]),pix


def transfer(arm,mode,frames):
    from unittest.mock import patch
    import replay_fps1432 as cpu
    from struct import pack,unpack_from
    video=cpu.video
    upload,decode,picture=video.upload,video.decode,cpu.picture
    summary=[]
    def mixed(trace,bank,oam,cgram,pattern):
        compact={}
        for key,(desc,tags) in decode(trace).items():
            if desc[0]&128:
                compact[key]=(desc,tags);continue
            assert desc[0]==0 and desc[6]==255 and desc[13]==1 and len(tags)==16
            select=int.from_bytes(desc[7:13],'little')
            image=bytearray(16)
            for i,tag in enumerate(tags):
                image[(i&1)*8+i//2]=pattern[tag*16+8*(i&1)+((select>>(3*i))&7)]
            bank[0][key]=bytes(image)
        with patch.object(video,'decode',return_value=compact):
            return upload(trace,bank,oam,cgram,pattern)
    def event(parts,bank,scroll,oam,count):
        normal=picture(parts,bank,scroll,oam,count)
        y=i=0
        changes=[]
        stress=[]
        prior=None
        while scroll[i]:
            n,h,v=unpack_from('<BHH',scroll,i)
            changes.append([y,n,h,v])
            if prior and (h,v)!=prior and y>=127:
                stale=bytearray(scroll)
                stale[i:i+5]=pack('<BHH',n,*prior)
                wrong=picture(parts,bank,stale,oam,count)
                mismatch=[j for j in range(224) if normal[j*256:(j+1)*256]!=wrong[j*256:(j+1)*256]]
                stress.append([y,n,len(mismatch),sum(a!=b for a,b in zip(normal,wrong))])
            i+=5;y+=n;prior=h,v
        summary.append(dict(phases=changes,late=stress))
        return normal
    m=cpu.Trial(arm,mode,cpu.layout(arm,mode))
    with patch.object(video,'upload',mixed),patch.object(cpu,'picture',event):
        res=cpu.play(m,0x84,frames,False,dirty_pages=[255]+[0]*(len(frames)-1))
    print(str(arm.name),mode,summary[:2],flush=True)
    return dict(events=summary,report=res)

def verify():
    import replay_fps1432 as cpu
    import json
    from prepare_cart1450 import ARM
    root=ROOT/'live'
    pattern,pix=compare()
    parts=cpu.fields('dqk',OUT=root,edition=1338)
    assert parts[3]==[0x54391b] and parts[0][17*33+1]==0xc10a and not any(pattern[160:176]+pattern[4256:4272])
    # A late switch reads both planes from the low tile. Both tags are blank
    # in this slot, so the expected picture is identical across IRQ phases.
    late=[v[:] for v in parts]
    late[3]=[]
    late[0][17*33+1]=0xc00a
    frames=[(v,pattern,pix) for v in (parts,late,parts,parts,late,late)]
    baseline=None
    for name in sys.argv[2:] or ('1450','beta'):
        arm=ARM if name=='1450' else ROOT.parent/name
        results={}
        for mode in ('release','debug'):
            results[mode]=transfer(arm,mode,frames)
            (ROOT/(name+'-'+mode+'.json')).write_text(json.dumps(results[mode]))
        assert results['release']==results['debug']
        report=results['release']
        digest=report['report']['pixels_sha256']
        if baseline is None:baseline=digest
        assert digest==baseline
        stressed=[sum(t[3] for t in e['late']) for e in report['events']]
        assert stressed==([5729,0,5729,5729,0,0] if name=='1450' else [0]*6)
        print(name,'injected mismatches',stressed)


if __name__=='__main__':
    task=sys.argv[1]
    if task=='route':route(int(sys.argv[2]))
    elif task=='scene':route(int(sys.argv[2]),True)
    elif task=='rtl':rtl()
    elif task=='compare':compare()
    elif task=='verify':verify()
    elif task=='extended':extended()
    elif task=='check_irq':check_irq()
    else:raise SystemExit('unknown command')
