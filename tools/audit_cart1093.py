"""Compare 1092 link selection and actual bitstreams. No ROM data is exported."""
import csv, json, re, sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from check_surom1085 import Machine, fat16, classify, drive
from package_cart1092 import OUT, PLAY_ONLY, SOURCES, ROOT
from probe_exrom1086 import OUT as TRACE

WORK=OUT.with_name("nes-cart1093")
DB_SHA="200e19903f1b2eeda1f59a7f3bcdacf388d0f8d228f6f842373477ddc2f5a3e1"


def matrix():
    meta=json.loads((ROOT/"analysis/nes-cart1092.json").read_bytes())
    folders=[OUT/m/"link/src" for m in ("debug","release")]
    machines=[Machine(d,fat16()) for d in folders]
    profiles=defaultdict(set)
    samples=Counter()
    blocked=Counter()
    sizes=set()
    for path in sorted(Path(sys.argv[2]).glob("*.nes"))+[Path(sys.argv[3])]:
        data=path.read_bytes()
        h=data[:16]
        assert h[:4]==b"NES\x1a" and h[9]==0
        mapper=h[6]>>4 | h[7]&240 | ((h[8]&15)<<8 if h[7]&12==8 else 0)
        ids=[classify(m,h,len(data)) for m in machines]
        assert ids[0]==ids[1]
        if not ids[0]:
            blocked[mapper]+=1
            continue
        # Observe the path written by both actual linked FatFS callers.
        files=[]
        for d in folders:
            m=Machine(d,drive(data))
            m.u.mem_map(0xe000e000,4096)
            m.u.mem_write(0x0807fc00,b"0:/test.nes\0")
            assert m.call("nes_menu_select_rom",0x0807fc00)==1
            assert m.u.mem_read(m.sym["nes_board_id"],1)[0]==ids[0]
            files.append(bytes(m.u.mem_read(m.sym["nes_board_file"],24)).split(b"\0")[0].decode())
        assert files[0]==files[1] and files[0].startswith("/sd2snes/nes-")
        key=files[0][13:-4]
        profiles[mapper].add(key)
        samples[key]+=1
        sizes.add((mapper,h[4]*16,h[5]*8))
    src=(folders[0]/"nes_cartridge_header.h").read_text()
    assert set(profiles)==set(map(int,re.findall(r"c->mapper==(\d+)",src)))
    files={k.removeprefix("retail-") for k in SOURCES}|set(PLAY_ONLY)
    assert set(samples)==files
    variants={}
    for key in sorted(files):
        d=OUT.parent/PLAY_ONLY[key] if key in PLAY_ONLY else OUT/key
        core=(d/"rtl/nes.v").read_bytes()
        svc=(d/"nes_rom_service.sv").read_bytes()
        menu=bytes.fromhex((d/"sink-program.hex").read_text())
        assert (len(menu)==7168)==(key not in PLAY_ONLY)
        variants[key]=dict(menu=len(menu)==7168,wait1069=b"nes_sprite_wait1069 wait_rom" in core,
                           core=sha256(core).hexdigest(),service=sha256(svc).hexdigest())
    stats={k:len({v[k] for v in variants.values()}) for k in ("core","service")}
    boards=meta["boards"]
    return dict(paths={k:sorted(v) for k,v in sorted(profiles.items())},local_selected=samples,
                local_rejected=blocked,variants=variants,unique_files=stats,
                resource_ranges={k:[min(v[k] for v in boards.values()),max(v[k] for v in boards.values())]
                                 for k in ("LE","LAB","M9K")}),sizes


def database(path,sizes):
    assert sha256(path.read_bytes()).hexdigest()==DB_SHA
    rows=[r for r in csv.reader(path.read_text(encoding="utf-8-sig").splitlines())
          if len(r)==18 and r[1] in ("Famicom","NesNtsc")]
    # Exclude Mesen's special values outside the 12-bit NES 2.0 field.
    valid=[r for r in rows if 0<=int(r[5])<=4095]
    counts=Counter(int(r[5]) for r in valid)
    shapes=Counter((int(r[5]),int(r[6]),int(r[7])) for r in valid if r[6] and r[7])
    return dict(sha256=DB_SHA,rows=len(rows),outside_12bit=len(rows)-len(valid),
                distinct_mapper_ids=len(counts),ids_present_in_1092=sum(counts[m] for m in {s[0] for s in sizes}),
                top=counts.most_common(12),mapper0_through4=sum(counts[m] for m in range(5)),
                same_mapper_prg_chr_only=sum(shapes[k] for k in sizes),
                unknown_size=len(valid)-sum(shapes.values()),
                other_shapes=[[*k,n] for k,n in shapes.most_common() if k not in sizes][:12])


def pins(name):
    log=(WORK/(name+".log")).read_text(errors="replace")
    assert "PASS MMC5 IRQ and pins" in log and "# Errors: 0," in log
    rom=bytes.fromhex((TRACE/(name+".hex")).read_text())
    tags=defaultdict(set)
    cases=set()
    upper=wrong=reads=0
    for line in (WORK/(name+".pins")).read_text().splitlines():
        frame,n,obj,addr,v=line.split()
        a=int(addr,16)
        assert rom[a]==int(v,16)
        tags[frame].add(a>>4)
        cases.add((int(obj),a>>4))
        upper+=a>=1<<18
        wrong+=rom[a&0x3ffff]!=rom[a]
        reads+=1
    assert len(tags)==8 and reads==161952
    assert cases=={(int(o),int(t,16)) for o,t in
                   (l.split() for l in (WORK/(name+".tiles")).read_text().splitlines())}
    verified=[]
    for phase in (1,2):
        log=(WORK/f"{name}-checked{phase}.log").read_text(errors="replace")
        assert "# Errors: 0, Warnings: 0" in log and "PASS large ExROM plan" in log
        assert f"OBSERVED tiles={len(cases)} hints=0" in log
        verified.append(dict(phase=phase,plans=len(cases),address_checks=16*len(cases),hints=0))
    return dict(reads=reads,upper=upper,wrong_if_truncated=wrong,plan_replay=verified,
                alias_tags_by_frame=[len(t)-len({i&16383 for i in t}) for t in tags.values()],
                unique_tiles=len(set.union(*tags.values())))


if __name__=="__main__":
    routes,sizes=matrix()
    db=database(Path(sys.argv[1]),sizes)
    graphics={name:pins(name) for name in ("knight2","knight3","danpei2")}
    report=dict(selection_only=routes,metadata_not_gameplay=db,mmc5=graphics,
                host_plans="synthetic from observed pins",memory="response model",
                full_board=False,arm_plan=False,physical=False)
    print(routes["paths"],routes["local_rejected"],routes["unique_files"],routes["resource_ranges"])
    print(db,graphics)
    (ROOT/"analysis/nes-cart1093.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
