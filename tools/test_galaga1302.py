# SPDX-License-Identifier: MIT
"""Galaga (J) [p1], separate attract reference and post-Start save/load fixture."""
from shutil import copytree
from unittest.mock import patch
from zlib import crc32
import sys
import probe_surom1085 as ref
from stage_nes_slots1302 import ROOT as OUT
from test_fme1103 import seed
from test_cart1102 import run
from test_cart1115 import display
from loader_cart1102 import checkpoint
from prepare_cart1125 import CARTS
from prepare_surom1085 import ROOT

GAMES={'galaga':('nr0',0x0602f982)}
def rom(key):
    from nes_library1458 import rom as library_rom
    f=library_rom(GAMES[key][1])
    assert crc32(f.read_bytes())==GAMES[key][1]
    return f

def capture():
    body=(ROOT/'tests/nes-functional/fme1103.lua').read_text()
    body=body[:body.index('emu.addMemoryCallback(function(a,v)\n if a<')]+'''low[0]=true
emu.addEventCallback(function()
 emu.setInput({start=(frame>240 and frame<253) or (frame>370 and frame<383), a=frame>180 and frame%10<3},0)
'''+body[body.index('end,emu.eventType.inputPolled)'):]
    body=body.replace('if n>=8192 then dump(m.nesWorkRam,8192) end','')
    path=OUT/'tests/nes-functional/galaga.lua'
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(body)
    with patch.object(ref,'ROOT',OUT):
        d=ref.run_script('galaga',rom('galaga'),'galaga',OUT,disable_db=True,FRAME=985)
    print(d.split(b'\n',1)[0][:160],flush=True)
    snap=d.split(b'\n',2)[2][4384:]
    (OUT/'scene.png').write_bytes(snap.split(b'IEND',1)[0]+b'IEND\xaeB`\x82')
    scene('galaga')

def scene(key):
    state=seed(key,OUT=OUT,frame_no=985,work=False)
    state[2*8+4]&=~8
    return state

def exercise():
    src=OUT.parent/'nes-cart1126/config-nr0/inputs'
    actual=OUT/'board1126'
    copytree(src,actual/'nr0',dirs_exist_ok=True)
    def configure(tb):
        k='nes_probe core('
        assert tb.count(k)==1 and '.nr_config(' not in tb
        return tb.replace(k,k+".nr_config(2'b00),")
    run('galaga',OUT=actual,GAMES=GAMES,CARTS=CARTS,seed=scene,rom=rom,record_trace=True,adapt=configure,buttons=0)
    checkpoint(OUT=actual,CARTS=CARTS,cart_name='nr0',scene='galaga')
    display('galaga',OUT=actual,GAMES=GAMES,edition=1302)

def reference():
    ref.run_script('attract',rom('galaga'),'galaga1302',OUT,disable_db=True)

def objects():
    from loader_cart1102 import run as simulate
    from report_galaga1302 import fragments
    actual=OUT/'board1126'
    path=actual/'objects.txt'
    with path.open('w') as f:
        for line in (OUT/'attract.trace').read_text().splitlines()[1::2]:
            c,m,o=line.split()
            ctrl,mask,oam=int(c),int(m),bytes.fromhex(o)
            height=16 if ctrl&32 else 8
            rows=[[] for _ in range(224)]
            if mask&16:
                for i in range(0,256,4):
                    y,t,attr,x=oam[i:i+4]
                    for off in range(height):
                        row=y+off+1-8
                        if not 0<=row<224 or len(rows[row])==8: continue
                        index=height-1-off if attr&128 else off
                        tile=((t&1)*256+(t&254)+index//8 if height==16 else t+(ctrl&8)*32)
                        rows[row].append((len(rows[row])<<50)|(1<<49)|(attr<<41)|(x<<33)|
                                         (row<<25)|((index&7)<<13)|tile)
            print(sum(map(len,rows)),fragments(ctrl,mask,oam),file=f)
            f.writelines(f'{e:x}\n' for group in rows for e in group)
    print(simulate('obj',actual/'nr0','galaga1302',(ROOT/'tests/nes-functional/galaga1302.sv').read_text(),
                   'nes_native_compact181',OUT=actual,pins=path)[-260:])


if __name__=='__main__':
    for arg in sys.argv[1:]:
        {'objects':objects,'capture':capture,'exercise':exercise,'reference':reference}[arg]()
