"""Exercise both linked images, including the new save geometry."""
import json,zlib
import check_cart1090 as c
from check_exrom1096 import startup
from check_cart_state1059 import state
from prepare_jump1098 import OUT,PRIOR
from probe_exrom1086 import games

def check(mode):
    src=OUT/mode/"link/src"
    item=startup(src/"obj-nes-100")
    new=c.Machine(src,c.fat16())
    old=c.Machine(PRIOR/mode/"link/src",c.fat16())
    path=games()["jump2"]
    raw=path.read_bytes()
    assert c.classify(new,raw[:16],len(raw))==0x91
    count=0
    for f in c.FOLDER.glob("*.nes"):
        if f==path:continue
        data=f.read_bytes()
        assert c.classify(new,data[:16],len(data))==c.classify(old,data[:16],len(data)),f
        count+=1
    item["unchanged"]=count
    for i,mask in ((6,4),(8,16),(10,1),(11,1),(5,1)):
        h=bytearray(raw[:16]);h[i]^=mask
        assert not c.classify(new,h,len(raw))
    assert not any(c.classify(new,raw[:16],len(raw)+i) for i in (-1,1))
    print(mode,item,flush=True)
    item["state"]=state(0x91,zlib.crc32(raw),len(raw)-16,5857*8,root=OUT,mode=mode)
    if mode=="debug":
        assert c.debug_crc(raw,OUT,0x91)==1
        item["verified_blocks"]=2048
    else:
        item["menu"]=c.run(0x91,OUT,1,raw=raw,image="/sd2snes/nes-ex5r.bi3",expected_prg_bytes=1048576,slot_replies=[bytes.fromhex("918200100000")]*2)
    return item

if __name__=="__main__":
    result={m:check(m) for m in ("debug","release")}
    (OUT/"arm.json").write_text(json.dumps(result,indent=2)+"\n")
