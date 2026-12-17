# SPDX-License-Identifier: MIT
"""Check the cartridge bus against the actual 65816 DMA and verifier-status trace."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from measure_nes_aperture1164 import ROOT, run_process, sha


def summary(rows):
    assert [r[0] for r in rows]==list(range(907,976))
    gaps=[b[2]-a[2] for a,b in zip(rows,rows[1:])]
    slack=35102-max(r[7] for r in rows)
    assert min(gaps)>0 and slack>=0 and all(225<=r[4]<=246 and r[3]>r[2] for r in rows)
    return dict(frames=len(rows),intervals=len(gaps),vblanks=sum(round(v/357368) for v in gaps),
                gap_master_clocks=sum(gaps),final_ack=rows[-1][3],last_public_line=max(r[4] for r in rows),
                return_slack=slack,full=sum(r[6] for r in rows))


def run(a):
    a.out.mkdir()
    report={}
    with tempfile.TemporaryDirectory(prefix="bus1183-") as temp:
        wd=Path(temp)
        files=["nes_map_verify1182.sv","nes_map_bus1183.sv","nes_sink_bus165.sv"]
        for name in files+["sink-program.hex"]:
            shutil.copyfile(a.board/name,wd/name)
        tb=ROOT/"tests/nes-functional/map_bus1183_tb.sv"
        shutil.copy(tb,wd)
        run_process(a.bin/"vlib.exe",["work"],wd,a.out/"vlib.log")
        run_process(a.bin/"vlog.exe",["-sv",*files,tb.name],wd,a.out/"vlog.log")
        def simulate(key,trace=False):
            args=["-c","map_bus1183_tb"]
            if trace: args.append("+TRACE=bus.txt")
            log=run_process(a.bin/"vsim.exe",args+["-do","onerror {quit -code 1}; run -all; quit -f"],
                            wd,a.out/(key+".log"))
            assert ("PASS BOARD TRACE" if trace else "PASS board address") in log,key
        simulate("directed")
        for case in ("ok","prior","vram","stop","stopside","delta"):
            cpu=a.probes/f"case-{case}"
            rows=json.loads((cpu/"series.json").read_bytes())
            for lead in (6,24):
                name=f"board-{lead}"
                key=f"{case}-{lead}"
                trace=cpu/name/"board_bus.txt"
                shutil.copy(trace,wd/"bus.txt")
                simulate(key,True)
                candidate=summary(rows[name])
                info=dict(candidate=candidate,bus_trace_sha256=sha(trace))
                if case in ("ok","delta"):
                    control=summary(rows[f"control-{lead}"])
                    assert candidate["gap_master_clocks"]<control["gap_master_clocks"]
                    assert candidate["final_ack"]<control["final_ack"]
                    assert (control["full"],candidate["full"])==(30,22)
                    info["control"]=control
                else:
                    assert candidate["full"]==23
                transfers=[list(map(int,l.split())) for l in (cpu/name/"sides.txt").read_text().splitlines()]
                info["ppu_bytes"]={label:sum(r[i] for r in transfers)
                                   for i,label in enumerate(("tiles","palette","oam"),2)}
                report[key]=info
    (a.out/"result.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("board","probes","out","bin"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())
