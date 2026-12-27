# SPDX-License-Identifier: MIT
from pathlib import Path
from zlib import crc32
import sys,json,struct
from concurrent.futures import ThreadPoolExecutor
from arm_fps1412 import OUT as OLD,edit
REPO=Path(__file__).resolve().parents[1]
import probe_surom1085 as ref
from play_cart1102 import capture
OUT=OLD.parent/'nes-window1424'
D=Path.home()/'Downloads'
# Test data selectors only. Firmware dispatch uses decoded cartridge geometry.
CARTS=dict(alien=0x9e8351af,astro=0x0d8e4bb2,dx=0x27d5371f,bubble=0xd3a91b41,dizzy=0x59318584,
           metroid=0x4de6a02b,sai=0x0a7eedbb,sala=0xbf822264,spartan=0x09825979)
def rom(k):
    return next(p for p in (D/'nes9').glob('*.nes') if crc32(p.read_bytes())==CARTS[k])
def probe(args):
    k,n=args
    path=OUT/'ref'/f'{k}{n}'
    path.mkdir(exist_ok=True,parents=True)
    capture(k,n,OUT=path,rom=rom,disable_db=True)
    d=(path/(k+'.trace')).read_bytes()
    t,h=d.rsplit(b'HISTORY',1)
    h,im=h.split(b'\x89PNG',1)
    (path/'events').write_bytes(h)
    (path/'state').write_bytes(t)
    regs={}
    for frame,a,v in struct.iter_unpack('<HHB',h):
        tab=regs.setdefault(f'{a:04x}',{})
        tab.setdefault(v,frame)
    (path/'observed.json').write_text(json.dumps(regs))
    print(k,len(h)//5,flush=True)
if __name__=='__main__':
    assert len(sys.argv)>2
    ref.ROOT=OUT
    s=Path('tests/nes-functional/play1102.lua')
    code=(REPO/s).read_text().replace('local m=emu.memType','''local m=emu.memType
local history={}
local function watch(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end
emu.addMemoryCallback(watch,emu.callbackType.write,0x5000,0x5fff)
emu.addMemoryCallback(watch,emu.callbackType.write,0x8000,0xffff)''').replace(
'out:write(png,table.concat(shots))','out:write("HISTORY",table.concat(history),png,table.concat(shots))').replace(' local dq=@SU@',' if true then emu.setInput({a=frame>240 and frame%23<4,start=frame>145 and frame<940 and frame%109<5},0);return end\n local dq=@SU@')
    code=code.replace('local history={}', 'local history={}; local exram={}').replace(' history[#history+1]', ' if a>=0x5c00 and a<0x6000 then exram[a-0x5c00]=v end\n history[#history+1]').replace('out:write("HISTORY"','for i=0,1023 do out:write(string.char(exram[i] or 0)) end;out:write("HISTORY"')
    code=code.replace('if frame>@FRAME@+400 then out:close();emu.stop(1) end', 'if frame>@FRAME@+400 then out:write("NO_NMI\\nHISTORY",table.concat(history),emu.takeScreenshot(),table.concat(shots));out:close();emu.stop(0) end')
    code=code.replace('0x5000,0x5fff','0x4800,0x7fff')
    if '--script' in sys.argv:
        i=sys.argv.index('--script')
        code=code.replace('a=frame>240 and frame%23<4,start=frame>145 and frame<940 and frame%109<5',sys.argv[i+1])
        del sys.argv[i:i+2]
    if all(game in ('metroid','bubble') for game in sys.argv[2:]):code=code.replace('@SU@','true')
    (OUT/s).parent.mkdir(parents=True,exist_ok=True)
    (OUT/s).write_text(code)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(probe,[(k,int(sys.argv[1])) for k in sys.argv[2:] or CARTS]))
