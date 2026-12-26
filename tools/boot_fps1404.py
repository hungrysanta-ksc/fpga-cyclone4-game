# SPDX-License-Identifier: MIT
"""Start the actual cartridge boot code at several offsets on a running SNES PPU."""
from prepare_fps1404 import PRIOR,TREE,RTL,OUT,program,PREVIOUS
import json,sys,subprocess,tempfile,os
from test_nes_retail1193 import MESEN
from concurrent.futures import ThreadPoolExecutor

def boot(args):
    count,guard,skew=args
    rom=bytearray(b'\xff'*32768)
    base=bytes.fromhex((PRIOR/TREE/'sink-program.hex').read_text())
    x=program(base,count,guard) if count else base
    if count and (RTL/TREE/'sink-program.hex').exists():
        assert x==bytes.fromhex((RTL/TREE/'sink-program.hex').read_text())
    rom[:len(x)]=x
    rom[-64:]=x[0x13c0:0x1400]
    if skew:
        # A test trampoline moves reset relative to the free-running beam.
        rom[-4:-2]=bytes.fromhex('00 9b')
        rom[0x1b00:0x1b0d]=bytes.fromhex('18 fb c2 10 a2')+skew.to_bytes(2,'little')+bytes.fromhex('ca d0 fd 4c 00 80')
    dest=OUT/'boot'/f'{count}-{guard}-{skew}'
    dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='phase1404-') as tmp:
        w=type(OUT)(tmp)
        (w/'boot.sfc').write_bytes(rom)
        (w/'probe.lua').write_text('local f=assert(io.open("'+w.as_posix()+'/log","w"))\n'+'''
local function stamp(a,v)
 local s=emu.getState()
 f:write(v," ",s.masterClock," ",s["ppu.scanline"],"\\n")
 f:flush()
 if v==3 then emu.stop(0) elseif v==225 then emu.stop(1) end
end
emu.addMemoryCallback(stamp,emu.callbackType.write,0x7000,0x7000)
''')
        with (dest/'log').open('wb') as log:
            result=subprocess.run([str(MESEN),'--testRunner',str(w/'probe.lua'),str(w/'boot.sfc'),
                '--timeout=10','--doNotSaveSettings','--enableStdout','--debug.scriptWindow.allowIoOsAccess=true'],
                stdout=log,stderr=subprocess.STDOUT,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW,
                env=os.environ.copy())
        data=(w/'log').read_text()
        (dest/'events').write_text(data)
        rows=[list(map(int,x.split())) for x in data.splitlines()]
        assert result.returncode==0 and [r[0] for r in rows]==([1,65,2,3] if count else [1,2,3]),rows
        return dict(skew=skew,ticks=count,guard=guard,stamps=rows,
                    marker_to_ready=round((rows[-1][1]-rows[int(bool(count))][1])/21477.27,5))
if __name__=='__main__':
    ticks,guard=map(int,sys.argv[1:3])
    with ThreadPoolExecutor(4) as pool:
        result=list(pool.map(boot,[(ticks,guard,int(k)) for k in sys.argv[3:]]))
    print(json.dumps(result))
    (OUT/f'boot-{ticks}.json').write_text(json.dumps(result,indent=2))
