# SPDX-License-Identifier: MIT
"""Close the loop on the two capture leases without resetting the collector."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from measure_nes_live1166 import ROOT, run_process, sha
from measure_nes_dma1162 import FRAME_CLOCKS

TB=ROOT/"tests/nes-functional"


def run(a, linked=None, adapter=None):
    root=a.pair
    result=linked if linked is not None else json.loads((root/"result.json").read_bytes())
    a.out.mkdir()
    joined={}
    with tempfile.TemporaryDirectory(prefix="joint1170-") as tmp:
        work=Path(tmp)
        sources=[]
        # The capture RAM implementation and input stimuli must match the
        # preceding single-frame reference runs exactly.
        pins=json.loads((root/"956/result.json").read_bytes())["source_pins"]
        for key,value in pins.items():
            if key=="requests":continue
            file=ROOT.parent/key
            assert sha(file)==value
            if file.name=="geometry230_tb.sv":
                body=file.read_text().split(' initial begin\n  if(!$value$plusargs("FIRST=',1)
                assert len(body)==2
                bfm=(TB/"ram1169.svh").read_text().split("initial begin\n schedule_fd=",1)
                assert len(bfm)==2
                source=body[0]+"""
 integer ticks=0;
 always @(posedge clk)ticks++;
 initial begin #1000000000;$fatal(1,"watchdog");end
"""
                signals,driver=(TB/"pair1170.svh").read_text().split("initial begin",1)
                source+=signals+bfm[0]+"initial begin"+driver+"\nendmodule\n"
                (work/file.name).write_bytes(source.encode())
            else:shutil.copyfile(file,work/file.name)
            if file.suffix==".sv":sources.append(file.name)
        for g in (956,957):
            for ext in ("hex","palette"):
                name=f"frame{g}.{ext}"
                shutil.copyfile(a.stimulus/name,work/name)
        if adapter:adapter.setup(work)
        def sim(tool,args,name):
            return run_process(a.bin/(tool+".exe"),args,work,a.out/(name+".log"))
        sim("vlib",["work"],"vlib")
        sim("vlog",["-sv","+define+RAM1169",*sources],"vlog")
        for lead,c in result["timing"].items():
            reference=[]
            dates=[]
            transactions=[]
            for i,key in enumerate(("first","second")):
                trial=next(r for r in result[key]["trials"] if str(r["lead"])==lead)
                source=root/("956" if not i else "957/"+lead)
                timeline=result["first"]["timing"] if not i else c["input957"]
                assert sha(source/"responses.txt")==timeline["response"]
                reference.extend(line.split()[2] for line in (source/"responses.txt").read_text().splitlines())
                status=c["ack"+str(956+i)]
                dates.append([trial["collector_clocks"],trial["display_clocks"],trial["ack_clocks"],status["checked"]])
                events=timeline["spi"]+status["spi"]
                transactions.append([len(events)])
                for op,begin,end in events:
                    rx=op.startswith("rx")
                    size=(end-begin)*2625000//(8*21477272) if rx else 0
                    transactions.append([int(rx),begin+i*FRAME_CLOCKS,end+i*FRAME_CLOCKS,size])
            path=work/"pair.txt"
            path.write_text("".join(" ".join(map(str,l))+"\n" for l in dates+transactions))
            shutil.copyfile(path,a.out/f"schedule{lead}.txt")
            text=sim("vsim",["-c","geometry230_tb","-do","onerror {quit -code 1}; run -all; quit -f"],lead)
            assert "PASS PAIR1170" in text
            observed=(work/"joined.txt").read_text().splitlines()
            if adapter:adapter.decode(observed)
            assert observed==reference and len(observed)==52
            joined[lead]=dict(packets=len(observed),bytes=sum(len(s)//2 for s in observed),
                              spi=sha(path),responses=sha(work/"joined.txt"),
                              returns=[line for line in text.splitlines() if line.startswith("# RETURN ")])
        if adapter:
            text=sim("vsim",["-c","geometry230_tb","+CORRUPT","-do","onerror {quit -code 1}; run -all; quit -f"],"veto")
            assert "PASS VETO1172" in text and "PASS PAIR1170" not in text
    if linked is not None:return joined
    result["continuous_collector"]=joined
    result["files"].update({p.name:sha(p) for p in (Path(__file__),TB/"pair1170.svh")})
    result["limits"][0]="Continuous capture RTL replay. M4 state retained. Output RTL and 65816 restarted per trace."
    (a.out/"result.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("out","pair","stimulus","bin"):
        p.add_argument("--"+arg,type=Path,required=True)
    run(p.parse_args())
