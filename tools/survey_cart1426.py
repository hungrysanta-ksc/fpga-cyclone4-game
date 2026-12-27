# SPDX-License-Identifier: MIT
"""Private Astro Ninja Man gameplay and post-checkpoint survey.

Mesen, with private saves and the game database disabled. From repository root,
run this script without arguments for the 7,800-field OAM and screen survey.
Then run with each of the following argument lists:

    chr 750 2600 1
    chr 2601 5200 1
    chr 5201 7800 1
    slot 6000
    slotchr 2720
    slotframe 74 130
    slotframe 369 655
    astro:1298 dx:1298
    report

The smaller chunks bound Lua execution time. A scene request uses the preceding
NMI (field n-1 for a pressure observation on field n). Replay its live capture
to establish actual collector validity before attributing a firmware failure.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json,struct,sys
import probe_surom1085 as ref
from play_cart1424 import rom, OUT as BASE, REPO
from play_cart1102 import capture

ROOT = BASE.parent/'nes-window1426/survey'
SCRIPT = Path('tests/nes-functional')
INPUT = """start=frame>=90 and frame<560 and frame%109<5,a=frame>600 and frame%37<6,
   right=frame>=650 and frame%160<62,b=frame>650 and frame%13<4,
   left=frame>1200 and frame%160>=80 and frame%160<142"""
BODY = """local out=assert(io.open(@OUT@,"wb"))
local ctrl,mask,sel,frame=0,0,0,0
local m=emu.memType
local events={}
local function event(a,v)
 local s=emu.getState()
 local y=s['ppu.scanline']
 if y<7 or y>=232 then return end
 events[#events+1]=string.pack('<I2I2BB',y,s['ppu.cycle'],a,v)
end
emu.addMemoryCallback(function(a,v)
 if a&7==0 then
  if v&0x38~=ctrl&0x38 then event(0,v) end
  ctrl=v
 elseif a&7==1 then
  if v~=mask then event(1,v) end
  mask=v
 end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v)
 if a&1==0 then sel=v elseif sel&7<=5 then event(8+(sel&7),v) end
end,emu.callbackType.write,0x8000,0x9fff)
emu.addEventCallback(function() emu.setInput({@INPUT@},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 local pic=''
 if frame%300==0 then pic=emu.takeScreenshot() end
 out:write(string.pack('<I2BBI2I4',frame,ctrl,mask,#events,#pic),table.concat(events),pic)
 for i=0,255 do out:write(string.char(emu.read(i,m.nesSpriteRam))) end
 events={}
 if frame==@N@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""

def frames(key):
    data = (ROOT/(key+'.trace')).read_bytes()
    pos=0
    while pos<len(data):
        n,ctrl,mask,size,pic = struct.unpack_from('<HBBHI',data,pos)
        pos+=10
        events = list(struct.iter_unpack('<HHBB',data[pos:pos+6*size]))
        pos+=6*size
        if pic:
            (ROOT/f'{key}-{n}.png').write_bytes(data[pos:pos+pic])
        pos+=pic
        yield n,ctrl,mask,events,data[pos:pos+256]
        pos+=256
    assert pos==len(data)

def survey(key):
    ref.run_script(key,rom(key),'astro',ROOT,disable_db=True,N=7800,INPUT=INPUT)
    for n,ctrl,mask,events,oam in frames(key):
        assert len(oam)==256
    print(key,n,flush=True)

def chr_scan(key):
    start,end,stride=map(int,sys.argv[2:5])
    tag=f'{key}-chr-{start}-{end}-{stride}'
    data=ref.run_script(tag,rom(key),'chr',ROOT,disable_db=True,START=start,END=end,STRIDE=stride,INPUT=INPUT)
    rows=[list(map(int,line.split()))for line in data.splitlines()]
    assert [r[0] for r in rows]==list(range(start,end+1,stride))
    print(tag,'max physical tags and OAM',max(rows,key=lambda r:r[6]),max(rows,key=lambda r:r[7]),flush=True)

def slot(letter):
    from slots_cart1426 import state
    name='resume'+letter
    payload=state(letter).hex()
    init=Path(__file__).with_name('survey_slot_cart1426.lua').read_text()
    controls='a=true,right=frame>=180 and frame%160<62,left=frame>=180 and frame%160>=80 and frame%160<142'
    if sys.argv[1]=='slotframe':
        field=int(sys.argv[2 if letter=='a' else 3])
        tag=name+str(field)
        src=(REPO/SCRIPT/'play1102.lua').read_text()
        src=src[:src.index(' local dq=')]+' emu.setInput({'+controls+'},0)\n'+src[src.index('end,emu.eventType.inputPolled)'):]
        # Register the standard mapper observer before injecting MMC3 banks.
        j=src.index('local function dump')
        src=src[:j]+init+'\n'+src[j:]
        src=src.replace('frame=frame+1','if not restored then return end;frame=frame+1')
        (ROOT/SCRIPT/(tag+'.lua')).write_text(src)
        raw=ref.run_script(tag,rom('astro'),tag,ROOT,disable_db=True,FRAME=field,HEX=payload,
                           HKROM='false',SU='false',BLANK_NMI='false')
        assert int(raw.split(b' ',1)[0])==field
        prior=list(frames(name))
        assert raw.split(b'\n',1)[1][4096:4352]==prior[field-1][-1]
        print(tag,raw.split(b'\n',1)[0],flush=True)
        return
    if sys.argv[1]=='slotchr':
        tag='chr'+name
        lua=Path(__file__).with_name('survey_chr_cart1426.lua').read_text().replace('frames=frames+1','if not restored then return end;frames=frames+1')
        b=lua.index('local m,ct=')
        (ROOT/SCRIPT/(tag+'.lua')).write_text(lua[:b]+init+'\n'+lua[b:])
        raw=ref.run_script(tag,rom('astro'),tag,ROOT,disable_db=True,START=2,END=sys.argv[2],STRIDE=1,INPUT=controls,HEX=payload)
        rows=[list(map(int,line.split()))for line in raw.splitlines()]
        assert len(rows)==int(sys.argv[2])-1
        print(tag,'max physical tags and OAM',max(rows,key=lambda r:r[6]),max(rows,key=lambda r:r[7]),flush=True)
        return
    lua=BODY.replace('frame=frame+1','if not restored then events={};return end;frame=frame+1').replace('frame%300==0','frame==1 or frame==2 or frame%100==0')
    a,b=lua.split('\n',1)
    (ROOT/SCRIPT/(name+'.lua')).write_text(a+'\n'+init+'\n'+b)
    raw=ref.run_script(name,rom('astro'),name,ROOT,disable_db=True,N=sys.argv[2],INPUT=controls,HEX=payload)
    assert b'FAIL' not in raw[:30],raw[:150]
    data=list(frames(name))
    print(name,len(data),data[0][1:3],flush=True)

def scene(arg):
    key,field=arg.split(':')
    target=key+field
    capture(target,int(field),OUT=ROOT,rom=lambda _:rom(key),disable_db=True)
    assert int((ROOT/(target+'.trace')).read_bytes().split()[0])==int(field)

def report():
    summary={}
    for key in ('astro','dx','resumea','resumeb'):
        cold=key in ('astro','dx')
        tags=([f'{key}-chr-{a}-{b}-1' for a,b in ((750,2600),(2601,5200),(5201,7800))]
              if cold else ['chr'+key])
        rows=[list(map(int,line.split())) for tag in tags
              for line in (ROOT/(tag+'.trace')).read_text().splitlines()]
        assert all(len(r)==12 for r in rows)
        assert [r[0]for r in rows]==list(range(750,7801) if cold else range(2,2721))
        valid=[r for r in rows if r[1]==20244]
        assert all(r[1] in (0,20244) for r in rows)
        # When BG is suppressed but OBJ remains enabled the collector skips
        # the BG row. ARM still needs a transparent 32nd map row on display.
        risk=[n for n,reads,ctrl,mask,bg,obj,all_,sprites,groups,raw,hidden,ex in valid
              if groups==32 and hidden and raw<=7 and ex<=128 and sprites<=128]
        summary[key]=dict(
            sampled=len(rows), full_fields=len(valid),
            max_tags_including_hidden=max(r[6] for r in valid),
            max_obj=max(r[7] for r in valid),
            peak_obj_field=max(valid,key=lambda r:r[7])[0],
            max_exceptions=max(r[11] for r in valid), max_raw=max(r[9] for r in valid),
            estimated_collector_over_32=sum(r[8]>32 for r in valid),
            estimated_32_with_backdrop=risk)
    (ROOT/'reference.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    ref.ROOT=ROOT
    (ROOT/SCRIPT).mkdir(exist_ok=True,parents=True)
    if sys.argv[1:]==['report']:
        report()
        raise SystemExit(0)
    (ROOT/SCRIPT/'astro.lua').write_text(BODY)
    (ROOT/SCRIPT/'chr.lua').write_bytes(Path(__file__).with_name('survey_chr_cart1426.lua').read_bytes())
    lua=(REPO/SCRIPT/'play1102.lua').read_text()
    lua=lua[:lua.index(' local dq=')]+' emu.setInput({'+INPUT+'},0)\n'+lua[lua.index('end,emu.eventType.inputPolled)'):]
    (ROOT/SCRIPT/'play1102.lua').write_text(lua)
    with ThreadPoolExecutor(2) as pool:
        if len(sys.argv)>1 and sys.argv[1] in ('slot','slotchr','slotframe'):
            list(pool.map(slot,'ab'))
        elif len(sys.argv)>1 and sys.argv[1]=='chr':
            list(pool.map(chr_scan,['astro','dx']))
        else:
            list(pool.map(scene if len(sys.argv)>1 else survey,sys.argv[1:] or ['astro','dx']))
