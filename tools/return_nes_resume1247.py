# SPDX-License-Identifier: MIT
"""Two ARM full generations -> 65816 migration -> 69 direct generations.
The $41040d grant is an explicit model input, not present in the 1246 fit.
"""
from pathlib import Path
import sys, runpy, shutil, re
import board_nes_resident1245 as board
from bridge_nes_resume1247 import install

W=Path("../probes/nes-window1247")
original=board.normal
# At least one field after the real 2nd ACK. Keep video phase by shifting
# the input schedule in whole even fields, not by retiming individual DMAs.
ORIGIN=357366*46

def migration(stream, cold_schedule=None):
    queue=stream.queue
    instrument=stream.instrument
    original(stream)
    def stage(self,wd,lead):
        # No live permit pin in this CPU replay. The final report checks RTL separately.
        queue(wd,lead)
        self.audit=(audit/f"switch-{lead}.log").resolve()
        src=W/f"cpu07/stop-{lead}"
        for suffix in (1,2):
            for name in ("map","tiles","colors636","expected"):
                path=src/f"{name}-{suffix}.bin"
                shutil.copy(path,wd/path.name)
        rows=(src/"arrivals.tsv").read_text().splitlines()
        rows=[r for r in rows if bytes.fromhex(r.split("\t")[0])[8]<=2]
        (wd/"arrivals.tsv").write_text("\n".join(rows)+"\n")
        text=(src/"legacy.lua").read_text()
        text=text.replace("lastAck=string.char","if commits==2 then pair_ready=true end;lastAck=string.char")
        text=text.replace("if sent==#lag","if sent=="+str(len(rows))+" or sent==#lag")
        text=text.replace("if (rejected or index>TOTAL)","if rejected ")
        if cold_schedule:text=cold_schedule(text)
        (wd/"legacy.lua").write_text(text)
        f=wd/"test.sfc"
        f.write_bytes(install(f.read_bytes()))

        f=wd/"side.lua"
        t=f.read_text()
        assert "for i=1,1056 do emu.write" in t
        t=re.sub(r"for i=1,1056 do emu.write.*","",t)
        f.write_text(t)
        # Validate the first direct payload against the second ARM table.
        p=(wd/"queue.bin").read_bytes()[8:45]
        assert p[16:]==(src/"pair.bin").read_bytes()[0xe500:0xe515]
    def script(self,raw):
        t=instrument(self,raw)
        begin=t.index("for bank=1,0,-1 do")
        end=t.index("local bank,start",begin)
        seed=t[begin:end].replace("fill(","match(")
        t=t[:begin]+"""local function check_pair()
"""+seed+"end\n"+t[end:]
        t=t.replace("local function now()return emu.getState().masterClock end",
                    f"local function now()return emu.getState().masterClock-{ORIGIN} end")
        t=t.replace("side.started(math.max(now(),start))",f"side.started(math.max(now(),start)+{ORIGIN})")
        t=t.replace("  if done then return end","  if not direct or done then return end")
        t=t.replace("local function bind(kind,a,b,fn)", """
local direct,moving=false,false
emu.addEventCallback(function() if emu.getState().frameCount>160 then emu.stop(1) end end,emu.eventType.endFrame)
local log=assert(io.open(AUDIT,"w"))
local function phase(s) log:write(s," ",now(),"\\n");log:flush() end
local function watch(fn,...)
 emu.addMemoryCallback(function(...)if not direct and not moving then return fn(...) end end,...)
end
local function event(fn,...)
 emu.addEventCallback(function(...)if not direct and not moving then return fn(...) end end,...)
end
assert(loadfile(BASE.."legacy.lua"))(BASE,watch,event)
emu.addMemoryCallback(function()
 if pair_ready then
  if not moving then phase('granted') end\n  moving=true;return 0xa7
 end
 return 0
end,cb.read,0x41040d,0x41040d)
for _,pc in ipairs({0x8000,0x7e2000,0xa000,0x9b00})do
 emu.addMemoryCallback(function()
  log:write(pc," ",now(),"\\n");log:flush()
  if pc==0xa000 then
   assert(pair_ready and moving and not direct)
   direct=true
  end
 end,cb.exec,pc,pc)
end
local function bind(kind,a,b,fn)""")
        t=t.replace(" g,bank,scan,n="," if not g then check_pair() end\n g,bank,scan,n=")
        assert 'if not g then check_pair()' in t

        import json
        return f"local AUDIT={json.dumps(self.audit.as_posix(),ensure_ascii=False)}\nDMA_CLOCK_ORIGIN={ORIGIN}\n"+t
    stream.instrument=script
    stream.queue=stage

if __name__=="__main__":
    board.normal=migration
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        audit=Path(tmp)
        try:runpy.run_module("replay_nes_list1240",run_name="__main__")
        finally:
            for f in audit.glob("switch-*.log"):shutil.copy(f,Path(sys.argv[1])/f.name)
