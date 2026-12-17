# SPDX-License-Identifier: MIT
"""Join captured prefixes to the direct-image source, physical reader and aperture."""
from pathlib import Path
import shutil
import sys
import tempfile
from test_nes_stream1206 import P,collect,hw
from test_nes_sram1211 import TB
from replay_nes_residency1205 import supply


def demands(path):
    frames,needed=collect(P/"nes-window1219/timed01")
    expected,_=supply(P/"nes-window1215/rtl01/tiles6-1.txt",1)
    observed=[]
    with path.open("w") as out:
        for g,(cmds,_,_,timing) in frames.items():
            keep={(k,s) for k,s,_ in expected[g]}
            data=bytearray()
            requests=[]
            for t,k,s,tag,mask in cmds:
                if (k,s) not in keep:
                    continue
                data.extend(needed[g][int(k==1),s][1])
                if k!=2:
                    word=(k<<29)|(s<<21)|(tag<<8)|mask
                    observed.append((g,len(requests),word,t+1))
                    requests.append((t,word))
            assert bytes(data)==b"".join(p for _,_,p in expected[g])
            assert len(requests)+1==len(expected[g]) and len(data)<=2048
            print(g,len(requests),timing[2],len(data),file=out)
            for t,word in requests:
                print(t,f"{word:08x}",file=out)
            print(*data,file=out)
    return observed


def run(out,questa,b):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="local1220-") as temp:
        wd=Path(temp)
        def sim(tool,args,name):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(name+".log"),900)
        demands(wd/"local.txt")
        raw=hw.BENCH.read_text()
        code=raw[raw.index(" function automatic [7:0] contents"):raw.index(" reg [23:0] address=")]
        layout=(b/"nes_rom_boot.sv").read_text()
        code=layout[layout.index(" function automatic [21:0] layout"):layout.index(" wire [21:0] response_pins")]+code
        code=code.replace(" wire [21:0] psram_address;", """ wire [21:0] psram_address,response_pins;
 assign mem_response_address=native_addr(response_pins);""").replace("contents(even_addr)","contents(native_addr(even_addr))").replace(
            "contents(even_addr|22'd1)","contents(native_addr(even_addr|22'd1))").replace(
            ".rom_address(mem_address)",".rom_address(layout(mem_address))").replace(
            ".rom_response_address(mem_response_address)",".rom_response_address(response_pins)")
        (wd/"physical.svh").write_text(code)
        shutil.copy(P/"nes-board1183/tiles02/chr.hex",wd)
        names=[m+".sv" for m in (*hw.MODULES[:4],"nes_domain_reset124","nes_direct206")]
        for name in names:
            shutil.copy(b/name,wd)
        shutil.copy(TB/"local1220_tb.sv",wd)
        sim("vlib",["work"],"lib")
        sim("vlog",["-sv","+define+LIVE1166",*names,"local1220_tb.sv"],"compile")
        for mode in (0,1,2):
            for lead,ps in ((6,3500),(24,0)):
                label=f"source{mode}-{lead}"
                log=sim("vsim",["-c","local1220_tb",f"-gPHASE_PS={ps}",f"-gBOARD={mode}",
                                "-do","run -all; quit -f"],label)
                assert "PASS1220" in log
                shutil.copy(wd/"supply.txt",out/(label+".txt"))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
