# SPDX-License-Identifier: MIT
"""Replay two sprite-only scenes in Saiyuuki World 2 on the JH board.

Run this file to record PC Mesen from reset. In the licensed 1426 batch use
sai:boot and sai:start to record the unmodified 1425 signals. After preparing
the candidate JH board, replay sai:boot:fixed and sai:start:fixed using those
signals. verify_pair compares each replay to its next PC picture and checks
both linked ARM planners. verify_zero_map is an independent input check.
"""
from pathlib import Path
from unittest.mock import patch
from play_cart1424 import CARTS as CRC, OUT as PREV, rom
from sai_cart1425 import OUT as JH,TRIAL
import probe_surom1085 as ref
from jhtest_cart1424 import setup, registers
import sys, struct, shutil

OUT=PREV.parent/'nes-window1426/sai'
SOURCE=JH/TRIAL/'jh'
INPUT=dict(boot='', start='start=frame>=500 and frame<505')
LUA="""local out=assert(io.open(@OUT@,"wb"))
local f,ctrl,mask=0,0,0
local m=emu.memType
emu.addMemoryCallback(function(a,v)
 if a&7==0 then ctrl=v elseif a&7==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function() emu.setInput({@INPUT@},0) end,emu.eventType.inputPolled)
local function put(kind,n)
 local b={}
 for i=0,n-1 do b[#b+1]=string.char(emu.read(i,kind)) end
 out:write(table.concat(b))
end
emu.addEventCallback(function()
 f=f+1
 out:write(string.pack('<I2BB',f,ctrl,mask))
 put(m.nesSpriteRam,256)
 put(m.nesPaletteRam,32)
 local im=""
 if f%20==0 then im=emu.takeScreenshot() end
 out:write(string.pack('<I4',string.len(im)))
 out:write(im)
 if f==@HI@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
def survey(k):
    """Follow the same boot twice, with and without a five-frame Start press."""
    root=OUT/k
    folder=OUT/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    root.mkdir(exist_ok=True)
    (folder/(k+'.lua')).write_text(LUA)
    with patch.object(ref,'ROOT',OUT):
        data=ref.run_script(k,rom('sai'),k,root,disable_db=True,INPUT=INPUT[k].replace('frame','f'),HI=1350)
    frames=[]
    pos=0
    while pos<len(data):
        row=data[pos:pos+292]
        f=struct.unpack_from('<H',row)[0]
        assert f==len(frames)+1
        frames.append(row)
        size=struct.unpack_from('<I',data,pos+292)[0]
        pos+=296
        if size:(root/f'{f}.png').write_bytes(data[pos:pos+size])
        pos+=size
    assert pos==len(data) and len(frames)==1350
    (root/'frames').write_bytes(b''.join(frames))

FRAMES={'boot':60,'start':900}

def capture(k):
    from play_cart1102 import capture as record
    src=Path('tests/nes-functional/play1102.lua')
    code=(Path(__file__).resolve().parents[1]/src).read_text().replace('local m=emu.memType', '''local m=emu.memType
local history={}
emu.addMemoryCallback(function(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end,emu.callbackType.write,0x8000,0xffff)''')
    code=code[:code.index(' local dq=')]+' emu.setInput({'+INPUT[k]+'},0)\n'+code[code.index('end,emu.eventType.inputPolled)'):]
    # play1102 expects at least one earlier screenshot before the NMI.
    code=code.replace("frame%150==0","frame==40")
    code=code.replace('out:write(png,table.concat(shots))','out:write("HISTORY",table.concat(history),png,table.concat(shots))')
    root=OUT/k
    (root/src).parent.mkdir(parents=True,exist_ok=True)
    (root/src).write_text(code)
    fields=(root/'frames').read_bytes()
    with patch.object(ref,'ROOT',root):
        for f in (FRAMES[k]-1, FRAMES[k]):
            folder=root/f'field{f}'
            folder.mkdir(exist_ok=True)
            record('sai',f,OUT=folder,rom=rom,disable_db=True)
            raw=(folder/'sai.trace').read_bytes()
            state,events=raw.rsplit(b'HISTORY',1)
            events=events.split(b'\x89PNG',1)[0]
            meta,b=state.split(b'\n',1)
            assert int(meta.split()[0])==f
            pos=(f-1)*292+4
            assert fields[pos-1]==0x10 and b[4096:4352]==fields[pos:pos+256]
            (folder/'events').write_bytes(events)
            (folder/'state').write_bytes(state+b'\x89PNG')
            print(f, registers(False,events), flush=True)

CARTS={'jh':(0xc2,17,17,1)}
GAME=('jh',CRC['sai'])

def setup_case(k,trial='baseline',board=None):
    root=OUT/trial
    root.mkdir(exist_ok=True,parents=True)
    if not (root/'jh').exists():
        shutil.copytree(board or SOURCE,root/'jh')
    n=FRAMES[k]-1
    key='sai'+str(n)
    cap=OUT/k/f'field{n}'
    (root/(key+'.trace')).write_bytes((cap/'state').read_bytes())
    (root/'following').mkdir(exist_ok=True)
    # endFrame screenshots lag one picture. Compare using the NMI image.
    shutil.copyfile(OUT/k/f'field{n+1}/sai.png',root/'following'/(key+'.png'))
    key,state,adapt=setup('sai',key,root,cap)
    return root,key,state,adapt


def replay(k,trial='baseline',board=None):
    from test_cart1102 import run
    import loader_cart1102 as spi
    root,key,state,adapt=setup_case(k,trial,board)
    pins=root/(key+'-pins.txt')
    prior=OUT/'baseline'
    if not pins.exists() and (prior/pins.name).exists():
        for source in ('nes_probe.sv','cart_nrom.sv','nes_rom_service.sv','rtl/ppu.sv'):
            if (prior/'jh'/source).exists():
                assert (root/'jh'/source).read_bytes()==(prior/'jh'/source).read_bytes()
        shutil.copyfile(prior/pins.name,pins)
    if not pins.exists():
        run(key,OUT=root,GAMES={key:GAME},CARTS=CARTS,
            seed=lambda _:state,rom=lambda _:rom('sai'),adapt=adapt,
            record_trace=True,pins_only=True,buttons=0)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    # An OBJ-only scene has no normal BG rows. Require 224 known rows.
    tb=tb.replace('raw!=patch_count || !normal', 'raw!=patch_count || normal+blanks!=224 || !object_count')
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    log=spi.run('replay-1426-'+key,root/'jh','replay1106',tb,files,OUT=root,pins=pins)
    cap=next(line for line in log.splitlines() if 'CAPTURE pins' in line)
    print(cap,flush=True)
    if trial!='baseline':
        assert 'valid=1 errors=0000000 patcherr=00' in cap
    return cap


def report(k,trial,arm):
    from compare_cart120 import render
    key='sai'+str(FRAMES[k]-1)
    return render(OUT/trial,key,1426,arm,CARTS,GAME,rom('sai').read_bytes()[16+131072:])


def verify_pair(k,trial,arm):
    """Require identical pins, original failure, and an OBJ-only final picture."""
    from package_cart1113 import picture
    from plan_cart1106 import fields
    key='sai'+str(FRAMES[k]-1)
    old,new=OUT/'baseline',OUT/trial
    for suffix in ('.trace','-pins.txt'):
        assert (old/(key+suffix)).read_bytes()==(new/(key+suffix)).read_bytes()
    old_log=(old/f'replay-1426-{key}-vsim.log').read_text(errors='replace')
    cap=next(line for line in old_log.splitlines() if 'CAPTURE pins' in line)
    assert 'valid=0 errors=0000000 patcherr=08' in cap and 'raw=7' in cap
    assert picture(old,key)==57344
    maps,rows,objects,_,raster,_,_,raw=fields(key,OUT=new,edition=1426)
    assert maps==[0]*33 and rows==[0]*224 and not raw
    assert len(objects)=={'boot':4,'start':12}[k]
    assert len(raster)==224 and all((v>>36)&255==0x10 for v in raster)
    result=report(k,trial,arm)
    assert result['status']=='match' and result['plans']['debug']['groups']==0,result
    return dict(result,original=cap)


def unclipped_objects(oam,pages):
    """Independent OAM decoding for fully visible 8x16 objects."""
    objects=[]
    occupied=[0]*224
    for y,tile,attr,x in struct.iter_unpack('4B',oam):
        if y>=231:
            continue
        top=y-7
        assert not attr&192 and 8<=x<=248 and 0<=top<=208
        rank=occupied[top]
        for row in range(top,top+16):
            assert occupied[row]==rank<8
            occupied[row]+=1
        for part in (0,1):
            code=((tile&1)<<8)+(tile&254)+part
            tag=pages[code>>6]*64+(code&63)
            objects.append(tag | ((top+part*8)<<13) | (x<<22) | (attr<<30) | (255<<38) | (rank<<46))
    return objects


def motion(arm):
    """Also check motion before and after the two RTL replay checkpoints."""
    from PIL import Image
    from check_tenchi1071 import inspect_plans
    from plan_cart1106 import execute
    colors={(0,0,0):15,(181,49,32):22,(153,78,0):23,
            (247,216,165):55,(254,204,197):54,(254,129,112):38}
    pattern=rom('sai').read_bytes()[16+131072:]
    checks={}
    for k,frames in [('boot',[20,60,100,120,140]),('start',[880,900,920])]:
        root=OUT/k
        data=(root/'frames').read_bytes()
        pages=registers(False,(root/f'field{FRAMES[k]}'/'events').read_bytes())[1].to_bytes(8,'little')
        checks[k]=[]
        for n in frames:
            # The endFrame screenshot lags the OAM trace by one frame.
            row=data[(n-2)*292:(n-1)*292]
            assert row[3]==0x10 and row[2]&32
            objects=unclipped_objects(row[4:260],pages)
            pic=Image.open(root/f'{n}.png').convert('RGB')
            expected=bytes(colors[pic.getpixel((x,y))] for y in range(8,232) for x in range(256))
            parts=[[0]*33,[0]*224,objects,[],[0x10<<36]*224,list(row[260:]),[],[]]
            for mode in ('debug','release'):
                hook=inspect_plans({k:expected},pattern,explicit_alt=True)
                result=execute(arm,mode,k,parts,CARTS=CARTS,GAMES={k:GAME},inspect_frame=hook)
                assert result['valid'] and result['reconstructed_pixels']==57344 and not result['reconstructed_mismatches'], (k,n,result)
            checks[k].append(dict(field=n,objects=len(objects),bounds=pic.getbbox(),matched=57344))
    return checks


def verify_zero_map(arm=JH.parent/'arm04'):
    """Bounded ARM test, with OBJ derived independently from raw OAM and CHR pages.

    The query protocol reserves a 33-word transparent placeholder when no
    background groups were produced. Only these two checkpoints are used,
    both with unflipped 8x16 sprites entirely within the visible picture.
    """
    from PIL import Image
    from check_tenchi1071 import inspect_plans
    from plan_cart1106 import execute
    colors={(0,0,0):15, (181,49,32):22, (153,78,0):23,
            (247,216,165):55, (254,204,197):54}
    pattern=rom('sai').read_bytes()[16+131072:]
    results={}
    for k,n in FRAMES.items():
        cap=OUT/k/f'field{n}'
        pic=Image.open(cap/'sai.png').convert('RGB')
        expected=bytes(colors[pic.getpixel((x,y))] for y in range(8,232) for x in range(256))
        assert sum(v!=15 for v in expected)=={'boot':208, 'start':244}[k]
        state=(cap/'state').read_bytes().split(b'\n',1)[1]
        palette=list(state[4352:4384])
        pages=registers(False,(cap/'events').read_bytes())[1].to_bytes(8,'little')
        objects=unclipped_objects(state[4096:4352],pages)
        assert len(objects)=={'boot':4,'start':12}[k]
        for mask in (0x10,0x14):
            parts=[[0]*33,[0]*224,objects,[],[mask<<36]*224,palette,[],[]]
            plans={}
            for mode in ('debug','release'):
                hook=inspect_plans({k:expected},pattern,explicit_alt=True)
                plans[mode]=execute(arm,mode,k,parts,CARTS=CARTS,GAMES={k:GAME},inspect_frame=hook)
            assert plans['debug']==plans['release']==dict(valid=1,error=0,mask=0x1a|(mask&4),
                groups=0,plans=len(objects)+1,reconstructed_pixels=57344,reconstructed_mismatches=0),plans
            results[f'{k}-{mask:02x}']=plans['debug']
    return results

if __name__=='__main__':
    for k in sys.argv[1:] or INPUT:
        survey(k)
        capture(k)
