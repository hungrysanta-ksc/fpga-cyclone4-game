# SPDX-License-Identifier: MIT
"""No-input paired Star Soldier NMIs and CS1 collectors on the same picture.

Run without arguments to capture. After test_fps1427.py has recorded the
specified frames, use "verify scroll star2439 star1600" for the linked ARM.
The OAM cross-check uses the earlier local star_cart1424.py --capture data.
"""
from pathlib import Path
from unittest.mock import patch
from zlib import crc32
import json, shutil, struct, sys

from bubble_cart1424 import REPO, NEW as PRIMARY, OLD as RANK
from star_cart1424 import CRC, WORK, objects
from test_cart1102 import run, seed
from test_cart1137 import display
from compare_cart120 import render
from plan_cart1106 import fields
import probe_surom1085 as ref
import loader_cart1102 as spi

OUT = WORK.parents[1]/'nes-window1427/scene'
NEW = OUT/'primary'
OLD = OUT/'rank'
ROM = Path.home()/'Downloads/frame/Star Soldier (Japan).nes'
CARTS = {'cs1':(0x81,15,15,1)}
GAME = ('cs1',CRC)
KEYS = ['star1357','star1958','star2439','star1600']


def capture():
    assert crc32(ROM.read_bytes()) == CRC
    folder=OUT/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    wanted=sorted({int(k[4:])+offset for k in KEYS for offset in (0,1)})
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[:lua.index(' bank=v')]+""" regs[1]=v
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
"""+lua[lua.index('local function dump'):]
    lua=lua.replace(' local s=emu.getState()', ''' regs[7]=emu.convertAddress(0,m.nesPpuMemory,emu.cpuType.nes).address>>13
 local s=emu.getState()''')
    lua=lua[:lua.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_NMI_1427')
end
local wanted={@WANTED@}
local last=-1
emu.addEventCallback(function()
 frame=frame+1
 if frame==30 then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function(addr)
   if wanted[frame] and frame~=last then snap(addr);last=frame end
  end,emu.callbackType.exec,a,a)
 end
 if frame>@LAST@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (folder/'scene.lua').write_text(lua)
    with patch.object(ref,'ROOT',OUT):
        raw=ref.run_script('pc',ROM,'scene',OUT,disable_db=True,SU='false',FRAME=30,BLANK_NMI='false',
                           WANTED=','.join(f'[{n}]=true' for n in wanted),LAST=max(wanted))
    states={int(d.split(b' ',1)[0]):d for d in raw.split(b'END_NMI_1427')[:-1]}
    assert sorted(states)==wanted, sorted(states)
    owners=(WORK/'owners.bin').read_bytes()
    for key in KEYS:
        n=int(key[4:])
        for i,root in enumerate((OUT,OUT/'following')):
            root.mkdir(exist_ok=True)
            d=states[n+i]
            head,body=d.split(b'\n',1)
            assert not int(head.split()[7])&32
            assert body[4096:4352]==owners[(n+i-1)*260+4:(n+i)*260]
            (root/(key+'.trace')).write_bytes(d)
            (root/(key+'.png')).write_bytes(d[d.index(b'\x89PNG'):])
        print(key,objects(body[4096:4352]),head,flush=True)


def scene(key):
    data=seed(key,OUT=OUT)
    meta=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    assert 0<=meta[25]<4
    struct.pack_into('<QQQ',data,33*8,meta[25],0,0)
    data[20]&=~8
    return data


def wire(tb):
    tb=tb.replace('nes_probe core(',"nes_probe core(.cd_small(1'b0),.nr_config(5'd25),")
    tb=tb.replace('nes_rom_early service(',"nes_rom_early service(.wide_chr(1'b0),.cd(1'b0),")
    return tb.replace('%d %h %h %h %h','%d %b %h %h %h')


def rank_display(key):
    # Replay the same clocks and valid taps. Project out the primary
    # index and return the three NES unused attribute bits to zero.
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
    assert tb.count('scroll_access}=v;')==1
    tb=tb.replace('scroll_access}=v;', "scroll_access}={v[351:294],v[290:288],3'b000,v[284:0]};")
    spi.run(f'replay-1427-'+key,OLD/'cs1','replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OLD,pins=NEW/(key+'-pins.txt'))


def replay(key,primary=True):
    assert key in KEYS and crc32(ROM.read_bytes())==CRC
    for target,base in ((NEW,PRIMARY),(OLD,RANK)):
        if not (target/'cs1').exists():
            shutil.copytree(base/'cs1',target/'cs1')
        (target/'following').mkdir(exist_ok=True)
        shutil.copyfile(OUT/'following'/(key+'.png'),target/'following'/(key+'.png'))
    if primary:
        if not (NEW/(key+'-pins.txt')).exists():
            run(key,OUT=NEW,GAMES={key:GAME},CARTS=CARTS,seed=scene,rom=lambda _:ROM,
                adapt=wire,record_trace=True,buttons=0,pins_only=True)
        display(key,OUT=NEW,GAMES={key:GAME},edition=1427)
    rank_display(key)
    for target in (NEW,OLD):
        log=(target/('replay-1427-'+key+'-vsim.log')).read_text(errors='replace')
        print(key,target.name,next(s for s in log.splitlines() if s.startswith('# CAPTURE ')),flush=True)


def expected(key,primary):
    """Reconstruct fragment order and row masks from Mesen OAM only."""
    meta,data=(OUT/'following'/(key+'.trace')).read_bytes().split(b'\n',1)
    state=list(map(int,meta.split()))
    assert state[7]&32==0 and state[8]&24==24
    page=state[25]*512+((state[7]>>3)&1)*256
    sprites=list(struct.iter_unpack('4B',data[4096:4352]))
    result=[]
    last={}
    for y in range(8,232):
        rank=0
        for i,(top,tile,attr,x) in enumerate(sprites):
            if not top<y<=top+8:
                continue
            fine=y-top-1
            if attr&128:
                fine=7-fine
            assert not attr&28
            if primary:
                attr|=(i&7)<<2
            slot=i if primary else rank
            entry=(page+tile)|(((top-7)&511)<<13)|(x<<22)|(attr<<30)|((i>>3 if primary else rank)<<46)
            if slot not in last or result[last[slot]]&~(255<<38)!=entry:
                last[slot]=len(result)
                result.append(entry)
            result[last[slot]]|=1<<(fine+38)
            rank+=1
            if rank==8:
                break
    return result


def verify(key,arm):
    """Compare both fragment streams, captured PPU and linked ARM plans."""
    old_log=(OLD/f'replay-1427-{key}-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in old_log and '# PASS replay' in old_log
    old=next(s for s in old_log.splitlines() if s.startswith('# CAPTURE '))
    ranked,primary=(expected(key,i) for i in (False,True))
    if len(ranked)>128:
        assert 'valid=0 errors=0002000' in old and 'objects=128' in old, old
    else:
        assert fields(key,OUT=OLD,edition=1427)[2]==ranked
    assert fields(key,OUT=NEW,edition=1427)[2]==primary
    result=render(NEW,key,1427,arm,CARTS,GAME,ROM.read_bytes()[16+32768:])
    assert result['status']=='match', result
    assert result['plans']['debug']==result['plans']['release']
    assert all(t['reconstructed_pixels']==57344 and not t['reconstructed_mismatches']
               for t in result['plans'].values())
    return dict(result,previous=old,rank=len(ranked),primary=len(primary))


if __name__=='__main__':
    if len(sys.argv)==1:
        capture()
    else:
        assert sys.argv[1]=='verify' and len(sys.argv)>3
        arm=OUT.parent/sys.argv[2]
        results={}
        for key in sys.argv[3:]:
            assert key in KEYS
            results[key]=verify(key,arm)
            print(key,results[key]['status'],flush=True)
        (OUT/'verified.json').write_text(json.dumps(results,indent=2))
