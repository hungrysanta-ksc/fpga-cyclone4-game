# SPDX-License-Identifier: MIT
"""Execute the actual 65816 map reader through receipt, STOP and empty OAM."""
from play_nes_empty1269 import LUA,cart,contents,Path,sys,tempfile,subprocess

def play(root,mesen,count,lose):
    rom=bytearray(cart(contents(root/"fit01/inputs")))
    # Enter the locked batch at $a0fa. Assume one known tile & two
    # initialized WRAM mirrors. The cartridge register model is scripted.
    init=bytearray.fromhex("78 18 fb c2 30 a2 ff 1f 9a a9 00 00 5b")
    for adr,val in [(0x46,3),(0x44,1),(0x48,0),(0x4c,0),(0x74,0),(0x94,1),(0x4f,0),(0x5a,0),
                    (0x20,0x4000),(0x22,0x7e),(0x24,0x5000),(0x26,0x7e),
                    (0xaa,0),(0xae,0x1400),(0x4340,0x1801),(0x4342,0xa000),(0x4344,0x42)]:
        init+=b"\xa9"+val.to_bytes(2,"little")+b"\x8d"+adr.to_bytes(2,"little")
    init+=bytes.fromhex("a9 00 00 8f 00 40 7e 8f 00 50 7e")
    if lose==2:init+=bytes.fromhex("a9 00 01 8f 00 50 7e")
    init+=bytes.fromhex("e2 20 a9 80 8d 15 21 8d 00 21 c2 20 4c fa a0")
    assert rom[0x20fa:0x20fe]==bytes.fromhex("af000441")
    rom[:len(init)]=init
    rom[0x7ffc:0x7ffe]=b"\x00\x80"
    code=LUA.replace("local n=0","""local n=0
local received=false
hook(op.read,0x410400,0x41040b,function(a)
 local v=({3,1,0,0,COUNT,0})[1+(a%16)//2]
 return (v>>(8*(a%2)))&255
end)
hook(op.read,0x410000,0x4103ff,function(a)
 trace("map",a-0x410000)
 if a==0x410200 or a==0x410300 then return 87 end
 return 0
end)""").replace("if a==0x606b then","""if a==0x606a then
   assert(v==1 and not received)
   received=true
   trace("receipt",v)
 elseif a==0x606b then""").replace("if a==0x6060 or","if a==0x6060 and received and LOSE then return 0 end\n if a==0x6060 or")
    name=f"map-{count}-{lose}"
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        (wd/"test.lua").write_text(code.replace("ROOT",wd.as_posix()).replace("NOW","0").replace("PRIOR","0").replace("BAD","0").replace("COUNT",str(count)).replace("LOSE",str(bool(lose)).lower()))
        (wd/"test.sfc").write_bytes(rom)
        with (root/(name+".log")).open("wb") as log:
            subprocess.run([mesen,"--testRunner",wd/"test.lua",wd/"test.sfc","--timeout=15","--doNotSaveSettings","--enableStdout","--debug.scriptWindow.allowIoOsAccess=true"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        trace=(wd/"check.txt").read_text()
        (root/(name+".txt")).write_text(trace)
        print(name,trace.strip().replace("\n"," / "),flush=True)
        assert trace.count("receipt 1")==int(lose!=2) and trace.strip().endswith("abort" if lose else "ack")
        assert [int(r.split()[-1]) for r in trace.splitlines() if " map " in r]==[0,1,256,257,512,768,768]*count
        if not lose:assert 225<=int(trace.splitlines()[-1].split()[1])<=246

if __name__=="__main__":
    for n in (0,1):
        for loss in range(2+n):play(Path(sys.argv[1]),Path(sys.argv[2]),n,loss)
