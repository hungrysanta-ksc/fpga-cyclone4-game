# SPDX-License-Identifier: MIT
from pathlib import Path
from zlib import crc32
import sys,json,struct
from concurrent.futures import ThreadPoolExecutor
from prepare_fps1407 import OUT as OLD,REPO,edit
import probe_surom1085 as ref
from play_cart1102 import capture
OUT=OLD.parent/'nes-window1408'
D=Path.home()/'Downloads'
CARTS=dict(adv=0x9bb01414,chaos=0x3cba5fda,jk=0xc55017c6,jp=0x32e1c19b,jump=0x0a3eb6dc)
def rom(k):
    return next(p for root in ['nes7','fixed2'] for p in (D/root).glob('*.nes') if crc32(p.read_bytes())==CARTS[k])
def probe(args):
    k,n=args
    path=OUT/'ref'/f'{k}{n}'
    path.mkdir(exist_ok=True,parents=True)
    capture(k,n,OUT=path,rom=rom,disable_db=True)
    d=(path/(k+'.trace')).read_bytes()
    t,h=d.split(b'HISTORY',1)
    h,im=h.split(b'\x89PNG',1)
    (path/'events').write_bytes(h)
    (path/'state').write_bytes(t)
    regs={}
    for frame,a,v in struct.iter_unpack('<HHB',h):
        tab=regs.setdefault(f'{a:04x}',{})
        tab.setdefault(v,frame)
    (path/'observed.json').write_text(json.dumps(regs))
    print(k,len(h)//5,[(a,len(v),list(v.items())[:5]) for a,v in regs.items() if int(a,16)<0x5c00 or int(a,16)>=0x8000][:25],flush=True)
if __name__=='__main__':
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
    if '--a-only' in sys.argv:
        sys.argv.remove('--a-only')
        assert sys.argv[2:]==['jump']
        code=code.replace('a=frame>240 and frame%23<4,start=frame>145 and frame<940 and frame%109<5','a=frame>=370 and frame%23<4,start=frame>=218 and frame<223')
    if '--enter' in sys.argv:
        sys.argv.remove('--enter')
        assert sys.argv[2:]==['chaos']
        code=code.replace(' if true then emu.setInput', ''' if frame>=900 then
  local t=frame-900
  emu.setInput({a=t>450 and t%23<4,right=t<360 and t%15<6,up=(t>=375 and t<382) or (t>=1100 and t<1107),left=t>=1150 and t<1157,down=(t>=1190 and t<1197) or (t>=1570 and t<1577),start=false},0)
  return
 end
 if true then emu.setInput''')
    if 'jp' in sys.argv[2:] and '--fresh' in sys.argv:
        sys.argv.remove('--fresh')
        assert sys.argv[2:]==['jp']
        code=code.replace('local history={}', '''local chr1408={}
local changed=0
local function write_pattern(a,v)
 chr1408[a]=v
 changed=changed+1
end
emu.addMemoryCallback(write_pattern,emu.callbackType.write,0,8191,emu.cpuType.nes,emu.memType.nesPpuMemory)
local erased=false
emu.addMemoryCallback(function()
 if erased then return end
 erased=true
 for i=0,8191 do emu.write(i,255,m.nesSaveRam) end
end,emu.callbackType.exec,0x8000,0xffff)
local history={}''')
        code=code.replace('out:write("HISTORY"', '''for i=0,8191 do out:write(string.char(chr1408[i] or 0)) end
 out:write(string.pack("<I4",changed))
 out:write("HISTORY"''')
    elif sys.argv[2:]==['jp']:
        code=code.replace('if frame%150==0 then', '''if frame%150==0 then''').replace('if frame>@FRAME@+400 then', '''if frame==@FRAME@+1 then
 local ss=emu.getState()
 out:write(table.concat({frame,ss['cpu.pc'],ss['cpu.sp'],ss['cpu.ps'],ss['cpu.a'],ss['cpu.x'],ss['cpu.y'],ctrl,mask},' '),'\\n')
 dump(m.nesInternalRam,2048);dump(m.nesSaveRam,8192)
 out:write('HISTORY',table.concat(history),emu.takeScreenshot(),table.concat(shots));out:close();emu.stop(0)
 end
 if frame>@FRAME@+400 then''')
    (OUT/s).parent.mkdir(parents=True,exist_ok=True)
    (OUT/s).write_text(code)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(probe,[(k,int(sys.argv[1])) for k in sys.argv[2:] or CARTS]))
