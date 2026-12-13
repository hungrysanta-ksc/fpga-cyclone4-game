# SPDX-License-Identifier: MIT
"""Reconcile speculative FPGA slot results and replay their actual issue times."""
import argparse
import shutil
import tempfile
import struct
from pathlib import Path

from capture_nes_stream1206 import P, TB
from test_nes_residency1205 import hw, HISTORY, FILTER, BENCH, RTL
from report_nes_split1204 import scene, load_pages, rows, TB as SPLIT


def collect(src):
    pages,oracle,h=load_pages(P)
    writes,needed,side=scene(P,oracle,h)
    assert pages==oracle
    current=bytearray(4096)
    frames={}
    buf=(P/"nes-slot1201/candidate-slots.bin").read_bytes()
    pos=0
    for line in (src/"stream.txt").read_text().splitlines():
        code,*data=line.split()
        nums=list(map(int,data))
        if code=="B":
            g,=nums
            assert g==905+len(frames)
            slots=[2048]
            commands=[(0,2,0,0,0)]
            seen=set()
            positions=set()
            times=[]
            objs=bytearray(544)
            objs[1:512:4]=bytes([240])*128
            n=0
        elif code in ("M","O"):
            at,addr,value,tag,issue,*extra=nums
            obj=int(code=="O")
            if obj:
                assert addr==n
                n+=1
                struct.pack_into("<I",objs,4*addr,value)
                s=(value>>16)&255
                mask,=extra
            else:
                assert addr not in positions
                positions.add(addr)
                struct.pack_into("<H",current,addr*2,value)
                times.append(at)
                s=value&1023
                mask=255
            slots.append(s+1024*obj)
            key=(obj,s)
            assert issue==(key not in seen)
            seen.add(key)
            if issue:
                commands.append((at,obj,s,tag,mask))
        else:
            assert code=="E"
            last,seal,done,depth=nums
            assert len(times)==957 and last<=seal<=done and depth<=128
            assert current==pages[g] and objs==side[g][1],g
            if g>=907:
                gen,size=struct.unpack_from("<HH",buf,pos)
                assert gen==g and slots==list(struct.unpack_from(f"<{size}H",buf,pos+4)),g
                pos+=4+2*size
            for at,k,s,t,m in commands:
                exact,_=needed[g][int(k==1),s]
                assert exact[:3]==(k,t,m)
                assert exact[3:19]==tuple(i//2 if k!=2 else 0 for i in range(16))
                assert exact[19:]==(65535,)*8
            frames[g]=(commands,bytes(current),bytes(objs),[last,seal,done,depth,times[0],times[-1]])
    assert list(frames)==list(pages) and pos==len(buf)
    return frames,needed


def simulate(out,questa,src):
    frames,needed=collect(src)
    out.mkdir()
    board=P/"nes-board1194/fit08/inputs"
    with tempfile.TemporaryDirectory(prefix="issue1206-") as tmp:
        wd=Path(tmp)
        def sim(tool,args,name):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(name+".log"),600)
        with (wd/"demands.txt").open("w") as f:
            for g,(commands,_,_,_) in frames.items():
                print(1,g,g%2,len(commands),file=f)
                for at,k,s,t,m in commands:
                    _,payload=needed[g][int(k==1),s]
                    print(at,k,s,t,m,len(payload),*payload,file=f)
        for fname,i in (("pages.bin",1),("objects.bin",2)):
            (out/fname).write_bytes(b"".join(row[i] for row in frames.values()))
        shutil.copy(out/"pages.bin",wd)
        shutil.copy(P/"nes-board1183/tiles02/chr.hex",wd)
        code=hw.BENCH.read_text()
        shared=code[code.index(" wire tv, tr"):code.index(" reg [23:0] address=")]
        shared=shared[:shared.index("`ifdef LIVE1166")]+shared[shared.index("`endif")+6:]
        shared=hw.once(shared,".plan_alt_mask(8'd0),.plan_alt_tags(112'd0)",
                       ".plan_rows(rows),.plan_mask(mask),.plan_alt_mask(altmask),.plan_alt_tags(alt)")
        (wd/"source.svh").write_text(shared)
        # Preserve the arbitration schedule in long idle gaps. No descriptor
        # pending, at least 442 clocks of live CPU traffic before next issue.
        # Memory phase is sampled at two offsets, not a continuous board run.
        b=BENCH.read_text()
        b=hw.once(b,"integer fd,","integer arrival,skip,delta;integer fd,")
        b=hw.once(b,"base=core_cycles;","skip=0;base=core_cycles;")
        a=b.index("    if($fscanf(fd,",b.index("for(j=0;j<count"))
        z=b.index("    for(i=0;i<len",a)
        b=b[:a]+'''    if($fscanf(fd,"%d %d %d %d %d %d",arrival,k,s,t,m,len)!=6)$fatal(1,"short plan");
    if($test$plusargs("PACKED"))arrival=0;
    delta=arrival-(core_cycles-base+skip);
    if(delta>663)skip=skip+221*((delta-442)/221);
    while(core_cycles-base+skip<arrival)tick();
    $fdisplay(timefd,"%0d %0d %0d %0d",g,j,arrival,core_cycles-base+skip);
    plan_kind=k;plan_slot=s;plan_tag=t;mask=m;altmask=0;alt=0;
    rows=k==2?48'd0:48'hff6b646d2240;
'''+b[z:]
        b=hw.once(b,"integer arrival,","integer timefd;initial timefd=$fopen(\"timing.txt\",\"w\");integer arrival,")
        b=hw.once(b,"core_cycles-base);","core_cycles-base+skip);")
        b=hw.once(b,"core_cycles-base,","core_cycles-base+skip,")
        b=hw.once(b,"repeat(50) #","repeat(1000) #")
        (wd/BENCH.name).write_text(b)
        trace=hw.once(SPLIT.read_text(),"integer cycles=0",'integer logfd; initial logfd=$fopen("map.txt","w");\n integer cycles=0')
        trace=hw.once(trace,"seen[address]<=1;",'''seen[address]<=1;
     if(stride==1 && !cold)
       $fdisplay(logfd,"%0d %0d %05x %05x %0d",stride,g,record,expected,chunk_end);''')
        (wd/SPLIT.name).write_text(trace)
        files=[board/(name+".sv") for name in hw.MODULES[:4]]+[FILTER,RTL]
        for f in files:
            shutil.copy(f,wd)
        sim("vlib",["work"],"library")
        sim("vlog",["-sv","+define+LIVE1166",*(p.name for p in files),BENCH.name,SPLIT.name],"compile")
        assert "PASS1204" in sim("vsim",["-c","split1204_tb","-do","run -all; quit -f"],"map")
        assert HISTORY.read_bytes()==(wd/"results.txt").read_bytes()
        shutil.copy(wd/"map.txt",out)
        for lead,ps in ((6,3500),(24,0),(106,3500),(124,0)):
            msg=sim("vsim",["-c","residency1205_tb",f"-gPHASE_PS={ps}",*(["+PACKED"] if lead>100 else []),
                            "-do","run -all; quit -f"],f"tiles{lead}")
            assert "PASS1205" in msg
            shutil.copy(wd/"tiles.txt",out/f"tiles{lead}-1.txt")
            shutil.copy(wd/"timing.txt",out/f"timing{lead}.txt")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("out","questa","capture"):
        parser.add_argument(key,type=Path)
    a=parser.parse_args()
    simulate(a.out,a.questa,a.capture)
