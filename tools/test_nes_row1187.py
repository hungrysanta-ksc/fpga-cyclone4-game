# SPDX-License-Identifier: MIT
"""Play raw captured rows and actual C transport through the cartridge RTL."""
from pathlib import Path
from collections import defaultdict
import argparse
import json
import hashlib
import binascii
import shutil
import struct
import tempfile

from measure_nes_aperture1164 import ROOT,run_process


def fixture(wd,source,lead,events=None):
    probes=ROOT.parent/"probes"
    geom=probes/"nes-delta231/test07"
    ready=defaultdict(list)
    for line in (probes/f"nes-board1183/tiles02/ready{lead}.txt").read_text().splitlines():
        g,k,s,t,*_=map(int,line.split())
        ready[g-904].append((k,s,t))
    bind=defaultdict(list)
    for line in (source/"bindings.txt").read_text().splitlines():
        g,k,s,tag,mask=map(int,line.split())
        bind[g].append((k,s,tag))
    stream=(source/"wire.bin").read_bytes()
    wire=defaultdict(list);changes=defaultdict(list);i=0
    while i<len(stream):
        p=stream[i:i+19+stream[i+13]];g=int.from_bytes(p[9:11],"little")
        assert p[:2]==b"\xe1\x3a" and binascii.crc_hqx(p[:-2],65535)==int.from_bytes(p[-2:],"big")
        assert int.from_bytes(p[11:13],"little")==len(changes[g])
        changes[g].extend(struct.iter_unpack("<HB",p[17:-2]))
        wire[g].append(p);i+=len(p)
    with (wd/"frames").open("w") as out:
        for g in range(1,72):
            raw=(geom/f"frame{g+904}.geometry").read_bytes()
            n=struct.unpack_from("<H",raw,len(raw)-13)[0]//33
            words=struct.unpack_from("<1056H",raw)
            groups=raw[2112:2336];rasters=struct.unpack_from("<224Q",raw,3872)
            assert not any((r>>44)&31 for r in rasters if not r>>49)
            new=(geom/f"frame{g+904}.metadata").read_bytes()[:4096]
            timed=[]
            assert len(ready[g])==len(bind[g]),(g,len(ready[g]),len(bind[g]))
            for (kind,slot,tag),(k,s,ticks) in zip(bind[g],ready[g]):
                assert (kind,slot)==(k,s)
                timed.append((k,slot,tag,(ticks*84000000+21477271)//21477272))
            packets=wire[g] if g>2 else []
            if g>2:
                old=(geom/f"frame{g+902}.metadata").read_bytes()
                assert dict(changes[g])=={a:v for a,v in enumerate(new) if v!=old[a]}
                assert len(dict(changes[g]))==len(changes[g])<=128
            print(g,n,len(timed),len(packets),len(changes[g]) if packets else 0,file=out)
            for j in range(n):
                r=rasters[next(i for i,row in enumerate(groups) if not rasters[i]>>49 and row>>3==j)]
                print((r&31)|((r>>5)&32),*(w&8191|(w>>13)<<14 for w in words[j*33:j*33+33]),file=out)
            starts=[0]*len(packets)
            if events and packets:
                # Start at the first output transaction. The pre-first-command
                # planner budget has a separate origin and is reported separately.
                actions=[e for e in events if e[0]==g]
                first=actions[0][1]; elapsed=0; pos=0; next_packet=0; done=0
                costs={(t[0],t[1]):t[3]-(timed[j-1][3] if j else 0) for j,t in enumerate(timed)}
                ordered=[]
                for _,instructions,op,length,count in actions:
                    elapsed+=instructions-first;first=instructions  # CPI=1 sensitivity
                    if op=="E1":
                        assert length==len(packets[next_packet])
                        starts[next_packet]=elapsed;next_packet+=1
                    elapsed+=13+256*length  # blocking wire on one SPI port
                    if op=="E9":
                        batch=sorted(timed[pos:pos+count],key=lambda t:0 if t[0]==2 else 65535 if t[0]==3 else 1024*t[0]+t[1])
                        done=max(done,elapsed)
                        for k,slot,tag,_ in batch:
                            done+=costs[k,slot];ordered.append((k,slot,tag,done))
                        pos+=count
                assert pos==len(timed) and next_packet==len(packets)
                timed=ordered
            for t in timed:print(*t,file=out)
            for p,start in zip(packets,starts):print(start,len(p),*p,file=out)
            if not packets:print(*new,file=out)
            else:
                for a,v in changes[g]:print(a,v,file=out)


def main():
    p=argparse.ArgumentParser()
    for arg in ("board","source","out"):p.add_argument(arg,type=Path)
    p.add_argument("--arm-events",type=Path)
    p.add_argument("--shared-port",action="store_true")
    p.add_argument("--row-spool",action="store_true")
    p.add_argument("--input-profile",action="store_true",help="Record D0, D1 and D2 timing on the twelve late-E1 captures")
    a=p.parse_args()
    if a.shared_port and a.row_spool:p.error("choose one capture path")
    if a.input_profile and not a.row_spool:p.error("--input-profile requires --row-spool")
    a.out.mkdir()
    events=json.loads(a.arm_events.read_text()) if a.arm_events else None
    q=Path("C:/altera_standard/25.1std/questa_fse/win64")
    with tempfile.TemporaryDirectory(prefix="rows1187-") as folder:
        wd=Path(folder)
        files=["nes_e0_image1184.sv","nes_sink_spi165.sv","nes_row_scan1187.sv","nes_row_cart1187.sv"]
        if a.shared_port:files.extend(["nes_row_scan1188.sv","nes_capture_port1188.sv"])
        if a.row_spool:
            files.extend(["nes_row_scan1188.sv","nes_row_spool1189.sv","nes_native_compact181.sv","nes_native_mailbox165.sv","nes_native_spi165.sv","nes_geometry_sender653.sv","nes_input_times1035.sv","nes_native_export203.sv","nes_capture_lease201.sv"])
            for g in range(905,976):
                for ext in ("geometry","raw"):
                    shutil.copy(ROOT.parent/f"probes/nes-delta231/test07/frame{g}.{ext}",wd)
            for inc in ("export_rows1189.svh","input_bus1189.svh","spi200_bus.svh"):
                shutil.copy(ROOT/"tests/nes-functional"/inc,wd)
        for name in files:shutil.copy(a.board/name,wd)
        shutil.copy(ROOT/"tests/nes-functional/rows1187_tb.sv",wd)
        def run(cmd,args,name):return run_process(q/(cmd+".exe"),args,wd,a.out/(name+".log"),3200 if a.row_spool else 240)
        run("vlib",["work"],"library")
        run("vlog",["-sv",*(["+define+ROW1189"] if a.row_spool else ["+define+ROW1188"] if a.shared_port else []),"C:/altera_lite/25.1std/quartus/eda/sim_lib/altera_mf.v",*files,"rows1187_tb.sv"],"compile")
        if a.input_profile:
            shutil.copy(ROOT/"tests/nes-functional/spool1189_tb.sv",wd)
            run("vlog",["-sv","spool1189_tb.sv"],"spool-compile")
            spool=run("vsim",["-c","spool1189_tb","-do","run -all;quit -f"],"spool")
            assert "PASS1189 next capture" in spool
            prior=json.loads((ROOT/"analysis/nes-row1188.json").read_text())
            targets=set(prior["phases"]["phase1"]["late_before_scan"])
            assert len(targets)==12
            fixture(wd,a.source,6,events)
            with (wd/"targets").open("w") as dest:
                lines=iter((wd/"frames").read_text().splitlines())
                for _ in range(71):
                    g,n,b,p,c=map(int,next(lines).split())
                    group_rows=[next(lines) for _ in range(n)]
                    if g+904 in targets:
                        print(g,n,file=dest)
                        print(*group_rows,sep="\n",file=dest)
                    for _ in range(b+p+(c if p else 1)):next(lines)
            log=run("vsim",["-c","rows1187_tb","+input_profile","-do","run -all;quit -f"],"input")
            if "PASS1189 native input profile 12 captures" not in log:raise ValueError("input profile failed")
            for name in ("returns","blocks"):shutil.copy(wd/name,a.out/f"{name}.txt")
            return
        for i,lead in enumerate((6,24)):
            fixture(wd,a.source,lead,events)
            if a.row_spool:
                fingerprint=hashlib.sha256((wd/"frames").read_bytes()).hexdigest()
                if i==0:first_fixture=fingerprint
                elif fingerprint==first_fixture:
                    # The 65816 starts at two different beam positions. The board
                    # clock phases and every M4/ROM event are identical here.
                    for stem,ext in (("journal",".txt"),("durations",""),("returns",".txt")):
                        shutil.copy(a.out/f"{stem}0{ext}",a.out/f"{stem}1{ext}")
                    (a.out/"phase1-reuse.txt").write_text(fingerprint+"\n")
                    continue
            try:
                log=run("vsim",["-c","rows1187_tb","-do","onerror {quit -code 1};run -all;quit -f"],f"phase{i}")
            except Exception:
                if a.row_spool:
                    for name in ("returns","durations","journal"):
                        if (wd/name).is_file():shutil.copy(wd/name,a.out/f"{name}-last.txt")
                raise
            assert "PASS1187" in log
            shutil.copy(wd/"durations",a.out/f"durations{i}")
            shutil.copy(wd/"journal",a.out/f"journal{i}.txt")
            if a.row_spool:shutil.copy(wd/"returns",a.out/f"returns{i}.txt")
            if a.shared_port:shutil.copy(wd/"port-times",a.out/f"port{i}.txt")
        for neg in ((1,2,3,4) if a.shared_port or a.row_spool else (1,2,3) if "snapshot_rejected" in (wd/"nes_row_cart1187.sv").read_text() else (1,2)):
            log=run("vsim",["-c","rows1187_tb","-gNEG="+str(neg),"-do","onerror {quit -code 1};run -all;quit -f"],f"guard{neg}")
            assert "PASS1187 guard" in log

if __name__=="__main__":main()
