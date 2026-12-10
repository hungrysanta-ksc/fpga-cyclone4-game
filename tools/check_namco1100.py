"""Compare the same accepted N163 fields on both sides of the ARM change."""
import copy
import json
import re
from pathlib import Path
from test_namco1100 import PRIOR, OUT, GAMES, path
from check_ff3_backdrop1046 import captured, check
from check_tenchi1071 import inspect_plans
from check_voyage1075 import rejected
from check_namco1099 import check as arm_check


def physical(folder):
    last=(folder/"nes-game-last-debug1099.txt").read_text().split()
    assert {"id=92","crc=badff59e","start=1","err=4","rom=0","frames=0","gen=0","rt=5",
            "rx=0","video=3","stop=1","base=1","menu=PREPARED_RESET_HELD"}<=set(last)
    stop=(folder/"nes-stop-debug1099.bin").read_bytes()
    frame=(folder/"nes-frame-debug1099.bin").read_bytes()
    assert len(stop)==328 and stop[20]==4 and stop[-4:-2]==b"\x01\x01"
    assert len(frame)==7616 and frame[:8]==b"DM61\x4b\x04\x00\x00" and not any(frame[8:])
    progress=(folder/"nes-progress-debug1099.txt").read_text()
    marks={k:int(ms) for k,ms in re.findall(r'stage=(\w+)[^\n]*?elapsed_ms=(\d+)',progress)}
    assert marks["DISPLAY_NEXT"]<marks["DISPLAY_STOPPED"]<marks["STOP_DONE"]<marks["BASE_DONE"]<marks["MENU_PREPARED"]
    return dict(game="san",video_error=3,frames=0,rx_error=0,stop=True,base=True,
                display_attempt_ms=marks["DISPLAY_STOPPED"]-marks["DISPLAY_NEXT"])


def verify(key):
    from probe_surom1085 import run_script
    reference=run_script(key,path(key),"namco1100",OUT).decode().splitlines()
    first=next(int(line.split()[0]) for line in reference if line.endswith(" 1"))
    assert first>3 and reference[0]=="1 00 0"
    log=OUT/key/"boot-vsim.log"
    text=log.read_text(errors="replace")
    assert "PASS Fire Emblem harness N163 opening" in text and "** Fatal" not in text
    records=list(captured(log))
    source={int(f):bytes.fromhex(data) for f,data in
            re.findall(r'^# SOURCE (\d+) ([0-9a-f]+)$',text,re.M)}
    assert set(source)=={f for f,_ in records}
    blank=[i for i,g in records if all((v>>36)&255==0 and not (v>>49)&1 for v in g[2])]
    visible=[i for i,_ in records if len(set(source[i]))>=2]
    assert records[0][0] in blank and len(visible)>=2
    raw=path(key).read_bytes()
    pattern=raw[16+(len(raw)-16)//2:]
    result=dict(backdrop=blank,visible=visible,old_video_error=3,mesen_first_nonuniform=first)
    for mode in ("debug","release"):
        src=OUT/mode/"link/src"
        rejected(PRIOR/mode/"link/src",records[0],0x92)
        rejected(src,records[0],0x7c)
        for target,value in ((1,255),(2,2<<44),(2,1<<53)):
            invalid=copy.deepcopy(records[0])
            invalid[1][target][0]=value
            rejected(src,invalid,0x92)
        plans=check(src,[],records,board=0x92,fold_backdrop=True,
                    inspect_frame=inspect_plans(source,pattern,explicit_alt=True))
        for frame,p in plans.items():
            assert p["reconstructed_pixels"]==57344 and p["reconstructed_mismatches"]==0,(frame,p)
        result[mode]=plans
    return result


if __name__=="__main__":
    result={"hardware1099":physical(Path.home()/"Downloads")}
    bands=[(0,0),(0,1),(0,81),(15,216),(1,224),(0,224)]
    for mode in ("debug","release"):
        check(OUT/mode/"link/src",bands,board=0x92)
    result["synthetic_blank_bands"]=bands
    for k in GAMES:result[k]=verify(k)
    result["arm"]={m:arm_check(m,OUT,PRIOR) for m in ("debug","release")}
    (OUT/"checks.json").write_text(json.dumps(result,indent=2))
