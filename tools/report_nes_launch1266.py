# SPDX-License-Identifier: MIT
"""Bind candidate links to their own schedules. Distinguish reset from replay."""
from report_nes_live1264 import (BASE,ROOT,board,digest,lag,pressure,profile,read,
                                sample,timing,W,warm,Path,sys,json)
from report_nes_status1261 import fit_report
from replay_nes_phase1263 import cart,contents
from menu_nes_live1264 import expand
from first_nes_launch1266 import source,check_rows,compare
from build_nes_launch1266 import stage
import tempfile

def split(file):
    from launch_nes_arm1266 import ROM
    by_dot={}
    for line in file.read_text().splitlines():
        parts=line.split()
        if parts[0]=="V" and parts[1]=="193" and parts[-2]=="1e":
            by_dot[int(parts[2])]=parts
    assert by_dot[210][-1]=="2006" and by_dot[213][3]=="131c" and by_dot[214][3]=="0b00"
    def fetch(dot):
        item=by_dot[dot]
        assert item[-3]=="1"
        addr=int(item[7],16)
        assert 0x200000<=addr<0x220000
        return addr
    addrs=[fetch(i) for i in (214,216,222,224,230,232)]
    assert addrs==[0x21efc1,0x21efc8,0x21e150,0x21e158,0x21e161,0x21e169]
    def chr_byte(a):return ROM[16+262144+(a-0x200000)]
    actual=[chr_byte(a) for a in addrs]
    same_row=[chr_byte(a|1) for a in addrs]
    assert actual[2:4]!=same_row[2:4]
    def pix(d):return [((d[0]>>i)&1)|((d[1]>>i&1)<<1) for i in range(8)]
    diff=sum(x!=y for x,y in zip(pix(actual[2:4]),pix(same_row[2:4])))
    assert diff==8
    return dict(line=193,addresses=list(map(hex,addrs)),reads=actual,uniform_fine_y=same_row,
                differing_pattern_indices=diff)

def check(root):
    fw={}
    for mode in ("debug","release"):
        info=read(root/"obj"/mode/"link.json")["candidate"]
        image=(root/"obj"/mode/"candidate/firmware.stm").read_bytes()
        assert digest(image)==info["sha"] and len(image)+info["free"]==212992
        test=read(root/"obj"/f"live03-{mode}.json")
        assert test["stopped"] and test["packets"]==195 and test["loaded"]==393216
        assert test["crc"]=="0x52e2b5e0" and test["verified"]==(393216 if mode=="debug" else 0)
        assert test["ops"]["99"]==1 and test["ops"]["115"]>=2
        for name in ("arrivals.tsv","receipts.bin"):
            assert (root/"obj"/f"live03-{mode}"/name).read_bytes()==(ROOT/"final/warm"/name).read_bytes()
        fw[mode]=dict(flash=info,replay=test)
    fit=root/"fit03"
    def tree(p):return {f.relative_to(p).as_posix():f.read_bytes() for f in p.rglob("*") if f.is_file()}
    current=tree(fit/"inputs")
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"check"
        stage(d)
        assert current==tree(d)
    hw=board(BASE[1262]/"fit01")
    cpu=cart(contents(fit/"inputs"))
    assert digest(cpu)==hw["sha256"]
    report=fit_report(fit,current,cart(contents(BASE[1261]/"fit01/inputs")),cpu,hw["idle_bytes"])
    for name in ("nes_live_joint.sv","nes_rom_spi.sv","nes_native_compact181.sv"):report["rtl"][name]=digest(current[name])
    bits=(root/"verified03/nes-m4b.bi3").read_bytes()
    assert expand(bits)==(root/"verified03/board.rbf").read_bytes()
    assert (root/"verified03/board.sof").read_bytes()==(fit/"output_files/board.sof").read_bytes()
    report.update(bi3=digest(bits),sof=digest((fit/"output_files/board.sof").read_bytes()))
    print(report["slack_ns"],report["unconstrained_ports_setup_hold"])
    phases={}
    run=root/"obj/debug"
    prior=read(Path("analysis/nes-window1265.json"))["phases"]
    rows=[read(run/str(n)/"cost.json")["lag"] for n in (210000,630000)]
    assert read(run/"first02/cost.json")["lag"]==list(map(max,zip(*rows)))
    for lead in (6,24):
        src=profile(run,lead)
        arm=read(src/"arm.json")
        assert arm["receipts"]==198 and arm["mail"]==["7a00ff","7a07f801fe"] and not arm["warning"]
        assert arm["menu_crc32"]=="0xc014b571" and arm["margin"]>=1024
        assert arm["menu"]==prior[str(lead)]["arm"]["menu"] and arm["irq_in_payload"]>0
        retail=read(profile(root/"obj/release",lead)/"arm.json")
        assert retail["receipts"]==198 and retail["mail"]==arm["mail"] and not retail["warning"]
        assert retail["menu"]==arm["menu"] and retail["margin"]>=1024 and retail["irq_in_payload"]>0
        direct=warm(lead,run/"final")
        assert direct["intervals"]==68 and direct["max_line"]<=246
        assert direct["last_ack"]==prior[str(lead)]["direct"]["last_ack"]
        release=pressure(lead,ROOT)["release"]
        assert release<=35102
        cuts=read(run/f"cuts-{lead}.json")
        assert set(cuts)=={"0","1","7","8"} and all(0<t<4096 for t in cuts.values())
        cases=[]
        for hold in (0,12):
            pair=[]
            for v,key in ((1261,"old"),(1262,"sha256")):
                d=run/f"{v}-{lead}-0-{hold}"
                for g in (972,970):
                    span=lag(timing(src,lead,g,(W/f"cpu07/{g}/legacy.lua").read_text()))
                    assert lag((d/str(g)/"legacy.lua").read_text())==span
                    for f in ("receipts.bin","arrivals.tsv"):
                        assert (d/str(g)/f).read_bytes()==(src/f"fast/{g}"/f).read_bytes()
                pair.append(sample(run,v,lead,0,hold,hw[key],begin=span[50]))
            old,new=pair
            assert new["pre_seal"] and new["map_dma"][-1][0]==77 and new["fields"]==[70,78,93,101]
            assert new["ack973"]<old["ack973"]
            cases.append(dict(hold=hold,ack973=new["ack973"],gain=old["ack973"]-new["ack973"],
                              dma971=new["map_dma"][-1],pre_seal=new["pre_seal"]))
        print(lead,direct,cases)
        initial=list(source(root/f"power02/game-{lead}.txt"))
        assert len(initial)==5 and initial[0][:12]==bytes.fromhex("e00000012234041e00000000")
        phases[lead]=dict(arm=arm,retail=retail,direct=direct,cuts=cuts,recovery=cases,prior_1252_return=release,
                          reset_before_gate=[len(b) for b in initial])
    from run_nes_input_arm1192 import D1
    head={int(g):int(b[8:24],16) for g,i,b in map(str.split,D1.read_text().splitlines()) if int(i)==0}
    assert set(head)==set(range(905,976))
    assert all(n>>48==0x2234 and n>>12&255==0 and n&7==2 for n in head.values())
    ctrl=(root/"sink01.txt").read_text().splitlines()
    assert ctrl[-1].split()[3:]==["display","48","8","1754"]
    assert ctrl[-3].split()[3:]==["status","3"] and int(ctrl[-3].split()[2])<=246
    blank=read(root/"check01/result.json")
    assert blank["packets"]==0 and blank["planner"]==[dict(ok=0,error=3)]
    log=(root/"power04/game-6.log").read_text()
    detail=next(line for line in log.splitlines() if "GEOMETRY1266" in line)
    assert "REJECT1223" in log and "capture fault 232" in log
    boot=dict(control_905=ctrl[-3:],gameplay_headers_without_exceptions=len(head),enable=(root/"enable.txt").read_text().splitlines()[-1],blank=blank,
              rejection=" ".join(detail.split()),split=split(root/"power04/game-6.txt"))
    failed=read(root/"bad-obj/result.json")
    assert failed["packets"]==39 and not failed["seal"]
    boot["nonempty_obj_mask_rejected"]=True
    boot["title"]={}
    for lead in (6,24):
        t=root/f"power05/game-{lead}.txt"
        log=t.with_suffix(".log").read_text().splitlines()
        start=max(int(s.split()[2]) for s in log if "BEAM1222" in s and s.split()[3:6]==["7","257","1"])
        owned=start+int(next(s.split()[2] for s in log if "OWN1223" in s))
        request=int(next(s.split()[4] for s in log if "PASS1223 game RESET" in s))
        assert 0<request-owned<=35102
        assert check_rows(t)==[185]
        assert list(source(t))==list(source(root/"power05/game-6.txt"))
        assert split(t)==boot["split"]
        title=read(root/"obj-release/result.json")
        assert len(title["blocks"])==title["consumed"]==16 and title["seal"]
        assert title["blocks"]==list(map(len,source(t)))
        for mode in fw:
            out=root/f"obj-{mode}"
            assert read(out/"result.json")==title
            assert compare(t,out)==title["compare"]
            for key in ("arrivals.tsv","receipts.bin"):
                assert (out/key).read_bytes()==(root/"obj-release"/key).read_bytes()
        assert not title["compare"]["mismatches"]
        screen=(root/"screen01.txt").read_text().splitlines()
        assert screen[-1].split()[3:]==["visible","61184","3"]
        sink=screen[:-1]
        assert sink[-1].split()[3:]==["display","40","1","1562"]
        assert sink[-3].split()[3:]==["status","3"] and int(sink[-3].split()[2])<=246
        boot["title"][lead]=dict(arm=title,owned_to_release_request=request-owned,reset_to_ack=screen[-4:],stream=digest(b"".join(source(t))))
    return dict(fw=fw,board=report,phases=phases,boot=boot,
                scope="ARM ELF and modeled peripheral transactions from 1265 UI handoff. Gameplay replay and independent reset ROM test. Title handoff through common byte stream, then Mesen with one packet outstanding. Measured ARM replay timings from debug link. Both ELFs checked for startup bytes and menu. Prior input pressure, no physical FPS.",
                ready_for_hardware=True)

if __name__=="__main__":
    result=check(Path(sys.argv[1]))
    if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+"\n")
