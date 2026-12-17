# SPDX-License-Identifier: MIT
"""Drive first-generation SPI pins at linked foreground arrival times after E0.

This bounded prefix ends at the first confirmed COMMIT, not a display test
for 971..975. Keep the ordinary output and NES clocks running throughout.
"""
import sys,tempfile,re
from pathlib import Path
import test_nes_restore1235 as test
from report_nes_offer1234 import ROOT as CONTROL,base,chain,old,monitor,r,v
import arm_nes_offer1234 as o

ROOT=test.ROOT
BASE=CONTROL/"link03/candidate/image.elf"
ELF=ROOT/"link02/candidate/image.elf"


class Journal(o.Free):
    def __init__(self,*args):
        self.pins=[]
        super().__init__(*args)
    def write(self,uc,kind,addr,size,value,user):
        if addr==0x40020018 and value==1<<20:
            t=(self.now()+(self.tick if self.point=="cs" else 0))
            self.pins.append((len(self.transactions),self.bus[0][2][0],(t*11904+46559)//46560-self.origin))
        super().write(uc,kind,addr,size,value,user)


def issue(image,p):
    o.ROOT=ROOT
    o.BASE,o.ELF=BASE,ELF
    o.bind()
    s=CONTROL/"chain03"
    with tempfile.TemporaryDirectory() as d:
        data=chain.split(s,Path(d),p)
        a=CONTROL.parent/"nes-window1233"/s.name
        partial=r.together(a,p,chain.split(a,Path(d),p)[-1])[0][970][10][2:]
    timer,ticks=v.irq_profile()
    buses,_=r.together(s,p,data[-1])
    bus=buses[970]
    video,_=old.produce(data[1])
    origin=base.measurements(s,p)[970][1]
    states=monitor(s,p,buses)[970]
    lags=[(e[2]-bus[i][1],e[4]) for e,i in zip(states[2:],(12,15,20),strict=True)]
    c=Journal(image,video,3*timer+24,3*max(ticks)+24)
    turn=c.measure(bus,partial,origin,data[1][970][21][0]-origin,
                   states[1][2]-origin,states[1][4],1800,"none",lags)
    # No pin after E0 is scheduled by the ready signal. A stale or early
    # reply will invalidate the transaction sequence during replay.
    return c.pins[8:],bus,turn,origin,video


def inputs(wd,b):
    test.inputs(wd,b)
    pins=issue(IMAGE,6)[0]
    assert len(pins)==18 and pins==issue(IMAGE,24)[0]
    dispatch="\n".join(f"         {j}:begin if(op!={op})$fatal(1,\"opcode\"); until32({t}); end"
                       for j,op,t in pins)
    p=wd/"sram1211_input.svh"
    patch=test.prior.block.prior.parent.prior.patch
    s=patch(p.read_text(),
        (" task automatic io32", " integer next35=8; bit issue35=0;\n task automatic io32"),
        ("     start14=cycles;\n     xfer14(op,len,arg);","""     if(issue35)begin
       case(next35)
"""+dispatch+"""
         default:$fatal(1,"extra transfer");
       endcase
       next35++;
     end
     start14=cycles;
     xfer14(op,len,arg);"""),
        ("if(tries26==3)service28(3);","if(tries26==3)begin service28(3);issue35=1;end"),
        ("until32(249600+tries26","if(!issue35)until32(249600+tries26"),
        ("repeat(1792)@(negedge clk);\n         io32","if(!issue35) repeat(1792)@(negedge clk);\n         io32"),
        ("else repeat(1664)","else if(!issue35)repeat(1664)"),
        ("else repeat(wait33","else if(!issue35)repeat(wait33"),
        ('     $display("PIN1226 %d %d",count26,cycles);',"""     if(next35!=26 || out_fault || retired28!=1 || receiver_fault)$fatal(1,"prefix failed");
     $fclose(logfd);
     $display("PASS1223 game prefix 970 only confirmed %0d",cycles);
     $finish;"""))
    s=s.replace("repeat(1280)@(negedge clk);","if(!issue35)repeat(1280)@(negedge clk);")
    p.write_text(s)


def validate(name,image,p):
    folder=ROOT/name
    pins,ref,model,origin,video=issue(image,p)
    log=(folder/f"game-{p}.log").read_text()
    assert "Errors: 0," in log and "PASS1223 game prefix 970 only" in log
    with tempfile.TemporaryDirectory() as d:
        live=chain.split(folder,Path(d),p)
        before=chain.split(CONTROL/"chain03",Path(d),p)
    bus=r.together(folder,p,live[-1],subset=[970])[0][970]
    assert len(bus)==26 and bus[:8]==ref[:8]
    assert live[0][970]==before[0][970] and live[4][970]==before[4][970]
    assert [w for _,w in live[1][970]]==[w for _,w in before[1][970]]
    assert [z[2:] for z in bus[11:-1]]==[z[2:] for z in ref[10:-1]]
    for j,op,t in pins:
        assert bus[j][2][0]==op and bus[j][0]-origin==t,(p,j,op,t,bus[j][0]-origin)
    seals=[int(x) for x in re.findall(r"^# OFFER1234 (\d+) ",log,re.M)]
    samples=[tuple(map(int,m.split())) for m in re.findall(r"^# SAMPLE1234 ([0-9 ]+)$",log,re.M)]
    margins=[]
    for (a,u,tx,rx),(edge,seq,n,valid) in zip((z for z in bus if z[2][0]==208),samples,strict=True):
        assert a<edge<u and v.crc(rx[1:7],8)==rx[7]
        assert seq==int.from_bytes(rx[3:5],"big") and n==int.from_bytes(rx[5:7],"big")
        assert valid==rx[2]&1
        if valid:
            assert seq==len(margins) and seals[seq]<edge
            margins.append(edge-seals[seq])
    assert len(margins)==5 and samples[-1][1]==5 and samples[-1][-1]==0
    timer,ticks=v.irq_profile()
    class Fixed(o.Free):
        write=o.Run.write
    c=Fixed(image,video,3*timer+24,3*max(ticks)+24)
    # Drive the regular runtime with all 26 measured replies including
    # the additional blank and the actual partial next-generation prefix.
    assert c.frame(970,bus,1800,"none")
    d2=bus[-2][1]-origin
    assert abs(d2-model["sensitivity"]["last_d2"])<=1
    return dict(ready_margins=margins,commit=live[3][970]-origin,
                d2=d2,confirmed=bus[-1][1]-origin,transactions=len(bus))


if __name__=="__main__":
    IMAGE={"free34":BASE,"free35":ELF}[Path(sys.argv[1]).name]
    tb=test.prior.block.prior.parent.prior
    tb.ROOT=ROOT
    tb.ELF=test.prior.block.prior.parent.ELF
    tb.inputs=inputs
    tb.run()
