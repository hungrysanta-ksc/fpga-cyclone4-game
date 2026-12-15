# SPDX-License-Identifier: MIT
"""Reconcile live packets with slot-independent reference, replay fitted LoROM."""
import json,sys,math
from pathlib import Path
import board_nes_resident1245 as board
from replay_nes_residency1205 import tilelist

split=board.split
P=split.prev.P

def word(b,i):
    return int.from_bytes(b[i:i+2],"little")


def verify(folder,trace,pages,side,needed,first=905,count=3):
    data=trace.read_text()
    groups=[[] for _ in range(count)]
    for line in data.splitlines():
        p,bulk=map(bytes.fromhex,line.split("\t"))
        serial=int.from_bytes(p[4:8],"little")
        assert 1<=serial<=count and word(p,8)==serial
        rows=groups[serial-1]
        assert word(p,2)==len(rows) and len(p)==16+word(p,12)
        rows.append((p,bulk))
    retained={}
    cold={}
    for gen,rows in enumerate(groups,1):
        g=gen+first-1
        assert rows[0][0][0]==1 and rows[-1][0][0]==3
        assert rows[0][0][18]==(gen-1)%2
        v=[bytearray() for _ in range(6)]
        slots={}
        for p,bulk in rows[1:-1]:
            k=p[1]
            assert word(p,10)==len(v[k])
            if k<2:
                n=16<<k
                assert p[0]==7 and len(bulk)%n==0 and 0<len(bulk)<=224
                for off in range(0,len(bulk),n):
                    slots[k,(len(v[k])+off)//n]=(None,bulk[off:off+n])
                v[k]+=bulk
            else:
                assert not bulk and p[0]==2
                v[k]+=p[16:]
        end=rows[-1][0]
        assert [word(end,16+2*i) for i in range(6)]==list(map(len,v))
        # A cold allocator need not reproduce the retained slot number.
        # Compare every attribute and every indexed CHR byte in its place.
        used=set()
        def check(k,old,new):
            assert slots[k,new][1]==needed[g][k,old][1],(g,k,old,new)
            used.add((k,new))
        assert len(v[2])==4096
        for at in range(0,4096,2):
            x=word(pages[g],at);y=word(v[2],at)
            if first!=905 and y==0:
                assert x==0 and slots[0,0][1]==bytes(16)
                used.add((0,0))
                continue
            assert x>>10==y>>10
            check(0,x&1023,y&1023)
        pal,oam,hd=side[g]
        assert pal==v[3] and len(oam)==len(v[4])==544
        for j,(x,y) in enumerate(zip(oam,v[4])):
            if j<512 and j%4==2 and (1,x) in needed[g]:check(1,x,y)
            else:assert x==y
        retained.update(needed[g])
        if first==905:
            assert used==set(needed[g]) and pages[g]==v[2] and oam==v[4]
            for key,(_,value) in slots.items():
                assert retained[key][1]==value,(g,key)
        else:
            for key in set(slots)-used:
                assert cold.get(key)==slots[key],(g,key)
            cold.update(slots)
        packed=hd[:1121]+b"".join(hd[i:i+2] for plane in range(3) for row in range(2)
                         for i in range(1121+plane*16+2*row,3169,64))+hd[3169:]
        assert v[5]==packed
        for name,value in [("map",v[2]),("colors636",pal+v[4]),("expected",hd)]:
            (folder/f"{name}-{gen}.bin").write_bytes(value)
        with (folder/f"tiles-{gen}.bin").open("wb") as f:tilelist(f,0,slots)
    (folder/"arrivals.tsv").write_text(data)


def run(out,mesen,arm,bus,rtl):
    trace=bus/"egress.tsv"
    assert trace.read_text()==(arm/"arrivals.tsv").read_text()
    def charges(*_):
        costs=json.loads((arm/"cycles.json").read_text())
        return [math.ceil(21477272*((length+40)*8/2625000+instructions*3/84000000))
                for length,instructions in costs]
    board.pace.schedule=charges
    split.segments=lambda wd,*args:verify(wd,trace,*args)
    capture=split.capture
    def live(wd):
        capture(wd)
        f=wd/"legacy.lua"
        s=f.read_text().replace("g-905","g-1")
        # The packed CPU uses CMP #$0181. Use the same bounded tile
        # allowance as the existing 912 monitor; still verify both DMA
        # endpoints, the beam, descriptor, accepted bytes and VRAM.
        s=split.prev.once(s,"i<tail or n<=160",
            "i<tail or n<=160 or (n<=384 and beam685 and beam685.line>=225 and beam685.line<=252 and beam685.frame==emu.getState().frameCount)")
        s=s.replace("local expected=file('map-'..pw(8)", """if pw(8)==2 then
    local snap=assert(io.open(ROOT..'/pair.bin','wb'))
    for i=0,65535 do snap:write(string.char(rd(0x10000+i))) end
    for i=0,65535 do snap:write(string.char(emu.read(i,emu.memType.snesVideoRam))) end
    snap:close()
   end
   local expected=file('map-'..pw(8)""")
        f.write_text(s)
    split.capture=live
    previous=split.prev.run
    def stop_only(dest,exe,modes,leads,rom):
        previous(dest,exe,["stop"],leads,rom)
    split.prev.run=stop_only
    board.check(out,mesen,arm,bus,rtl,"warm")
    for lead in (6,24):
        folder=out/f"stop-{lead}"
        assert (folder/"receipts.bin").read_bytes()==(arm/"receipts.bin").read_bytes()


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
