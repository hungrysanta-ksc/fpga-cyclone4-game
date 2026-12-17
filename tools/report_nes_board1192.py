# SPDX-License-Identifier: MIT
"""Report the fixed-device fit for the row RAM swap and for the pending export lease."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from report_nes_shared1191 import quartus, digest


def hardware(build):
    out=build/"output_files"
    result=quartus(build)
    result.pop("source_sha256")
    fit=(out/"board.fit.summary").read_text()
    result["ff"]=int(re.search(r"Dedicated logic registers : ([0-9,]+)",fit)[1].replace(",",""))
    result["comb_over"]=max(0,result["comb"][0]-result["comb"][1])
    map_report=(out/"board.map.rpt").read_text(errors="replace")
    result["map_entity_inclusive"]={}
    entities=["nes_plan_batch206:transport","nes_row_spool1189:spool","nes_capture_lease201:ownership"]
    if (build/"inputs"/"nes_snapshot1192.sv").exists():
        entities.append("nes_snapshot1192:snapshots")
    for entity in entities:
        row=next(line for line in map_report.splitlines() if re.match(r"; +\|"+entity+r"\| +;",line))
        cells=row.split(";")
        result["map_entity_inclusive"][entity]={
            k:int(v.strip().split()[0]) for k,v in zip(["comb","ff","ram_bits"],cells[2:5],strict=True)}
    manifest=hashlib.sha256()
    for source in sorted((build/"inputs").iterdir()):
        if source.is_file():
            manifest.update((source.name+" "+digest(source)+"\n").encode("utf-8"))
    result["source_manifest_sha256"]=manifest.hexdigest()
    result["map_report_sha256"]=digest(out/"board.map.rpt")
    return result


def main(root):
    base=root/"nes-input1191/fit02"
    exp=root/"nes-board1192"
    all_builds=[base,exp/"area01",exp/"fit01",exp/"fit02",exp/"fit03",exp/"fit04"]
    builds=dict(zip(("1191","ram_swap_only","single_snapshot","two_snapshots","independent_collector","1192"),map(hardware,all_builds),strict=True))
    old,new=(p/"inputs" for p in (base,exp/"fit04"))
    files={p.name:digest(p) for p in old.iterdir() if p.is_file()}
    current={p.name:digest(p) for p in new.iterdir() if p.is_file()}
    assert current.keys()-files.keys()=={"nes_snapshot1192.sv"} and not files.keys()-current.keys()
    changes={k:current[k] for k in sorted(current) if files.get(k)!=current[k]}
    assert set(changes)=={"nes_plan_batch206.sv","nes_row_spool1189.sv","nes_capture_lease201.sv",
                          "nes_native_capture201.sv","nes_native_export203.sv","nes_live_joint.sv",
                          "nes_sink_bridge165.sv","nes_row_cart1187.sv","nes_snapshot1192.sv","board.qsf"}
    evidence={}
    for log, marker in [("input_lease1192_tb","PASS1192"),("spool1189_tb","PASS1189"),
                        ("plan569_tb","PASS569"),("plan569_tb-shift","PASS569"),
                        ("snapshot1192_tb","PASS1192 snapshots"),("snapshot1192_tb-shift","PASS1192 snapshots")]:
        path=exp/"test04"/(log+".log")
        text=path.read_text(errors="replace")
        line=next(s for s in text.splitlines() if marker in s)
        assert not re.search(r"\*\* (Error|Fatal)",text)
        evidence[log]={"result":line.lstrip("# "),"sha256":digest(path)}
    return {"builds":builds,"changed_board_files_sha256":changes,"rtl_guards":evidence}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("probes",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(main(a.probes),indent=2)+"\n",encoding="utf-8")
