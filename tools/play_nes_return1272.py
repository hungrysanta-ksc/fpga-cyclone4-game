# SPDX-License-Identifier: MIT
"""Replay menu with a stale READY and a late directory server. Uses saved 1265 replies."""
from play_nes_menu1265 import WATCH,Path,subprocess,sys,tempfile,json
import zlib

def run(root,mesen,clear,arm):
    ui=root.parent/"nes-window1265/ui6"
    dest=root/f"menu-{clear}-{arm}"
    dest.mkdir()
    rom=(ui/"menu.sfc").read_bytes()
    assert zlib.crc32(rom[:65536])==0xc014b571
    script=WATCH.replace("local reads=0","""local reads=0
local stale=0
local published=false
-- Previously valid pointers, with a distinguishable test pattern in the name.
local rows=assert(io.open(dir..'10.out','rb')):read('*a')
for j=0,255 do
 ram[0xc10000+j]=rows:byte(2+j)
 ram[0xc20000+j]=rows:byte(258+j)
end
for j=6,17 do ram[0xc20000+j]=63 end
""").replace("reads=reads+1","reads=reads+1;if not published then stale=stale+1 end")
    script=script.replace("local reply,ready=85,0","local reply,ready=85,CLEAR and ARM or 0")
    script=script.replace("if v==10 then","""if v==10 and emu.getState().masterClock < ARM then
   -- RDY is raised before the server sees the request. In the old loop
   -- the subsequent clear of MCU_CMD loses the pending READDIR.
   ready=ARM
   log('lost',v)
 elseif v==10 then
   published=true
""")
    script=script.replace("if frame>135 then emu.stop(2) end","if frame==61 then log('stale',stale);emu.stop(0) end")
    script=script.replace("CLEAR",str(bool(clear)).lower()).replace("ARM",str(arm))
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        for f in ("cfg","10.out","menu.sfc"):(wd/f).write_bytes((ui/f).read_bytes())
        (wd/"menu.lua").write_text(script.replace("@ROOT@",wd.as_posix()))
        with (dest/"boot.log").open("wb") as log:
            subprocess.run([mesen,"--testRunner",wd/"menu.lua",wd/"menu.sfc","--timeout=30",
                    "--doNotSaveSettings","--enableStdout","--snes.port1.type=SnesController","--snes.disableFrameSkipping=true",
                    "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                    cwd=wd,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=45,check=True)
        for f in ("10.req","trace.csv","60.bin","60.rgb"):(dest/f).write_bytes((wd/f).read_bytes())
    trace=(dest/"trace.csv").read_text()
    stale=int(trace.split("stale,")[-1].split(",")[0])
    same=(dest/"60.rgb").read_bytes()==(ui/"60.rgb").read_bytes()
    print(clear,arm,stale,same,[s for s in trace.splitlines() if s.startswith(("request","lost"))],flush=True)
    assert (dest/"10.req").read_bytes()==(ui/"10.req").read_bytes()
    assert bool(stale)==("lost," in trace)==(not clear and arm>2504164)
    assert same==(not stale)
    return dict(clear=clear,ready=arm,stale=stale,same=same)

if __name__=="__main__":
    root=Path(sys.argv[1])
    results=[run(root,Path(sys.argv[2]),i,t) for t in (2100000,3300000) for i in (0,1)]
    (root/"menu.json").write_text(json.dumps(results))
