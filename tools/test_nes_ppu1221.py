# SPDX-License-Identifier: MIT
"""Replay verified render pairs and blanking CPU/DMC operations at the shared port."""
from pathlib import Path
from collections import defaultdict
import sys, tempfile, shutil, json
from test_nes_local1220 import demands, P, TB, hw
from report_nes_local1220 import rows, ROOT
from trace_nes_ppu1221 import sha, ROM_SHA

W=P/"nes-window1221"
GEOM=P/"nes-geometry230"


def inputs(wd,game,log,tail=False):
    assert sha(game)==ROM_SHA
    body=game.read_bytes()[16:]
    prg,chrdata=body[:262144],body[262144:]
    assert chrdata==bytes.fromhex((P/"nes-board1183/tiles02/chr.hex").read_text())
    for name,data in (("prg",prg),("chr",chrdata)):
        (wd/(name+".hex")).write_text(data.hex("\n"))
    frames={r[0]:r[1] for r in rows(GEOM/"capture02/frames.tsv")}
    source=defaultdict(dict)
    # Mesen reports instruction starts one cycle before fetch. Data bus
    # callbacks on the same cycle have priority. Never grant on unobserved
    # operand cycles or sprite DMA, writes, DMC, or unverified CPU addresses.
    for g,c,y,x,k,a,v,p,d,n in rows(log):
        if y<(232 if tail else 240):
            continue
        assert 905<=g<=975 and 232<=y<=260
        if k==3 or p<0:
            continue
        assert prg[p]==v and a>=0x8000
        delta=1 if k==1 else 0
        dot=y*341+x+2*delta
        t=(dot-2644)*4
        assert abs((dot-240*341)-(c+delta-frames[g])*3)<6
        role=2 if k==2 and a==d and n>0 else 1
        if (c+delta) not in source[g] or k==2:
            source[g][c+delta]=(t,p,role,v)
    counts={}
    with (wd/"pairs.txt").open("w") as pairs,(wd/"cpu.txt").open("w") as cpu:
        for g in range(905,976):
            seq=list(source[g].values())
            assert all(b[0]-a[0]>=12 for a,b in zip(seq,seq[1:]))
            print(g,len(seq),file=cpu)
            for entry in seq:
                print(*entry,file=cpu)
            signals=(GEOM/f"rtl02/frame{g}.hex").read_bytes().splitlines()
            samples=[]
            for dot in range(2644,232*341+1):
                x=int(signals[dot],16)
                if x>>54&3==3 and (x>>49&1 or x>>51&1 and x>>53&1):
                    a=x&131071
                    assert a&8==0
                    samples.append(((dot-2644)*4,a,chrdata[a]+256*chrdata[a+8]))
            if tail:
                # Supplemental tail replay. Preserve first insertion order,
                # remove duplicate pairs. No queries served before seal.
                unique=dict((a,v) for _,a,v in samples)
                samples=[(272+36*i,a,v) for i,(a,v) in enumerate(unique.items())]
                assert samples[-1][0]<48000
            print(g,len(samples),file=pairs)
            for entry in samples:
                print(*entry,file=pairs)
            counts[g]=[len(samples),len(seq),sum(x[2]==2 for x in seq)]
    return counts


def bench(tail=False):
    s=(TB/"local1220_tb.sv").read_text()
    def sub(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    s=s[:s.index(" wire core_request=")]+(TB/"ppu1221.svh").read_text()+s[s.index(" nes_direct206 dut"):]
    sub(".cap_start(1'b0),.cap_seal(1'b0),.cap_sample(1'b0),.cap_generation(gen),.cap_address(18'd0),.cap_data(8'd0)",
        """.cap_start(playing ? tick==0 : inject && tick==FIRST-500),.cap_seal(playing ? tick>=305881 : inject),
        .cap_sample(sample && ppu_ok && !(BOARD==2 && g==970 && ppu_addr==drop_addr)),
        .cap_generation(gen),.cap_address(paddr[17:0]),.cap_data(planes)""")
    sub(".core_safe(1'b1)",".core_safe(playing ? core_safe : inject)")
    sub("mem_request && mem_ready && mem_address[21]","dut.source.shared_req && dut.source.shared_ready")
    sub('$readmemh("chr.hex",chr);','''$readmemh("chr.hex",chr);$readmemh("prg.hex",prg);
   streams=$fopen("pairs.txt","r");buses=$fopen("cpu.txt","r");''')
    sub("live=1;#1;","live=1;#1;drop_addr={words[0][20:8],4'd0};stimulus();")
    s=s[:s.index("       // Skip only")]+s[s.index('       if(tick>LAST'):]
    sub('address=24\'h00606e;rd=0;', '''while(tick<332800 || tick<((261*341-2644)*4+20))step();
     if(next_cpu!=999999 || when_ppu!=999999)$fatal(1,"stimulus tail");
     $display("TRACE1221 %d %d %d %d %d %d %d %d",g,paired,reads_cpu,dmc_ops,issued_cpu,qualified,hits,paid);
     playing=0;
     address=24'h00606e;rd=0;''')
    sub("skip=BOARD ? FIRST-500 : 0;","skip=FIRST-500;inject=1;")
    sub("stop=1;repeat","inject=0;stop=1;repeat")
    sub("repeat(140) #","repeat(1600) #")
    sub("PASS1220","PASS1221")
    if tail:
        sub("if(tick>LAST+1024)", "if(tick==48000)skip=257000; if(tick>LAST+1024)")
    return s


def physical(wd,b):
    raw=hw.BENCH.read_text()
    code=raw[raw.index(" function automatic [7:0] contents"):raw.index(" reg [23:0] address=")]
    layout=(b/"nes_rom_boot.sv").read_text()
    code=layout[layout.index(" function automatic [21:0] layout"):layout.index(" wire [21:0] response_pins")]+code
    code=code.replace(" wire [21:0] psram_address;",""" wire [21:0] psram_address,response_pins;
    assign mem_response_address=native_addr(response_pins);""").replace("contents(even_addr)","contents(native_addr(even_addr))").replace(
        "contents(even_addr|22'd1)","contents(native_addr(even_addr|22'd1))").replace(
        ".rom_address(mem_address)",".rom_address(layout(mem_address))").replace(
        ".rom_response_address(mem_response_address)",".rom_response_address(response_pins)").replace(
        "a[7:0]^a[13:6]^a[19:12]^8'hb3","prg[a[17:0]]")
    (wd/"physical.svh").write_text(code)


def run(out,questa,b,game,tail=False,extra=None):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="ppu1221-") as temp:
        wd=Path(temp)
        def sim(tool,args,name):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(name+".log"),1200)
        counts=inputs(wd,game,W/"bus03/bus.tsv",tail)
        (out/"counts.json").write_text(json.dumps(counts))
        demands(wd/"local.txt")
        physical(wd,b)
        names=[m+".sv" for m in (*hw.MODULES[:4],"nes_domain_reset124","nes_direct206","nes_rom_service")]
        for name in names:
            shutil.copy(b/name,wd)
        (wd/"local1220_tb.sv").write_text(bench(tail))
        shutil.copy(TB/"rows1221_tb.sv",wd)
        sim("vlib",["work"],"lib")
        sim("vlog",["-sv","+define+LIVE1166",*names,"local1220_tb.sv","rows1221_tb.sv"],"compile")
        cmd=["-do","run -all; quit -f"]
        guards=sim("vsim",["-c","rows1221_tb",*cmd],"guards")
        assert "PASS1221 alias" in guards
        if tail:
            # Force a real miss on the first row of g970, preserving the
            # original demand bytes and every PRG/DMC conflict.
            original={}
            for name in ("pairs.txt","cpu.txt","local.txt"):
                path=wd/name
                original[path]=path.read_bytes()
                lines=iter(path.read_text().splitlines())
                with path.open("w") as f:
                    for header in lines:
                        g,n=map(int,header.split()[:2])
                        block=[next(lines) for _ in range(n+int(name=="local.txt"))]
                        if g in (970,975):
                            print(header,*block,sep="\n",file=f)
            for lead,ps in ((6,3500),(24,0)):
                msg=sim("vsim",["-c","local1220_tb",f"-gPHASE_PS={ps}","-gBOARD=2",*cmd],f"miss-{lead}")
                assert "PASS1221" in msg
                miss=rows(wd/"supply.txt")
                assert miss[0][0]==970 and miss[0][6]==1
                shutil.copy(wd/"supply.txt",out/f"miss-{lead}.txt")
            if extra:
                extra(sim,wd,out,cmd)
            for path,content in original.items():
                path.write_bytes(content)
        for lead,ps in ((6,3500),(24,0)):
            label=f"source1-{lead}"
            log=sim("vsim",["-c","local1220_tb",f"-gPHASE_PS={ps}","-gBOARD=1",
                            "-do","run -all; quit -f"],label)
            assert "PASS1221" in log
            shutil.copy(wd/"supply.txt",out/(label+".txt"))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:5]),tail=sys.argv[5:]==["--tail"])
