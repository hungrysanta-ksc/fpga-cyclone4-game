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
    p.add_argument("--held-source",action="store_true",help="Exercise old display/new native input concurrently on the banked candidate")
    p.add_argument("--block-calendar",action="store_true",help="Save ready and bus edges for every native input block")
    p.add_argument("--input-profile",action="store_true",help="Record D0, D1 and D2 timing on the twelve late-E1 captures")
    p.add_argument("--native-timing",action="store_true",help="Record last original reads, D3 and COMMIT")
    p.add_argument("--native-queue",action="store_true",help="Use capture-to-host input FIFO")
    p.add_argument("--row-reuse",action="store_true",help="Use the native queue in the shared row scratch SRAM")
    p.add_argument("--stop-write-only",action="store_true",help="Run only the mid-SRAM-write STOP on the row-reuse board")
    p.add_argument("--prefix", choices=("early","late"), help="Exercise the tentative map prefix and record source-seal relative block timings")
    p.add_argument("--raster-period",action="store_true",help="Clock 1364 source cycles per row in the prefix fixture")
    p.add_argument("--positive-only",action="store_true",help="Skip faults when replaying a second MCU schedule")
    p.add_argument("--record-calendar",action="store_true",help="Trace per-record match and CRC acceptance relative to output origin")
    p.add_argument("--guards-only",action="store_true",help="Run the source and recovery guards using the same frame inputs")
    p.add_argument("--partial-e1",action="store_true",help="Cut the payload before both CRC bytes and require STOP/full recovery")
    a=p.parse_args()
    if a.positive_only and a.guards_only:p.error("positive and guard-only selections conflict")
    if a.prefix and not a.row_reuse:p.error("--prefix requires --row-reuse")
    if a.held_source and a.prefix=="early":p.error("held-source holds D0 through return")
    extra=(["+during_capture"] if a.prefix=="early" else [])+(["+raster_period"] if a.raster_period else [])
    if a.stop_write_only and not a.row_reuse:p.error("--stop-write-only requires --row-reuse")
    if a.held_source and not a.row_reuse:p.error("--held-source requires --row-reuse")
    if a.block_calendar and not a.row_reuse:p.error("--block-calendar requires --row-reuse")
    if a.row_reuse:a.native_queue=True
    if a.native_queue:a.native_timing=True
    if a.native_timing and not a.row_spool:p.error("native timing requires --row-spool")
    if a.shared_port and a.row_spool:p.error("choose one capture path")
    if a.input_profile and not a.row_spool:p.error("--input-profile requires --row-spool")
    a.out.mkdir()
    events=json.loads(a.arm_events.read_text()) if a.arm_events else None
    q=Path("C:/altera_standard/25.1std/questa_fse/win64")
    with tempfile.TemporaryDirectory(prefix="rows1187-") as folder:
        wd=Path(folder)
        files=["nes_e0_image1184.sv","nes_sink_spi165.sv","nes_row_scan1187.sv","nes_row_cart1187.sv"]
        if (a.board/"nes_e0_store1194.sv").exists():files.append("nes_e0_store1194.sv")
        if a.shared_port:files.extend(["nes_row_scan1188.sv","nes_capture_port1188.sv"])
        if a.row_spool:
            files.extend(["nes_row_scan1188.sv","nes_row_spool1189.sv","nes_native_compact181.sv","nes_native_mailbox165.sv","nes_native_spi165.sv","nes_geometry_sender653.sv","nes_input_times1035.sv","nes_native_export203.sv","nes_capture_lease201.sv"])
            for g in range(905,976):
                for ext in ("geometry","raw"):
                    shutil.copy(ROOT.parent/f"probes/nes-delta231/test07/frame{g}.{ext}",wd)
            for inc in ("export_rows1189.svh","input_bus1189.svh","spi200_bus.svh"):
                shutil.copy(ROOT/"tests/nes-functional"/inc,wd)
        if a.prefix:
            from bench_nes_prefix1194 import stage_bench
            stage_bench(wd)
            shutil.copy(ROOT.parent/"probes/nes-delta231/test07/frame905.metadata",wd)
        if a.native_queue:files.extend(["nes_native_queue1191.sv" if a.row_reuse else "nes_native_queue1190.sv","nes_domain_reset124.sv"])
        for name in files:shutil.copy(a.board/name,wd)
        shutil.copy(ROOT/"tests/nes-functional/rows1187_tb.sv",wd)
        if a.partial_e1:
            shutil.copy(ROOT.parent/"probes/nes-delta231/test07/frame907.metadata",wd)
        if a.record_calendar:
            bench=wd/"rows1187_tb.sv"
            source=bench.read_text()
            trace='''
 integer record_trace;
 integer mem_trace,mp_total,mp_req,mp_cell,mp_other,mp_own,mp_idle,mp_rest;
 bit mp_active=0;
 initial mem_trace=$fopen("memory-calendar","w");
 always @(posedge clk)begin
   if(cart.start)begin
     mp_active=1;mp_total=0;mp_req=0;mp_cell=0;mp_other=0;mp_own=0;mp_idle=0;mp_rest=0;
   end
   if(mp_active)begin
     mp_total++;
     if(cart.scanner.request)begin
       mp_req++;
       if(cart.mem_phase==0)mp_idle++;
       else if(cart.mem_client==0)mp_own++;
       else mp_other++;
     end else if(cart.scanner.cell_want)mp_cell++;
     else mp_rest++;
     if(released)begin
       $fdisplay(mem_trace,"%0d %0d %0d %0d %0d %0d %0d %0d",g+904,mp_total,mp_req,mp_cell,mp_own,mp_other,mp_idle,mp_rest);
       mp_active=0;
     end
   end
   if(reset || stop)mp_active=0;
 end
 initial record_trace=$fopen("record-calendar","w");
 always @(posedge clk)begin
   if(cart.start)$fdisplay(record_trace,"start %0d %0d",g+904,edges-origin);
   if(cart.take)$fdisplay(record_trace,"match %0d %0d %0d %0d %0d %0h",g+904,edges-origin,cart.idx,cart.first,cart.matched,{cart.at,cart.val});
   if(last)$fdisplay(record_trace,"crc %0d %0d %0d %0d",g+904,edges-origin,cart.count,closed);
 end
'''
            bench.write_text(source.replace("endmodule",trace+"\nendmodule"))
        def run(cmd,args,name):
            if a.prefix and cmd=="vsim":
                args=["-L","altera_mf_ver",*args]
            return run_process(q/(cmd+".exe"),args,wd,a.out/(name+".log"),3200 if a.row_spool else 240)
        run("vlib",["work"],"library")
        run("vlog",["-sv",*(["+define+OVERLAP1192"] if a.held_source else []),*(["+define+RAM1191"] if a.row_reuse else []),*(["+define+ROW1189"]+(["+define+TRACE1190"] if a.native_timing else [])+(["+define+QUEUE1190"] if a.native_queue else []) if a.row_spool else ["+define+ROW1188"] if a.shared_port else []),"C:/altera_lite/25.1std/quartus/eda/sim_lib/altera_mf.v",*files,"rows1187_tb.sv"],"compile")
        def capture_files(suffix=""):
            if not a.prefix:return
            origins={g:seal for g,start,seal in (map(int,r.split()) for r in (wd/"seal-times").read_text().splitlines())}
            shutil.copy(wd/"seal-times",a.out/("seal-times"+suffix))
            numbers=[list(map(int,r.split())) for r in (wd/"blocks").read_text().splitlines()]
            for r in numbers:
                for col in range(4,9):r[col]-=origins[r[0]]
            (a.out/("blocks"+suffix)).write_text("".join(" ".join(map(str,r))+"\n" for r in numbers))
            (a.out/("capture-ready"+suffix)).write_text("".join(f"{r[0]} {r[1]} {r[5]}\n" for r in numbers))
        if a.held_source:
            shutil.copy(ROOT.parent/"probes/nes-delta231/test07/frame964.metadata",wd)
            fixture(wd,a.source,6,events)
            with (wd/"targets").open("w") as dest:
                lines=iter((wd/"frames").read_text().splitlines())
                for _ in range(71):
                    g,n,b,p,c=map(int,next(lines).split())
                    group_rows=[next(lines) for _ in range(n)]
                    if 950<=g+904<=963:
                        print(g,n,file=dest)
                        print(*group_rows,sep="\n",file=dest)
                    for _ in range(b+p+(c if p else 1)):next(lines)
            log=run("vsim",["-c","rows1187_tb","-do","onerror {quit -code 1};run -all;quit -f"],"held")
            if "PASS1192 14 consecutive captures" not in log:raise ValueError("held source or recovery failed")
            for name in ("returns","d1.hex","blocks"):
                shutil.copy(wd/name,a.out/name)
            capture_files()
            return
        if a.stop_write_only:
            fixture(wd,a.source,6,events)
            log=run("vsim",["-c","rows1187_tb","+stop_write","-do","run -all;quit -f"],"stop_write")
            assert "PASS1191 STOP during SRAM write" in log
            return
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
            if a.native_timing:
                for name in ("input-timing","d1.hex"):shutil.copy(wd/name,a.out/name)
            return
        for i,lead in enumerate((6,24)):
            fixture(wd,a.source,lead,events)
            if a.guards_only:break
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
                log=run("vsim",["-c","rows1187_tb",*extra,*(["+block_calendar"] if a.block_calendar else []),"-do","onerror {quit -code 1};run -all;quit -f"],f"phase{i}")
            except Exception:
                if a.row_spool:
                    for name in ("returns","durations","journal"):
                        if (wd/name).is_file():shutil.copy(wd/name,a.out/f"{name}-last.txt")
                raise
            if a.block_calendar:
                shutil.copy(wd/"blocks",a.out/f"blocks{i}.txt")
                capture_files(f"{i}.txt")
            assert "PASS1187" in log
            shutil.copy(wd/"durations",a.out/f"durations{i}")
            shutil.copy(wd/"journal",a.out/f"journal{i}.txt")
            if a.record_calendar:
                shutil.copy(wd/"record-calendar",a.out/f"record-calendar{i}.txt")
                shutil.copy(wd/"memory-calendar",a.out/f"memory-calendar{i}.txt")
            if a.row_spool:shutil.copy(wd/"returns",a.out/f"returns{i}.txt")
            if a.native_timing:
                for name in ("input-timing","d1.hex"):shutil.copy(wd/name,a.out/name)
            if a.shared_port:shutil.copy(wd/"port-times",a.out/f"port{i}.txt")
        if a.positive_only:return
        if a.partial_e1:
            log=run("vsim",["-c","rows1187_tb","+partial_e1","-do","run -all;quit -f"],"partial_e1")
            assert "PASS1198 partial E1" in log
        if a.prefix:
            log=run("vsim",["-c","rows1187_tb","+prefix_stop","+during_capture","+raster_period","-do","run -all;quit -f"],"prefix_stop")
            assert "PASS1194 STOP after tentative D2" in log
        if a.native_queue:
            for guard in (("next_capture","cancel_queue","damage_ring","stop_write") if a.row_reuse else ("next_capture","cancel_queue")):
                log=run("vsim",["-c","rows1187_tb","+"+guard,"-do","run -all;quit -f"],guard)
                assert ("PASS1191" if guard in ("damage_ring","stop_write") else "PASS1190") in log
        for neg in ((1,2,3,4,5) if a.row_reuse else (1,2,3,4) if a.shared_port or a.row_spool else (1,2,3) if "snapshot_rejected" in (wd/"nes_row_cart1187.sv").read_text() else (1,2)):
            log=run("vsim",["-c","rows1187_tb","-gNEG="+str(neg),"-do","onerror {quit -code 1};run -all;quit -f"],f"guard{neg}")
            assert ("PASS1191 independent" if neg==5 else "PASS1187 guard") in log

if __name__=="__main__":main()
