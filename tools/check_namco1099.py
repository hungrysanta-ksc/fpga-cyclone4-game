"""Linked ARM selection, debug verification, battery and full-state cold restore."""
import json,zlib
import check_cart1090 as c
from check_exrom1096 import startup
from check_cart_state1059 import state
from probe_namco1099 import OUT,PRIOR,GAMES,path

def check(mode, out=OUT, prior=PRIOR):
    src=out/mode/"link/src"
    item=startup(src/"obj-nes-100")
    new=c.Machine(src,c.fat16())
    old=c.Machine(prior/mode/"link/src",c.fat16())
    count=0
    for f in c.FOLDER.glob("*.nes"):
        data=f.read_bytes()
        if f in [path(k) for k in GAMES]:continue
        assert c.classify(new,data[:16],len(data))==c.classify(old,data[:16],len(data)),f
        count+=1
    item["unchanged"]=count
    print(mode,item,flush=True)
    for k in GAMES:
        raw=path(k).read_bytes()
        n=len(raw)-16
        assert c.classify(new,raw[:16],len(raw))==0x92
        ext=bytearray(raw[:16])
        ext[7]|=8
        ext[10]=0x70 if ext[6]&2 else 7
        assert c.classify(new,ext,len(raw))==0x92
        for i,mask in ((8,16),(10,1),(11,7),(12,1),(6,8)):
            h=ext.copy();h[i]^=mask
            assert not c.classify(new,h,len(raw))
        for i in (4,5):
            h=ext.copy();h[i]//=2
            assert not c.classify(new,h,16+h[4]*16384+h[5]*8192)
        for i,mask in ((6,4),(7,1),(8,2),(5,1),(4,1)):
            h=bytearray(raw[:16]);h[i]^=mask
            assert not c.classify(new,h,len(raw))
        assert not any(c.classify(new,raw[:16],len(raw)+i) for i in (-1,1))
        info=item[k]=dict(size=n,crc=f"{zlib.crc32(raw):08x}",extended_header_checked=True)
        info["state"]=state(0x92,zlib.crc32(raw),n,1649*8,root=out,mode=mode)
        if mode=="debug":
            assert c.debug_crc(raw,out,0x92)==1
            info["verified_blocks"]=n//512
        else:
            info["menu"]=c.run(0x92,out,1,raw=raw,image="/sd2snes/nes-n163.bi3",expected_prg_bytes=n//2,
                slot_replies=[bytes([0x92,0x82,0])+n.to_bytes(3,"big")]*2)
        print(mode,k,info,flush=True)
    return item

if __name__=="__main__":
    result={m:check(m) for m in ("debug","release")}
    (OUT/"arm.json").write_text(json.dumps(result,indent=2)+"\n")
