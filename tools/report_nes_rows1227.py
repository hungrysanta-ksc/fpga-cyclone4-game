# SPDX-License-Identifier: MIT
"""Cross-check source records, pins, linked ARM, SRAM and 65816 replay."""
from pathlib import Path
import binascii,json,re,sys,tempfile
import report_nes_chain1226 as chain
from report_nes_chain1226 import base,pace,split,raw_rows,layout,RECEIVER,P
from test_nes_rows1227 import ROOT,ELF,reorder,blocks,schedule
from build_nes_rows1227 import stage
from verify_nes_service1217 import guard_cases,runtime_probe

PRIOR=P/"nes-window1226/chain03"
FRAMES=base.FRAMES


def negatives(original):
    vectors=blocks(reorder(original))
    first,late=vectors[:2]
    assert len(first)==252 and late[:2]==bytes.fromhex("e005")
    cpu=pace.Receiver(ELF)
    def packet(data,token=0):
        addr=0x20030000
        cpu.uc.mem_write(addr,data)
        return cpu.call("nes_native165_packet",[RECEIVER,token,addr,len(data)])
    def flip(buf,i):
        return buf[:i]+bytes([buf[i]^1])+buf[i+1:]
    count=0
    for pos in range(12,252,12):
        for bad in (flip(first,pos+1),flip(first,pos+3),first[:pos+11]):
            pace.reset(cpu)
            assert not packet(bad)
            count+=1
        pace.reset(cpu)
        assert packet(first[:pos+12])
        if pos<240:
            assert not packet(late,1)
            count+=1
        pace.reset(cpu)
        assert packet(first[:pos+12])
        assert packet(bytes.fromhex("e00200010000000000000001"),1)
        # A new declaration starts from an empty receiver after abort.
        assert packet(first,2) and packet(late,3)
    for i in range(160):
        pace.reset(cpu)
        p=16+(i//8)*12+i%8
        assert packet(first[:p]+b"\xff"+first[p+1:])
        assert not packet(late,1)
    for spoil in ("token","crc"):
        cpu=pace.Receiver(ELF)
        pace.reset(cpu)
        cpu.blocks=vectors
        cpu.prepared=False
        cpu.spoil=spoil
        assert not cpu.poll()
    # Losing the direct path after a complete prefix must request a full map.
    pace.reset(cpu)
    assert packet(first)
    assert not packet(late[:5]+b"\x34"+late[6:],1)
    # A complete ordinary map after the prefix must still be accepted.
    pace.reset(cpu)
    assert packet(first)
    groups=late[6]>>2
    entries=[(4096+i).to_bytes(2,"big")+first[2:4]+bytes(8) for i in range(0,groups*33,4)]
    token=1
    for i in range(0,len(entries),21):
        assert packet(b"".join(entries[i:i+21]),token)
        token+=1
    assert packet(late[:5]+b"\x34"+late[6:12],token)
    return dict(fallback_map=groups*33,bad_record=count,bad_group=160,abort_restart=20,missing_map=1,token_crc=2)


def pace_control(lead):
    # Exact pre-header cadence. Bound the first positive reply between the
    # last empty and first positive D0 samples. Keep arrival and start fixed.
    with tempfile.TemporaryDirectory() as t:
        *_,pins=split(PRIOR,Path(t),lead)
    control={}
    for g,j,op,n,_,gap,again,first,alt in schedule(False):
        if op!=208 or j:continue
        bus=pins[g]
        at=next(i for i,(_,_,tx,rx) in enumerate(bus) if tx[0]==208 and rx[2]&1)
        assert at and first==again
        step=again*35712+2400000+3072000*8
        def polls(k):
            return ((bus[k][0]-bus[0][0])*46560+step-1)//step
        control[g]=dict(first_empty=at,pace_only_range=[polls(at-1),polls(at)])
    return control


def phase(folder,dest,lead):
    pixels,words,wire,cdc,patches,pins=split(folder,dest,lead)
    with tempfile.TemporaryDirectory() as t:
        old=split(PRIOR,Path(t),lead)
        assert pixels==old[0] and patches==old[4]
        for g in FRAMES:
            assert [x for _,x in words[g]]==reorder(old[1][g]),g
    bench=base.measurements(folder,lead)
    chain.ELF=ELF
    arm=chain.PinReceiver(ELF)
    calls=arm.all_frames(pins,words,bench)
    control=pace_control(lead)
    _,fields=layout(ELF)
    reference=pace.Receiver(ELF)
    pace.reset(reference)
    frames={}
    for g in FRAMES:
        src=words[g]
        stream=wire[g]
        _,start,release,ready,poll,dma,ack,*_=bench[g]
        values=blocks([x for _,x in src])
        assert len(values[0])==252
        for j,(i,_,n,t,u,r,p) in enumerate(x for x in stream if x[1]==209):
            assert i==j and p[:-2]==values[j] and n==len(p)+1
            assert binascii.crc_hqx(p[:-2],65535)==int.from_bytes(p[-2:],"big")
        reference.measure(g-65,values)
        assert bytes(reference.uc.mem_read(RECEIVER+fields["rows"],224))==b"".join(x[4:] for _,x in old[1][g][2:30])
        assert raw_rows(src)==pixels[g][193][2:258]+pixels[g][194][2:258]
        d1=[t-start for _,k,n,t,u,r,p in stream if k==209]
        d2=[u-start for _,k,n,t,u,r,p in stream if k==210]
        empty=[r for _,k,n,t,u,r,p in stream if k==208]
        assert 0<src[20][0]-start<d1[0]<d2[0]<305881<src[21][0]-start<d1[1]
        assert src[-2][0]<cdc[g]<src[-1][0] and cdc[g]>start+ack
        assert calls[g]==255*(empty[0]+max(0,empty[1]-1)),(calls[g],empty)
        frames[g]=dict(records=len(src),body=sum(map(len,values)),first_block_queued=src[20][0]-start,
            first_d1=d1[0],first_d2=d2[0],counts=src[21][0]-start,second_d1=d1[1],
            release=release,end_d2=d2[-2],commit_d2=d2[-1],after_ack=d2[-1]-ack,
            after_next=d2[-1]+start-bench[g+1][1] if g<975 else None,empty=sum(empty),
            retries=empty,idle_polls=calls[g],transactions=len(pins[g]),control=control[g])
    log=(folder/f"game-{lead}.log").read_text()
    totals=re.findall(r"^# PASS1226 +([0-9 ]+)$",log,re.M)
    pushed,popped,peak,traffic,empty=map(int,totals[0].split())
    assert pushed==popped==sum(map(len,words.values()))
    assert empty==sum(x["empty"] for x in frames.values())
    assert traffic==sum(len(tx) for bus in pins.values() for _,_,tx,_ in bus)
    return dict(frames=frames,peak=peak,records=popped,traffic=traffic,empty=empty,
                transactions=sum(map(len,pins.values())),idle_polls=sum(calls.values()))


def report(folder,cpu,guards):
    prior=base.old.result(1226)
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)
        bad=negatives(split(PRIOR,dest,6)[1][970])
        inputs={p:phase(folder,dest,p) for p in (6,24)}
        output=base.report(dest,cpu)
        for p,z in inputs.items():
            old=prior["phases"][str(p)]
            path=f"s1-p{p}-c1"
            for log in ("access","events","dma-events"):
                assert base.old.digest(cpu/path/log)==base.old.digest(PRIOR.parent/"cpu01"/path/log)
            before=base.old.rows(PRIOR.parent/"cpu01"/path/"polls.txt")
            after=base.old.rows(cpu/path/"polls.txt")
            # A queue collision can shift the ready edge without changing
            # the 65816's preceding or successful poll.
            moved={}
            for a,b in zip(before,after,strict=True):
                assert a[:1]+a[2:]==b[:1]+b[2:]
                if b[1]!=a[1]:moved[a[0]]=b[1]-a[1]
            z["ready_shift"]=moved
            native=output["phases"][p]
            z.update({k:native[k] for k in ("trace","intervals","latest","ack")})
            z["ack_delta"]=z["ack"]-old["ack"]
            assert z["traffic"]<old["traffic"] and z["empty"]<old["empty"]
            for g,x in z["frames"].items():
                ref=old["frames"][str(g)]
                v=native["frames"][g]
                x.update({k:v[k] for k in ("ready","dma_margin","new_poll_margin","ack_shift","map_count",
                  "mask_on","write_offset","commit_delay","conflicts","hits","misses","display_line","bg_mismatch","obj_mismatch")})
                assert not x["ack_shift"] and x["after_ack"]>0
                for k in ("first_d1","end_d2","commit_d2","release"):
                    x[k+"_delta"]=x[k]-ref[k]
                assert x["first_d1_delta"]<0 and x["commit_d2_delta"]<0
    area=base.old.area(ROOT/"fit01",stage,1223)
    changed=area["changed_inputs"]
    area["changed_inputs"]={k:v for k,v in changed.items() if base.old.digest(P/"nes-window1223/fit02/inputs"/k)!=v}
    sta=(ROOT/"fit01/output_files/board.sta.summary").read_text()
    slack={}
    for kind in ("Setup","Hold","Recovery","Removal","Minimum Pulse Width"):
        values=re.findall(r"^Type .*?"+kind+r".*?\nSlack : ([-.0-9]+)",sta,re.M)
        if values:slack[kind]=min(map(float,values))
    assert "Setup" in slack and "Hold" in slack and min(slack.values())>=0 and "Slack : -" not in sta
    checks=prior["guards"]|{"aborts":["PASS1227 stop=21 direct=1 fallback=1"]}
    for name,markers in checks.items():
        log=(guards/(name+".log")).read_text()
        assert "Errors: 0," in log and all(s in log for s in markers)
    costs=(ROOT/"fit01/output_files/board.fit.rpt").read_text()
    area["board"]["labs"]=int(re.search(r"Total LABs:  partially or completely used +; (\d+) / 963",costs)[1])
    linked=json.loads((ROOT/"link02/link.json").read_text())["candidate"]
    assert linked["free"]>=0 and linked["bytes"]+linked["free"]==212992
    return dict(arm=base.old.digest(ELF),linked=linked,area=area,slack_ns=slack,guards=checks,negative=bad,phases=inputs,
       timer_cases=guard_cases(ELF,22400),runtime=runtime_probe(ELF,22400),
       scope="Live 970..975, same pins replayed on linked ARM at CPI3. Pace-only range uses 1226 availability brackets. "
             "69 frame output replay, shared timestamps checked on both leads. No physical FPS or main-loop IRQ claim.")


if __name__=="__main__":
    if len(sys.argv)==2:
        with tempfile.TemporaryDirectory() as t:
            print(json.dumps(phase(Path(sys.argv[1]),Path(t),6)))
    else:
        result=report(*map(Path,sys.argv[1:4]))
        Path(sys.argv[4]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
