# SPDX-License-Identifier: MIT
"""Execute cold boot, direct STOP, 2 complete ARM generations, then migrate
or withdraw the modeled grant before the CPU's last check. No PC changes."""
from pathlib import Path
import os, re, shutil, struct, subprocess, sys, tempfile
from bridge_nes_resume1247 import install

HOOK="""
local migrating=false
local verifications=0
emu.addMemoryCallback(function()
 if not pair_ready then return 0 end
 verifications=verifications+1
 if not migrating then migrating=true;log("grant");return 167 end
 log("verify")
 return CASE2=="revoke" and 0 or 167
end,cb.read,0x41040d,0x41040d)
emu.addMemoryCallback(function()
 if migrating and CASE2=="stop" and verifications==2 then log("second_stop");return 128 end
end,cb.read,0x6001,0x6001)
local function finish_switch(pc)
 assert(migrating and verifications==2)
 local result=assert(io.open(BASE.."after.bin","wb"))
 for i=0,16383 do result:write(string.char(emu.read(0x10000+i,mt.snesWorkRam))) end
 for i=0,65535 do result:write(string.char(emu.read(i,mt.snesVideoRam))) end
 result:close()
 log(pc==0xa000 and "resume" or "fallback")
 emu.stop(0)
end
"""

def test(mesen,source,out,mode,rom,packet_count=97):
    out.mkdir()
    with tempfile.TemporaryDirectory() as temp:
        wd=Path(temp)
        for f in source.iterdir():
            if f.suffix in (".lua",".bin",".tsv"):shutil.copy(f,wd)
        (wd/"test.sfc").write_bytes(rom)
        rows=(wd/"arrivals.tsv").read_text().splitlines()
        rows=[r for r in rows if bytes.fromhex(r.split("\t")[0])[8]<=2]
        assert len(rows)==packet_count
        (wd/"arrivals.tsv").write_text("\n".join(rows)+"\n")
        text=(wd/"legacy.lua").read_text()
        text=text.replace("lastAck=string.char","if commits==2 then pair_ready=true end;lastAck=string.char")
        text=text.replace("if sent==#lag",f"if sent=={len(rows)} or sent==#lag")
        text=text.replace("if (rejected or index>TOTAL)","if rejected ")
        (wd/"legacy.lua").write_text(text)
        lua=(wd/"test.lua").read_text()
        lua=re.sub('BASE="[^"]+"',f'BASE="{wd.as_posix()}/"',lua)
        lua=lua.replace("local function watch(fn",HOOK+"local function watch(fn")
        lua=lua.replace("if started then return fn","if started and not migrating then return fn")
        lua=lua.replace(" if not (canceled and blank", " if migrating then return finish_switch(0x9b00) end\n if not (canceled and blank")
        lua=lua.replace("   assert(not direct)", "   if migrating then return finish_switch(pc) end\n   assert(not direct)")
        (wd/"test.lua").write_text(f'local CASE2="{mode}"\n'+lua)
        with (out/"mesen.log").open("wb") as log:
            p=subprocess.run([str(mesen),"--testRunner",str(wd/"test.lua"),str(wd/"test.sfc"),
                "--timeout=80","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=95,creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        for name in ("switch.log","passes.log","receipts.bin","pair.bin","after.bin","callback-error.txt","map-error.txt"):
            if (wd/name).exists():shutil.copy(wd/name,out/name)
    events=[line.split()[0] for line in (out/"switch.log").read_text().splitlines()]
    assert not p.returncode and events[:3]==["abort","blank","hdma_off"],events
    assert events[10:]==["entry","grant","verify"]+(["second_stop"] if mode=="stop" else [])+[
        "resume" if mode=="normal" else "fallback"],events
    a=(out/"receipts.bin").read_bytes()
    assert len(a)==packet_count*12 and a==(source/"receipts.bin").read_bytes()[:len(a)]
    # Unowned memory includes randomized power-on RAM. Check every
    # published byte using both SEAL lengths, before and after migration.
    a=(out/"pair.bin").read_bytes()
    b=(source/"pair.bin").read_bytes()
    after=(out/"after.bin").read_bytes()
    seals=[bytes.fromhex(r.split("\t")[0]) for r in rows if r.startswith("03")]
    assert len(seals)==2 and len(after)==81920
    for i,p in enumerate(seals):
        bg,obj=struct.unpack_from("<HH",p,16)
        assert 0<bg<=2048 and 0<obj<=1024
        slot=1-i
        for offset,n,dest in [(0,bg,slot*0x4000),(0x4000,obj,0x9000+slot*0x4000),
                              (0x5000,4096,0x8000+slot*0x4000)]:
            start=i*32768+offset
            expect=b[start:start+n]
            assert len(expect)==n and a[start:start+n]==expect
            assert after[16384+dest:16384+dest+n]==expect
            if n==4096:
                for j in (0,8192):
                    base=slot*4096+j
                    assert after[base:base+n]==expect
    print(mode,source.name,events[-1],flush=True)

if __name__=="__main__":
    mesen,src,out=map(Path,sys.argv[1:])
    out.mkdir()
    rom=install((src/"stop-6/test.sfc").read_bytes())
    for lead in (6,24):
        for mode in ("normal","revoke","stop"):
            test(mesen,src/f"stop-{lead}",out/f"{lead}-{mode}",mode,rom)
