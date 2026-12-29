# SPDX-License-Identifier: MIT
"""Collect NMI state, cartridge registers and local reference screenshots."""
from play_cart1424 import D,REPO,ref
from pathlib import Path
from zlib import crc32
from concurrent.futures import ThreadPoolExecutor
import sys,struct,json
from play_cart1102 import capture
OUT=REPO.parent/'probes/nes-window1445'
CARTS={'gim':0x15f688b6,'jbr':0x4b69c694,'lag':0xa1e48d00}
def rom(k):
    return next(p for p in (D/'nes9').glob('*.nes') if crc32(p.read_bytes())==CARTS[k])
def collect(k):
    n=int(sys.argv[1])
    path=OUT/'ref'/f'{k}{n}'
    path.mkdir(exist_ok=True,parents=True)
    capture(k,n,OUT=path,rom=rom,disable_db=True)
    t,h=(path/(k+'.trace')).read_bytes().rsplit(b'HISTORY',1)
    h=h.split(b'\x89PNG',1)[0]
    (path/'events').write_bytes(h)
    (path/'state').write_bytes(t)
    regs={}
    for frame,a,v in struct.iter_unpack('<HHB',h):
        tab=regs.setdefault(f'{a:04x}',{})
        tab.setdefault(v,frame)
    (path/'observed.json').write_text(json.dumps(regs))
    print(k,len(h)//5,flush=True)
if __name__=='__main__':
    ref.ROOT=OUT
    s=Path('tests/nes-functional/play1102.lua')
    code=(REPO/s).read_text().replace('local m=emu.memType','''local m=emu.memType
local history,exram={},{}
emu.addMemoryCallback(function(a,v)
 if a>=0x5c00 and a<0x6000 then exram[a-0x5c00]=v end
 if a<0x6000 or a>=0x8000 then history[#history+1]=string.pack("<I2I2B",frame,a,v) end
end,emu.callbackType.write,0x5000,0xffff)''').replace(
'out:write(png,table.concat(shots))','for i=0,1023 do out:write(string.char(exram[i] or 0)) end;out:write("HISTORY",table.concat(history),png,table.concat(shots))')
    script='a=frame>240 and frame%23<4,start=frame>145 and frame<940 and frame%109<5'
    if '--script' in sys.argv:
        i=sys.argv.index('--script')
        script=sys.argv.pop(i+1)
        sys.argv.pop(i)
    code=code.replace(' local dq=@SU@',' if true then emu.setInput({'+script+'},0);return end\n local dq=@SU@')
    (OUT/s).parent.mkdir(parents=True,exist_ok=True)
    (OUT/s).write_text(code)
    with ThreadPoolExecutor(3) as pool:list(pool.map(collect,sys.argv[2:] or CARTS))
