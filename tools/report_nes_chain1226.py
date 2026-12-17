# SPDX-License-Identifier: MIT
"""Cross-check streaming source words, SPI wire CRC, ARM and PPU frames."""
from pathlib import Path
from collections import defaultdict, deque
import binascii, json, re, sys, tempfile, shutil
import report_nes_chain1225 as base
from test_nes_service1217 import ELF, pace
from test_nes_input1194 import layout
from run_nes_input_arm1192 import RECEIVER, REGS, SPI
from build_nes_game164 import RGB
from test_nes_local1220 import P

def split(folder,dest,lead):
    # The previous report reserves I for CPU writes.
    pixels={}
    words=defaultdict(list)
    wire=defaultdict(list)
    cdc={}
    patches=defaultdict(list)
    pins=defaultdict(list)
    g=None
    for name in ("abort",f"game-{lead}"):
        shutil.copy(folder/(name+".log"),dest)
    name=f"game-{lead}.txt"
    with (folder/name).open() as src,(dest/name).open("w") as out:
        for line in src:
            x=line.split()
            if x[0]=="F":
                g=int(x[1])
                pixels[g]=[bytearray() for _ in range(240)]
            if x[0]=="X":
                _,y,d,c,e=x
                row=pixels[g][int(y)]
                assert len(row)==int(d) and int(e,16)==0
                row.append(int(c,16))
            elif x[0]=="BUS":
                pins[int(x[1])].append((int(x[2]),int(x[3]),bytes.fromhex(x[4]),bytes.fromhex(x[5])))
            elif x[0]=="PATCH":
                patches[g].append(tuple(map(int,x[1:])))
            elif x[0]=="S":
                w=int(x[2],16)
                k=w>>93
                gen=w>>77&65535
                n=(8,1,7,5,7,1,2,8)[k]
                packed=((k<<13)|(w>>64&8191)).to_bytes(2,"big")+gen.to_bytes(2,"big")
                words[gen+969].append((int(x[1]),packed+(w&((1<<(8*n))-1)).to_bytes(n,"big")))
            elif x[0]=="K" and len(x)==4:
                assert x[3]=="1" and int(x[2])+969 not in cdc
                cdc[int(x[2])+969]=int(x[1])
            elif x[0]=="I" and len(x)==8:
                h,*event=map(int,x[1:])
                payload=bytearray()
                wire[h].append((*event,payload))
            elif x[0]=="Y":
                payload.append(int(x[1],16))
            else:
                out.write(line)
    return pixels,words,wire,cdc,patches,pins


def visible(g,rows):
    palette=[bytes.fromhex(x) for x in RGB]
    target=(P/f"nes-geometry230/capture02/frame-{g:04d}.rgb").read_bytes()
    assert len(target)==240*768
    scores=[]
    for delay in range(9):
        diff={}
        for y in range(8,232):
            assert len(rows[y])==264
            xs=[x for x,c in enumerate(rows[y][delay:delay+256])
                if palette[c]!=target[768*y+3*x:768*y+3*x+3]]
            if xs:diff[y]=(len(xs),min(xs),max(xs))
        scores.append((sum(n for y,(n,_,_) in diff.items() if not 190<=y<=196),delay,diff))
    scores.sort()
    total,delay,lines=scores[0]
    return dict(dot=delay,outside=total,next_best=scores[1][0],errors=sum(d[0] for d in lines.values()),
                split={y:r for y,r in lines.items() if 190<=y<=196},
                mismatch_rows=len(lines),capture_dot2=sum(d[0] for d in next(x[2] for x in scores if x[1]==2).values()))

def raw_rows(records):
    raw=[]
    for _,b in records:
        tag=int.from_bytes(b[:2],"big")
        if not 0xf000<=tag<0xf800:continue
        assert tag-0xf000==len(raw)
        packed=int.from_bytes(b[4:],"big")
        n=packed>>60
        if not n:
            n=packed>>6
            assert 10<=n<=256
            raw.extend([packed&63]*n)
        else:
            assert 1<=n<=10
            raw.extend((packed>>(6*j))&63 for j in reversed(range(n)))
    assert len(raw)==512
    return bytes(raw)


class PinReceiver(pace.Receiver):
    """Run every actual poll against pin replies, with no synthesized D0."""
    def transfer(self,uc,addr,size,userdata):
        _,tx,rx,n=(uc.reg_read(reg) for reg in REGS)
        t,u,request,reply=self.bus.popleft()
        assert len(request)==len(reply)==n and bytes(uc.mem_read(tx,n))==request
        uc.mem_write(rx,reply)
        uc.reg_write(REGS[0],1)
        gap=self.pending+self.insns-self.previous
        self.pending=0
        self.previous=self.insns
        assert abs((t-self.end)*46560-gap*35712)<=46560,(self.g,request[0],t,self.end,gap)
        assert abs((u-t)*46560-(2400000+3072000*n))<=46560
        self.end=u

    def step(self,name,*args):
        self.previous=0
        before=len(self.bus)
        result=self.call("nes_native165_"+name,[RECEIVER,*args])
        self.pending+=self.insns-self.previous
        self.idle+=int(name=="poll" and before==len(self.bus))
        assert name=="consumed" or result==1,(self.g,name,before)
        assert self.idle<=20000

    def all_frames(self,pins,words,bench):
        pace.reset(self)
        self.end=bench[970][1]
        self.pending=0
        _,fields=layout(ELF)
        out={}
        for g in base.FRAMES:
            self.g=g
            self.idle=0
            self.bus=deque(pins[g])
            assert self.bus and self.end>=bench[g][1]
            while self.bus:
                if self.bus[0][2][0]==211:
                    self.step("prepare",1,SPI|1,0)
                else:
                    self.step("poll",SPI|1,0)
            assert bytes(self.uc.mem_read(RECEIVER+fields["generation"],2))==(g-969).to_bytes(2,"little")
            assert bytes(self.uc.mem_read(RECEIVER+fields["usage"]+128,512))==raw_rows(words[g])
            self.step("consumed")
            out[g]=self.idle
        return out



def replay_arm(words,wire,cdc,bench,feedback=None,exact=False):
    _,fields=layout(ELF)
    # The 512-slot usage bitmap precedes the 2048-byte raw overlay.
    raw=fields["usage"]+128
    assert fields["generation"]-raw==2048
    arm=pace.Receiver(ELF)
    pace.reset(arm)
    result={}
    trace=(P/"nes-window1217/receiver.txt").read_text().splitlines()
    gap=0
    prev_end=bench[970][1]
    blocks_all={}
    for g in base.FRAMES:
        records=words[g]
        assert records[0][1][:2]==bytes.fromhex("e000")
        assert [int.from_bytes(x[:2],"big") for _,x in records[-2:]]==[0xe001,0xe003]
        body=b"".join(x for _,x in records)
        stream=wire[g]
        blocks=[]
        for j,op,n,t,u,retries,p in stream:
            assert t<u
            if op==209:
                assert j==len(blocks) and len(p)==n-1
                assert binascii.crc_hqx(p[:-2],65535)==int.from_bytes(p[-2:],"big")
                blocks.append(bytes(p[:-2]))
            else:
                assert not p
        assert body==b"".join(blocks)
        blocks_all[g]=blocks
        if g==970:assert pace.cadence(blocks[0])==(4370,138)
        # The bench starts the token and source generation counters from reset.
        m=arm.measure(g-65,blocks)
        # consumed resets the state and status, leaving the raw rows intact.
        assert bytes(arm.uc.mem_read(RECEIVER+fields["patch_count"],1))==bytes([2])
        assert bytes(arm.uc.mem_read(RECEIVER+raw,512))==raw_rows(records)
        actual=[]
        for call in m["blocks"]:
            prev=0
            for event in call["events"]:
                gap+=event["i"]-prev
                actual.append((int(event["op"],16),event["n"],gap))
                prev=event["i"]
                gap=0
            gap+=call["end_i"]-prev
        gap+=m["consume_i"]
        plan=[list(map(int,row.split())) for row in trace if row.startswith(f"{g} ")]
        deltas=[]
        corrections=feedback["frames"][str(g)]["arm_gap_deltas"] if feedback else [0]*len(plan)
        assert len(corrections)==len(plan)
        for a,b,c in zip(actual,stream,plan,strict=True):
            assert a[:2]==b[1:3] and b[1]==c[2]
            cost=c[5]+corrections[len(deltas)]
            deltas.append(a[2]-cost)
            # Verify pin time from actual launched transactions, including
            # every retry and the three ARM cycles per instruction model.
            j,op,n,t,u,retries,_=b
            assert c[1]==j and (not retries or op==208 and c[6])
            span=lambda size:2400000+3072000*size
            gap_ps=cost*35712+retries*(span(8)+c[6]*35712)
            if not exact:
                assert abs((t-prev_end)*46560-gap_ps)<=46560,(g,j,t,prev_end,gap_ps)
            assert abs((u-t)*46560-span(n))<=46560
            prev_end=u
        if feedback:assert not any(deltas),deltas
        _,start,release,ready,poll,dma,ack,*_=bench[g]
        def at(op):
            return [(t-start,u-start) for j,k,n,t,u,r,p in stream if k==op]
        d1=at(209)
        d2=at(210)
        d3,=at(211)
        assert d2[-2][1]<d3[0]<cdc[g]-start<=d3[1]<d1[-1][0]
        assert records[-2][0]<cdc[g]<records[-1][0]
        assert cdc[g]>start+ack
        # A 12-byte deferred BEGIN cannot fill the 244-byte seal threshold.
        # Count a poll as avoidable only if even the source words did not exist.
        assert len(records[0][1])==12 and records[1][0]-start==305882
        available=0
        for built,record in records:
            available+=len(record)
            if available>244:break
        assert available==len(blocks[0]) and built<stream[0][3]
        period=bench[g+1][1]-start if g<975 else None
        result[g]=dict(records=len(records),body=len(body),block_size=list(map(len,blocks)),
                       empty=sum(r for *_,r,p in stream),first_empty=stream[0][5],first_d1=d1[0][0],end_d2=d2[-2][1],
                       d3_received=cdc[g]-start,commit_d2=d2[-1][1],
                       after_ack=d2[-1][1]-ack,after_next=d2[-1][1]-period if period else None,
                       first_source=records[0][0]-start,source_end=records[-2][0]-start,
                       second_source=records[1][0]-start,first_block_queued=built-start,
                       first_d1_after_queue=d1[0][0]+start-built,
                       arm_gap_deltas=deltas,release=release)
    for spoil in ("token","crc"):
        test=pace.Receiver(ELF)
        pace.reset(test)
        test.blocks=blocks_all[970]
        test.prepared=False
        test.spoil=spoil
        assert not test.poll()
    return result


def phase(folder,dest,lead,feedback=None):
    pixels,words,wire,cdc,patches,pins=split(folder,dest,lead)
    bench=base.measurements(folder,lead)
    a=replay_arm(words,wire,cdc,bench,feedback,bool(pins))
    if pins:
        calls=PinReceiver(ELF).all_frames(pins,words,bench)
        for g in base.FRAMES:
            assert calls[g]==128*a[g]["first_empty"]
            a[g]["idle_polls"]=calls[g]
            start=bench[g][1]
            first=pins[g][:a[g]["first_empty"]]
            assert all(tx[0]==208 and not rx[2]&1 for _,_,tx,rx in first)
            a[g]["empty_before_seal"]=sum(u<=start+305881 for _,u,_,_ in first)
            a[g]["empty_before_queued"]=sum(u<=start+a[g]["first_block_queued"] for _,u,_,_ in first)
    for g in base.FRAMES:
        a[g]["pixels"]=visible(g,pixels[g])
        a[g]["raw_bytes"]=len(raw_rows(words[g]))
        a[g]["pixel_clock"]="post-CE" if patches else "CE"
        a[g]["arm_max_shortfall"]=max(a[g]["arm_gap_deltas"])
        r=a[g]["pixels"]
        assert r["dot"]==2 and r["outside"]==0 and r["next_best"]>4000
        assert set(r["split"]).issubset({193,194})
        if feedback:
            assert patches[g]==[(185,0),(186,1)]
            assert a[g]["block_size"]==feedback["frames"][str(g)]["block_size"]
        assert raw_rows(words[g])==pixels[g][193][2:258]+pixels[g][194][2:258]
    text=(folder/f"game-{lead}.log").read_text()
    totals=re.findall(r"^# PASS1226 +([0-9 ]+)$",text,re.M)
    pushed,popped,peak,traffic,empty=map(int,totals[0].split())
    assert pushed==popped==sum(x["records"] for x in a.values())
    assert empty==sum(x["empty"] for x in a.values())
    assert traffic==8*empty+sum(e[2] for rows in wire.values() for e in rows)
    if pins:
        assert sum(len(b) for rr in pins.values() for _,_,b,_ in rr)==traffic
        for g in base.FRAMES:
            a[g]["transactions"]=len(pins[g])
        assert all(x["arm_max_shortfall"]==0 for x in a.values())
    return dict(frames=a,peak=peak,records=popped,traffic=traffic,empty=empty,
                pin_replay=bool(pins),empty_first=sum(row["first_empty"] for row in a.values()))

def report(folder,cpu,feedback=None):
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)
        inputs={p:phase(folder,dest,p,feedback) for p in (6,24)}
        output=base.report(dest,cpu)
        assert inputs[6]["pin_replay"]==inputs[24]["pin_replay"]
        if inputs[6]["pin_replay"]:
            assert feedback
            for p,z in inputs.items():
                # The extra bus turns can move SRAM strobes. Check the
                # independent re-execution, including every negative poll.
                def times(path):
                    with path.open() as src:
                        return [int(s.split()[1]) for s in src if s.startswith(("H ","T "))]
                name=f"game-{p}.txt"
                early=times(folder.parent/"chain01"/name)
                final=times(folder/name)
                shifted=[b-a for a,b in zip(early,final,strict=True) if a!=b]
                z["strobe_shifts"]=shifted
                suffix=f"s1-p{p}-c1"
                assert cpu.name!="cpu01"
                for log in ("access","events","dma-events","polls.txt"):
                    assert base.old.digest(cpu/suffix/log)==base.old.digest(folder.parent/"cpu01"/suffix/log)
            for g in base.FRAMES:
                a=inputs[6]["frames"][g]
                b=inputs[24]["frames"][g]
                assert all(a[k]==b[k] for k in a if k!="after_ack")
        for p,z in inputs.items():
            native=output["phases"][p]
            if z["pin_replay"]:
                z.update({k:sum(row[k] for row in z["frames"].values())
                          for k in ("empty_before_seal","empty_before_queued","idle_polls","transactions")})
            baseline=base.old.result(1225)["phases"][str(p)]
            z.update(trace=native["trace"],intervals=native["intervals"],latest=native["latest"],ack=native["ack"],
                     ack_delta=native["ack"]-baseline["ack"])
            for g,x in z["frames"].items():
                r=native["frames"][g]
                x.update({k:r[k] for k in ("ready","dma_margin","new_poll_margin","ack_shift","map_count",
                       "mask_on","write_offset","commit_delay",
                       "conflicts","hits","misses","display_line","bg_mismatch","obj_mismatch")})
                x["post_ack_ms"]=round((x["after_ack"]-x["ack_shift"])/21477.272,5)
                x["release_delta"]=x["release"]-baseline["frames"][str(g)]["release"]
                x["adjusted_ack_gap"]=x["after_ack"]-x["ack_shift"]
                assert x["adjusted_ack_gap"]>0
                assert x["pixels"]==inputs[6]["frames"][g]["pixels"]
    area=base.prior.placement()
    assert area==base.old.result(1224)["area"]
    guards=base.old.result(1224)["guards"]
    if feedback:
        assert set(guards)=={"guards","stall","late"}
        for name,checks in guards.items():
            log=(folder.parent/"guards01"/(name+".log")).read_text()
            assert "Errors: 0," in log and all(s in log for s in checks)
        assert all(x["ack_shift"]==0 for z in inputs.values() for x in z["frames"].values())
    return dict(arm=base.old.digest(ELF),area=area,guards=guards if feedback else None,
                scope="Live game and SPI pin replay 970..975. Linked ARM transaction gaps at CPI 3, independent ARM parse, "
                      "69-display replay with six live frames, not a hardware FPS or console-pixel claim. 1224 placement reused.",
                measured_feedback=feedback is not None,
                phases=inputs)

if __name__=="__main__":
    folder=Path(sys.argv[1])
    if len(sys.argv)==2:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(phase(folder,Path(tmp),6)))
    else:
        result=report(folder,Path(sys.argv[2]),json.loads(Path(sys.argv[4]).read_text()) if len(sys.argv)>4 else None)
        Path(sys.argv[3]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
