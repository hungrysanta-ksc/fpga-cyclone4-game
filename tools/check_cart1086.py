"""Check header admission, SD selection, battery policy and paired quick slots."""
import json
from zlib import crc32
from check_surom1085 import (Machine, fat16, drive, classify, FOLDER, state, debug_crc, run)
from prepare_cart1086 import OUT, PREVIOUS, CARTS


def check(mode):
    baseline=Machine(PREVIOUS/mode/"link/src",fat16())
    current=Machine(OUT/mode/"link/src",fat16())
    prior=set()
    found=set()
    for path in FOLDER.glob("*.nes"):
        data=path.read_bytes()
        old=classify(baseline,data[:16],len(data))
        new=classify(current,data[:16],len(data))
        if old: prior.add(old)
        if new!=old:
            assert not old and new in (0x7e,0x7f),path
            found.add(new)
    assert found=={0x7e,0x7f}
    results={}
    for m,(board,suffix,stem,crc) in CARTS.items():
        raw=(FOLDER/(stem+".nes")).read_bytes()
        assert crc32(raw)==crc
        machine=Machine(OUT/mode/"link/src",drive(raw))
        machine.u.mem_map(0xe000e000,4096)
        assert classify(machine,raw[:16],len(raw))==board
        for pos,bit in ((4,1),(5,1),(6,2),(6,4),(6,8),(7,1)):
            h=bytearray(raw[:16])
            h[pos]^=bit
            assert not classify(machine,h,len(raw)),(m,pos,bit)
        for diff in (-1,1):
            assert not classify(machine,raw[:16],len(raw)+diff)
        machine.u.mem_write(0x0807fc00,b"0:/test.nes\0")
        assert machine.call("nes_menu_select_rom",0x0807fc00)==1
        image=bytes(machine.u.mem_read(machine.sym["nes_board_file"],24)).split(b"\0")[0].decode()
        assert image==f"/sd2snes/nes-{suffix}.bi3"
        result=dict(profile=board,crc=f"{crc:08x}",image=image)
        result["slot"]=state(board,crc,len(raw)-16,21264,root=OUT,mode=mode)
        print(mode,m,result,flush=True)
        if mode=="debug":
            assert debug_crc(raw,OUT,board)==1
            result["pages"]=(len(raw)-16)//256
        else:
            result["launch"]=run(board,OUT,1,raw=raw,image=image)
        results[str(m)]=result
        (OUT/f"{mode}-{m}.json").write_text(json.dumps(result,indent=2)+"\n")
    return {"prior_profiles":sorted(prior),"boards":results}


if __name__=="__main__":
    import sys
    for mode in sys.argv[1:] or ["debug","release"]:
        (OUT/f"arm-{mode}.json").write_text(json.dumps(check(mode),indent=2)+"\n")
