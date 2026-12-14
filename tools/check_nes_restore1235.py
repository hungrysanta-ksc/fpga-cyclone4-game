# SPDX-License-Identifier: MIT
"""Differential tests on both linked Thumb receivers, including rejected input."""
from collections import Counter
from arm_nes_offer1234 import Free, r, arm
from arm_nes_block1233 import Blocks
from unicorn.arm_const import UC_ARM_REG_R1, UC_ARM_REG_R3

# Same SRAM scratch and caller-owned struct in both M4 emulations. Compare
# the entire 8984B receiver, including failed state, error and token.
DATA=0x20030001
SIZE=8984
RASTER=3424


def compare(old,new,video,buses,timer,tick):
    images=[Free(image,video,timer,tick) for image in (old,new)]
    counts=Counter()
    def pair(label,state,token,body,ok):
        outputs=[]
        for c in images:
            c.uc.mem_write(r.RECEIVER,state)
            c.uc.mem_write(DATA,body)
            rc=c.invoke("nes_native165_packet",r.RECEIVER,token,DATA,len(body))
            outputs.append((rc,bytes(c.uc.mem_read(r.RECEIVER,SIZE))))
        a,b=outputs
        assert a[0]==b[0]==ok,(label,a[0],b[0],token)
        assert a[1]==b[1],(label,next(i for i in range(SIZE) if a[1][i]!=b[1][i]))
        counts[label]+=1
        return a[1]
    def flip(s,i,mask):
        return s[:i]+bytes([s[i]^mask])+s[i+1:]
    for g,bus in buses.items():
        c=images[0]
        c.invoke("nes_native165_reset",r.RECEIVER)
        state=bytes(c.uc.mem_read(r.RECEIVER,SIZE))
        first,groups,tail,raw,_=[rx[1:-2] for _,_,tx,rx in bus if tx[0]==209]
        token=(g-970)*5
        for i,body in enumerate((first,groups,tail,raw)):
            if i==1 and g==970:
                assert groups[12:14]==b"\xf9\x07" and groups[108:110]==b"\x40\x00"
                for j in range(8):
                    pair("bad_row",state,token+i,groups[:16+j]+b"\xff"+groups[17+j:],0)
                for j in (2,14,110,121):
                    pair("generation",state,token+i,flip(groups,j,1),0)
                for j in (112,123,244):
                    pair("obj_width",state,token+i,flip(groups,j,4),0)
                for j in (109,120,241):
                    pair("obj_order",state,token+i,flip(groups,j,2),0)
                for j in range(1,8):
                    pair("short_group",state,token+i,groups[:16+j],0)
                    pair("short_obj",state,token+i,groups[:123+j-1],0)
            if i==2 and g==970:
                assert tail[77:79]==b"\xfc\xb8" and tail[123:125]==b"\xfd\x07"
                objects=pair("objects",state,token+i,tail[:77],1)
                for n in (2,7,8,9,15,16,185,224,225):
                    for coarse in (28,29,30,31):
                        for fine in range(8):
                            addr=(fine<<12)|(coarse<<5)|0x81f
                            run=bytes([0xfc,n-1])+tail[79:81]+addr.to_bytes(8,"big")
                            pair("run" if n<=224 else "overflow",objects,token+i+1,run,int(n<=224))
                for j in range(8):
                    pair("bad_palette",state,token+i,flip(tail,127+j,64),0)
                before=pair("before_meta",state,token+i,tail[:-12],1)
                pair("split_meta",before,token+i+1,tail[-12:],1)
                for y in range(224):
                    off=RASTER+y*8+6
                    pair("raw_slot",flip(before,off,4 if y in (185,186) else 2),
                         token+i+1,tail[-12:],0)
            state=pair("live",state,token+i,body,1)
    return dict(counts=dict(counts),bytes=SIZE)


class Trace(Blocks):
    def count(self,uc,addr,size,user):
        x=self.active_block
        if x and addr==self.trace:
            tag=(uc.reg_read(UC_ARM_REG_R1)<<13)+uc.reg_read(UC_ARM_REG_R3)
            self.trace_costs.setdefault(x["n"],[]).append((tag,self.now()-x.get("last",x["packet"])))
            x["last"]=self.now()
        super().count(uc,addr,size,user)


def costs(image,video,bus,timer,tick):
    saved=arm.ELF
    try:
        arm.ELF=image
        c=Trace(video,timer,tick)
    finally:
        arm.ELF=saved
    c.trace=c.sym("nes_trace166_record")&~1
    c.trace_costs={}
    assert c.frame(970,bus,1800,"cs")
    out={}
    for b in c.results:
        n=b["n"]
        if n not in (251,183):continue
        parts=Counter()
        for tag,dt in c.trace_costs[n]:
            if tag>>13==2:k="obj"
            elif tag>>13==4:k="single"
            else:k={0xe005:"counts",0xf907:"rows",0xfd07:"palette",
                    0xfcb8:"run185",0xfc24:"run37",0xe004:"meta"}[tag]
            parts[k]+=dt
        parts["return"]=b["restore"]-sum(parts.values())
        assert parts["return"]>0
        out[n]=dict(parts)
    return out
