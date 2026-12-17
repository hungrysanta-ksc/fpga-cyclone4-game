# SPDX-License-Identifier: MIT
"""Check shared-pin schedules against both linked firmware and 65816 reads."""
import binascii,json,re,struct,sys,tempfile
from pathlib import Path
import report_nes_handoff1231 as old
from report_nes_handoff1231 import prev,linked,chain,v,base,cycles,view,pairs
from arm_nes_receipt1232 import Run,ELF,ROOT,RECEIVER,VIDEO,RESIDENT,SPI
from replay_nes_receipt1232 import EARLY,RETRY,FIRST,RECEIPT

old.ELF=ELF
old.bind()


def together(folder,p,pins,subset=base.FRAMES):
    log=(folder/f"game-{p}.log").read_text()
    stamps=re.findall(r"^# RETIRE1218 (\d+) (\d+) (\d+)",log,re.M)
    retire={int(g):int(t) for phase,g,t in stamps if int(phase)==p}
    packets=list(map(bytes.fromhex,(prev.P/"nes-window1218/output.txt").read_text().splitlines()))
    sides=chain.defaultdict(list)
    with (folder/f"game-{p}.txt").open() as f:
        for line in f:
            if line.startswith("SIDE28 "):
                _,g,t,a,n,payload,u=line.split()
                sides[int(g)].append((int(t),int(a),int(n),bytes.fromhex(payload),int(u)))
    result={}
    for g in subset:
        bus=pins[g]
        a,b=sides[g]
        assert a[2]==40 and b[2]==20 and a[3]+b[3]==packets[g-907]
        assert a[0]==bus[3][1] and b[0]==bus[5][1]
        assert a[-1]<retire[g]<b[1]
        result[g]=sorted(bus+[(a[1],a[-1],a[3],bytes(40)),(b[1],b[-1],b"\xe0"+bytes(19),b[3])])
    return result,retire


def feedback(folder,cpu,p,joined,retire,org):
    # The feedback pass changes some empty status polls between two
    # generations. Neither side may move them across a queue write.
    original=ROOT/("cpu01" if folder.name=="chain03" else "cpu02")
    a,b=[s/f"s1-p{p}-c1" for s in (original,cpu)]
    for name in ("polls.txt","events","dma-events","oam-port","sides.txt"):
        assert (a/name).read_bytes()==(b/name).read_bytes(),(p,name)
    shifted=[]
    for x,y in zip(base.old.rows(a/"queue.log"),base.old.rows(b/"queue.log"),strict=True):
        if x==y:continue
        g=x[0]
        assert g==y[0] and x[2:]==y[2:]==[1,0x6000,0]
        assert retire[g-1]<min(x[1],y[1])-org<=max(x[1],y[1])-org<joined[g][0][0]
        shifted.append([g,x[1]-org,y[1]-org])
    return shifted

class FullReference(old.Producer):
    """Prepare the legacy SPI responses and a clean cold planner oracle."""
    def transfer(self,uc,addr,size,user):
        super().transfer(uc,addr,size,user)
        _,src,dst,n=(uc.reg_read(reg) for reg in old.REGS)
        self.trace.append((bytes(uc.mem_read(src,n)),bytes(uc.mem_read(dst,n))))


def fallback(c,ref):
    # Use a roomy reservation to test data and ownership, not speed.
    a=c.time//3+100000
    for tx,rx in ref.trace:
        duration=round((11214286+24178572+len(tx)*3072000)/46560)
        c.bus.append((a,a+duration,tx,rx))
        a+=duration+200000
    c.point="restart"
    fn=c.sym("transfer")
    for _ in ref.blocks[:-1]:
        assert c.invoke("nes_native165_poll",RECEIVER,fn,c.ctx)
    assert c.invoke("nes_native165_prepare",RECEIVER,1,fn,c.ctx)
    assert c.invoke("nes_native165_poll",RECEIVER,fn,c.ctx)
    assert not c.bus and c.uc.mem_read(RECEIVER+8964,1)==b"\4"
    # Control the two downstream writers as ready, matching the planner oracle.
    # Leave the actual reset, stale masks, slots and generation untouched.
    field=bytes(c.uc.mem_read(RESIDENT,3216)).index(struct.pack("<I",c.sym("offer527")))
    v.write(c,RESIDENT+field,c.guard|1)
    assert c.invoke("nes_native_video211_plan",RECEIVER,c.symbols["native_palette165"],VIDEO,RESIDENT)
    assert c.uc.mem_read(RESIDENT+3168,8)==b"\xff"*8
    assert c.uc.mem_read(VIDEO+8704,4096)==ref.video[8704:12800]
    assert c.uc.mem_read(VIDEO+15903,1)==b"\1"
    c.invoke("nes_native165_consumed",RECEIVER)
    assert c.uc.mem_read(RECEIVER+8964,1)==b"\0"


def faults(video,bus,timer,tick):
    blocks=[bytes.fromhex(b) for g,i,b in (line.split() for line in old.D1.read_text().splitlines()) if g=='905']
    ref=FullReference(ELF)
    chain.pace.reset(ref)
    ref.trace=[]
    ref.save=True
    ref.measure(905,blocks)
    result=dict(fallback_blocks=len(blocks),transfers=len(ref.trace),map_bytes=4096)
    for mode in ("cancel","expired","changed","stop","crc","token","elapsed","e0","stale","ready"):
        c=Run(video,timer,tick)
        stream=list(bus)
        if mode in ("crc","token","e0","stale","ready"):
            i=3 if mode in ("crc","token","ready") else 7
            a,u,tx,rx=stream[i]
            assert tx[0]==(208 if i==3 else 224)
            faulty=bytearray(rx)
            if mode=="ready":
                faulty[:]=next(r for _,_,t,r in stream[i+1:] if t[0]==208 and r[2]&1)
            elif mode in ("crc","e0"):
                faulty[-1]^=1
            else:
                faulty[4 if i==3 else 7]^=1
                faulty[-1]=v.crc(faulty[1:-1],8)
            stream[i]=a,u,tx,bytes(faulty)
        if mode=="ready":
            c.begin(970,stream,0,mode)
            assert c.step() and c.uc.mem_read(RECEIVER+8982,1)[0] and not c.sent
            pos=next(i for i,x in enumerate(stream) if i>3 and x[2][0]==209)
            c.bus=chain.deque(stream[pos:pos+3])
            assert c.step() and not c.sent and not c.bus
            assert [x[0] for x in c.transactions[-3:]]==[209,210,208]
            result[mode]="priority"
            continue
        delay,point=(3247,"entry") if mode=="elapsed" else (1800,mode)
        assert not c.frame(970,stream,delay,point),mode
        if mode=="elapsed":assert c.admission==[5452,7201]
        code=c.uc.mem_read(c.ctx+1406,1)[0]
        count=len(c.transactions)
        assert code and not c.step() and len(c.transactions)==count
        assert c.sent==int(mode in ("stop","e0","stale"))
        c.cold()
        fallback(c,ref)
        result[mode]=code
    return result


def phase(folder,dest,cpu,p,mode,*,journal=None,extend=None):
    pixels,words,wire,cdc,patches,pins=chain.split(folder,dest,p)
    bench=base.measurements(folder,p)
    with tempfile.TemporaryDirectory() as t:
        ref=chain.split(old.ROOT/folder.name,Path(t),p)
    assert pixels==ref[0] and patches==ref[4]
    joined,retire=together(folder,p,pins)
    queue=base.old.rows(cpu/f"s1-p{p}-c1/queue.log")
    org=view(cpu,p)[0][-6][2]-305881-bench[970][1]
    frames={}
    for g in base.FRAMES:
        src=words[g]
        refwords=[w for _,w in ref[1][g]]
        counts=21
        if extend:
            refwords=extend(refwords)
            counts=next(i for i,x in enumerate(refwords) if x[:2]==b"\xe0\x05")
        assert [w for _,w in src]==refwords
        shifts=[u-t for (u,_),(t,_) in zip(src,ref[1][g],strict=True)]
        assert not any(shifts[5:21] if extend else shifts[5:-1])
        assert chain.raw_rows(src)==pixels[g][193][2:258]+pixels[g][194][2:258]
        stream=wire[g]
        values=prev.old.blocks([x for _,x in src])
        assert len(values)==5 and len(values[0])==252
        payloads=[x for x in stream if x[1]==209]
        for j,((i,_,n,t,u,r,b),value) in enumerate(zip(payloads,values,strict=True)):
            assert i==j and b[:-2]==value and n==len(b)+1
            assert binascii.crc_hqx(b[:-2],65535)==int.from_bytes(b[-2:],"big")
        _,start,release,ready,poll,dma,ack,*_=bench[g]
        d1=[t-start for i,op,n,t,u,r,b in payloads]
        d2=[u-start for i,op,n,t,u,r,b in stream if op==210]
        bus=joined[g]
        assert all(a[1]<b[0] for a,b in zip(bus,bus[1:]))
        receipt=bus[3][1]
        assert bus[0][0]-start==FIRST
        if journal is None:
            assert receipt-start==RECEIPT
        else:
            assert [(tx[0],a-start) for a,_,tx,_ in bus]==journal[g]
        assert 0<src[20][0]-start<FIRST<d1[0]<d2[0]<receipt-start<305881<src[counts][0]-start<d1[1]
        assert src[-2][0]<cdc[g]<src[-1][0] and cdc[g]>start+ack
        e1,e0=bus[4],bus[7]
        delta=RETRY if mode=="retry" else EARLY
        if journal is None:
            assert e1[0]-receipt in (delta-1,delta)
        else:
            assert receipt<e1[0]<e1[1]<retire[g]<e0[0]
        first=next(t for h,t,o,r,b in queue if h==g and r==0x6000 and b)
        # Keep the original three-clock reserve for scheduled runs.
        # A free-running trace can also *observe* an earlier positive
        # read. Report reserve violations separately from bus correctness.
        if journal is None:
            assert first-org-e1[1]>=3
        else:
            assert first-org-e1[1]>=2
        assert e0[1]<src[counts][0]
        frames[g]=dict(record_delay=shifts[:5],commit_shift=shifts[-1],first_block=src[20][0]-start,first_d1=d1[0],first_d2=d2[0],
            receipt=receipt-start,enqueue=e1[0]-start,enqueued=e1[1]-start,
            read_after_cs=first-org-e1[1],retired=retire[g]-start,credit_end=e0[1]-start,
            counts=src[counts][0]-start,second_d1=d1[1],release=release,end_d2=d2[-2],
            commit_d2=d2[-1],after_ack=d2[-1]-ack,
            after_next=d2[-1]+start-bench[g+1][1] if g<975 else None,
            empty=sum(1 for _,_,tx,rx in bus if tx[0]==208 and not rx[2]&1))
    log=(folder/f"game-{p}.log").read_text()
    warnings=lambda data:sorted(line for line in data.splitlines() if line.startswith("# ** Warning"))
    assert warnings(log)==warnings((old.ROOT/folder.name/f"game-{p}.log").read_text())
    totals=re.findall(r"^# PASS1226 +([0-9 ]+)$",log,re.M)
    pushed,popped,peak,traffic,_=map(int,totals[0].split())
    assert pushed==popped==sum(map(len,words.values()))
    assert traffic==sum(len(tx) for bus in pins.values() for _,_,tx,_ in bus)
    prior=base.old.result(1231)[mode][str(p)]
    return dict(frames=frames,peak=peak,records=popped,traffic=traffic,warnings=len(warnings(log)),
        previous_transactions=prior["transactions"]+len(base.FRAMES)*2,
        shifted_empty_reads=feedback(folder,cpu,p,joined,retire,org),
        traffic_with_output=sum(len(tx) for bus in joined.values() for _,_,tx,_ in bus),
        transactions=sum(map(len,joined.values())),
        previous_bytes=prior["traffic_with_output"]),words,joined


def run_path(folder,cpu,mode,timer,tick,*,foreground=None):
    inputs={}
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)
        for p in (6,24):
            z,words,joined=phase(folder,dest,cpu,p,mode)
            inputs[p]=z
            video,z["producer"]=old.produce(words)
            z["foreground"]=(foreground or exercise)(video,joined,timer,tick,mode)
            if mode=="retry":z["recovery"]=faults(video,joined[970],timer,tick)
        log=(folder/"game-6.log").read_text()
        delay=int(re.search(r"^# COMMIT1225 +973 +(\d+)",log,re.M)[1])
        edge=base.measurements(folder,6)[973][6]+delay
        assert delay>=5 and edge<=base.old.result(1228)["retire973"]
        output=base.report(dest,cpu,retire973=edge)
        inputs[6]["retire973"]=edge
    for p,z in inputs.items():
        native=output["phases"][p]
        z.update({k:native[k] for k in ("trace","intervals","latest","ack")})
        events,polls=view(cpu,p)
        z["queue"]=prev.queue(cpu,p)
        z["pair_check"]=pairs(cpu/f"s1-p{p}-c1",events)
        assert z["ack"]==z["queue"]["last_ack"]==events[-1][7]
        z["ack_delta"]={k:z["ack"]-base.old.result(k)["phases"][str(p)]["ack"] for k in (1228,1229,1230)}
        assert z["ack_delta"][1230]<0
        ref=base.old.result(1231)[mode][str(p)]
        z["ack_delta"][1231]=z["ack"]-ref["ack"]
        for g,x in z["frames"].items():
            check=native["frames"][g]
            x.update({k:check[k] for k in ("ready","dma_margin","new_poll_margin","ack_shift","map_count",
                "mask_on","write_offset","commit_delay","conflicts","hits","misses","display_line",
                "bg_mismatch","obj_mismatch","prg","apu")})
            assert not x["ack_shift"] and x["after_ack"]>0 and x["release"]<=35102
            before=ref["frames"][str(g)]
            for k in ("release","ready","bg_mismatch","obj_mismatch"):
                assert json.loads(json.dumps(x[k]))==before[k],(k,g)
            assert x["dma_margin"]>x["new_poll_margin"]>0
    return inputs


def exercise(video,joined,timer,tick,mode):
    cases={}
    retry=mode=="retry"
    for delay in ((996,1800,3000,3246) if retry else (0,256,512,768,995)):
        for point in (("entry",) if delay in (995,996,3246) else ("none","entry","wake","early","cs")):
            c=Run(video,timer,tick)
            ages=[]
            for g in base.FRAMES:
                # Probe exact DWT boundaries separately from the fixed-delay sweep.
                # Subsequent frames pay 12 more cycles for the serial check.
                d=delay-12 if delay in (995,996,3246) and ages else delay
                assert c.frame(g,joined[g],d,point)
                assert c.sent==1 and c.retry==int(retry)
                assert len(c.admission)==2+int(retry)
                first,last=c.admission[0],c.admission[int(retry)]
                assert (first>3200)==retry and last<=7200
                if delay==995:assert first==3200
                if delay==996:assert first==3201
                if delay==3246:assert last==7200
                ages.append([first,last])
            assert all((setup,post)==(942,2031) for _,setup,post,_ in c.transactions)
            assert len(c.transactions)==sum(map(len,joined.values()))
            assert min(map(min,c.slack.values()))>0
            cases[f"{delay}_{point}"]=dict(margin={f"{op:02X}":min(a) for op,a in c.slack.items()},
                receipt_margin=min(x[1] for x in c.receipts),return_cost=max(x[0] for x in c.receipts),
                admission=list(map(max,zip(*ages))),wakeups=len(c.waits))
    return dict(cases=cases,frames=len(cases)*len(base.FRAMES),retry=retry)


def report():
    for cpu,tag in (("cpu05","03"),("cpu06","04")):
        old.validate_cpu(ROOT/cpu,ROOT/("fault"+tag),ROOT/("stop"+tag))
    with tempfile.TemporaryDirectory() as t:
        prior=linked.prior
        prior.rows.ELF=old.CONTROL/"link01/candidate/image.elf"
        before=list(prior.rows.schedule())
        prior.rows.ELF=prior.sender.ELF=ELF
        # The old estimated gap columns include the newly armed sleep.
        # The SV host uses explicit reservations and does not read them.
        after=list(prior.rows.schedule())
        assert all(x[:5]==y[:5] for x,y in zip(before,after,strict=True))
        out=Path(t)/"out"
        assert set(prior.sender.packets(out))=={(399,17,98,449)}
        assert out.read_bytes()==(prev.P/"nes-window1218/output.txt").read_bytes()
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    out=prev.safeguards(ROOT/"guards01",root=ROOT,link="link02",fault="fault04",
                        board_stage=linked.stage,cpu="cpu06")
    out["legacy_gap_changes"]=sum(a!=b for a,b in zip(before,after,strict=True))
    out["cpu_rejected"].append("stop_during_final_oam")
    costs=old.profile(ELF)
    out["driver"]=dict(arm_clocks=["to_cs_low","cs_to_dma","completion_to_cs_high","return"],
                       clocks=costs,timer=timer,tick=tick,cpi=3)
    out["legacy_D1"]=base.old.digest(old.D1)
    out["retry"]=run_path(ROOT/"chain03",ROOT/"cpu05","retry",timer,tick)
    out["normal"]=run_path(ROOT/"chain04",ROOT/"cpu06","normal",timer,tick)
    out["last_frame"]={}
    for p in (6,24):
        out["last_frame"][p]={k:old.diagnostics(cpu,p) for k,cpu in
            (("1230",old.CONTROL/"cpu04"),("normal",ROOT/"cpu06"),("retry",ROOT/"cpu05"))}
        before=old.before_anchor(costs,p)
        assert before["shortfall"]==9087
        for name in ("normal","retry"):
            z=out[name][p]
            q=z["foreground"]["cases"]
            saved=z["previous_transactions"]-z["transactions"]
            assert 0<saved*8==z["previous_bytes"]-z["traffic_with_output"]
            assert all(x["first_d2"]<x["receipt"]<x["enqueue"] for x in z["frames"].values())
            assert all(x["receipt_margin"]>0 for x in q.values())
            assert z["frames"][975]["commit_d2"]>z["frames"][975]["end_d2"]
        out["last_frame"][p]["old_slot"]=before
    out["scope"]=(
        "907..975 continuous 65816, 970..975 live NES RTL, shared SRAM/ROM and SPI. "
        "Linked ARM checkpoints with previous BUILD from the full archived D1 planner, "
        "not boot or planner WCET. Replayed pin slots, waiting at CS low when early. "
        "Ready DMA registers, CPI 3, measured ISR costs and conservative wire rate. "
        "Original release and later ARM COMMIT are distinct. "
        "Cold restart replays 17 blocks and checks a 4 KiB map with ready writers. Unconstrained IO, physical FPS and "
        "pixel identity remain open.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())
