# SPDX-License-Identifier: MIT
"""Check the warm verifier against the independent 1259 image and both CPU phases."""
import json,sys
from pathlib import Path
from report_nes_init1259 import (ROOT,PREV,init,read,pressure,warm,board,early,shorten,protect,
    optimize,previous,cart,contents,spans,inspect,check_pages,digest,timeline,verify_tiles)
from build_nes_wait1260 import optimize as candidate,verifier,decode

REF=PREV.parent/"nes-window1259"

def stream(rom,expected):
    # Decode the wire stream independently, including d=1 overlap and
    # the high byte of every paired reference. No modulo at ROM end.
    end=int.from_bytes(rom[0xbe:0xc0],"little")-0x8000
    assert 0xe6<end<=0x13c0 and rom[0xbe:0xc0]==rom[0xd2:0xd4]
    p=0xe6
    def get():
        nonlocal p
        assert p<end
        p+=1
        return rom[p-1]
    out=bytearray()
    counts=[0]*18
    odd=short=0
    while p<end:
        flags=get()
        for i in range(8):
            if p==end:break
            v=get()
            if flags & (1<<i):
                n=2+v%16
                dist=1+(v//16 if n==2 else (v//16)*256+get())
                assert 1<=dist<=len(out)
                for _ in range(n):out.append(out[-dist])
                # Model LSR and a mandatory pair followed by DEC/BPL.
                start=n%2
                seen={0,1} if start else set()
                counter=(n-2)//2
                while counter>=0:
                    seen.update((start,start+1))
                    counter-=1
                    start+=2
                assert seen==set(range(n)) and start==n
                odd+=n%2
                short+=n<=4
            else:
                n=1
                out.append(v)
            counts[n]+=1
    assert out==expected and len(out)==6836
    return dict(bytes=end-0xe6,remaining=0x13c0-end,literals=counts[1],matches=sum(counts[2:]),
                short_2_to_4=short,odd=odd,by_length=counts,decoded=digest(out))

def compare(root,lead,delay,hashes):
    key=f"{delay}-{lead}"
    ref=REF/"edge"/key
    trial=root/"edge"/key
    before=spans(ref,hashes["old"])
    after=spans(trial,hashes["edge"])
    controls={}
    if delay==0:
        for mode in ("verify","poll","counter-verify"):
            controls[mode]=spans(root/mode/key,hashes[mode])
        assert controls["verify"]["retry_full_parts_ms"]["compare"]==after["retry_full_parts_ms"]["compare"]
        assert controls["poll"]["retry_full_parts_ms"]["compare"]==before["retry_full_parts_ms"]["compare"]
        assert after["retry_wait_ms"]<before["retry_wait_ms"]
    assert before["fields"]==after["fields"] and before["first_empty"]>after["first_empty"]
    for g in ("970","972"):
        def ready(f):
            start,_,due=map(int,(f/g/"overlap.txt").read_text().split())
            return due-start
        assert ready(ref)==ready(trial)
        verify_tiles(trial/g,ref/g,672 if g=="970" else 448)
    assert all(t["line"]<=246 and t["beam"][-1]<=236 for t in timeline(trial))
    delta={k:round(after[k]-before[k],4) for k in ("first_payload_ms","first_to_ack973_ms","retry_wait_ms")}
    print(lead,delay,delta,flush=True)
    return dict(before=before,after=after,controls=controls,delta_ms=delta)

def phase(root,lead,hashes):
    cases={delay:compare(root,lead,delay,hashes) for delay in (0,1000)}
    damage={}
    for mode,sites in (("fault",(0x2000,0x3ab3)),("match",(0x3aab,0x36db)),("literal",(0x2001,0x3002)),("short",(0x2014,0x205d))):
        d=root/f"edge/{mode}-{lead}"
        rows=inspect(d)
        for n,where in enumerate(sites,1):
            events=[(k,int(v)) for i,_,k,v in rows if int(i)==n]
            assert events.index(("damage",where))<events.index(("8000",0))<events.index(("first",0))
        damage[mode]=dict(offsets=sites,recovery=check_pages(d,hashes["edge"]))
    stop=read(root/f"stop-{lead}.json")
    assert stop.get("seam_delay_us",0)==(1000 if lead==24 else 0)
    assert all(0<stop[str(n)]<4096 for n in (0,1,7,8))
    assert len(stop["idle"])==2 and all(0<x["latched"]<x["halted"]<4096 for x in stop["idle"])
    direct=warm(lead,root/"final")
    ref=warm(lead,REF/"final")
    assert direct["intervals"]==68 and direct["last_ack"]==ref["last_ack"]
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct.update(first_delta_1259=direct["first_ack"]-ref["first_ack"],handoff_before_origin=-t)
    inputs=pressure(lead,ROOT)
    assert inputs["release"]<=35102
    return dict(input1252=inputs,direct=direct,delay_us=cases,stop=stop,damage=damage)

def report(root):
    hw=board(root/"fit01",lambda b:candidate(init(early(shorten(protect(optimize(previous(b))))))),
             lambda end:b"".join(verifier(end)))
    image=cart(contents(REF/"fit01/inputs"))
    hashes={mode:digest(candidate(image,mode)) for mode in ("edge","poll","verify","counter-verify")}
    hashes["old"]=digest(image)
    assert hashes["old"]==read(Path("analysis/nes-window1259.json"))["board"]["sha256"]
    assert hashes["edge"]==hw["sha256"]
    expected=decode(image)
    a,b=(stream(data,expected) for data in (image,candidate(image)))
    assert b["matches"]<a["matches"]
    arm=read(Path("analysis/nes-window1258.json"))
    assert digest((PREV/"link01/candidate/firmware.stm").read_bytes())==arm["flash"]["sha"]
    assert (PREV/"link-pins.json").read_bytes()==(ROOT/"link-pins.json").read_bytes()
    for delay in (0,1000):
        io=read(PREV/f"fast/sd{delay}/arm.json")
        assert io["receipts"]==198 and not io["warning"]
        assert io["mail"]==arm["mail"]==["7a00ff","7a07f801fe"]
        assert io["menu_crc32"]==arm["menu_crc32"]=="0xc014b571"
    result=dict(scope="Mesen receiver, fixed 1258 ARM timing, input trace and menu command reused. No physical SD, BASE scanout or FPS.",
                board=hw,hashes=hashes,old_stream=a,new_stream=b,mail=arm["mail"],menu_crc32=arm["menu_crc32"],
                phases={lead:phase(root,lead,hashes) for lead in (6,24)})
    Path("analysis/nes-window1260.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
