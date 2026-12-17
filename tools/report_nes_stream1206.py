# SPDX-License-Identifier: MIT
"""Audit capture, speculative slots, checked row journal and native 65816 timeline."""
import argparse
import json
from pathlib import Path

from capture_nes_stream1206 import RTL, TB
from test_nes_stream1206 import P, collect
from report_nes_residency1205 import screen, supply, rows, digest, ms, BLANK, CLOCK


def tile_cost(folder,frames,key):
    tiles,times=supply(folder/f"tiles{key}-1.txt",1)
    prior,_=supply(P/f"nes-residency1205/rtl04/tiles{key%100}-1.txt",1)
    assert list(tiles)==list(frames)
    assert all(sorted(tiles[g])==sorted(prior[g]) for g in frames)
    pending=0
    commands=[(g,i,t if key<100 else 0) for g,x in frames.items()
              for i,(t,*_) in enumerate(x[0])]
    stamps=rows(folder/f"timing{key}.txt")
    assert [r[:3] for r in stamps]==[list(k) for k in commands]
    tails=[]
    for g,(cmd,_,_,(_,seal,done,*_)) in frames.items():
        if g<907:
            continue
        duration=times[g][1]
        tails.append(max(done,duration)-seal if key<100 else done-seal+duration)
    for g,i,t,actual in stamps:
        assert actual>=t
        if key<100 and g>=907:
            pending=max(pending,sum(v[0]<=actual for v in frames[g][0][i:]))
    return dict(peak_descriptors_including_head=pending if key<100 else max(len(v[0]) for g,v in frames.items() if g>=907),
                max_tail=max(tails),sum_tail=sum(tails),
                chr_grants=sum(t[3] for g,t in times.items() if g>=907),
                tile_bytes=sum(len(x[2]) for g,v in tiles.items() if g>=907 for x in v),
                trace=digest(folder/f"tiles{key}-1.txt"))


def audit(work,lead,frames):
    result={}
    traces={}
    for name,directory,ordered in (("whole","early02",False),("whole_defer","defer02",False),
                                   ("rows","prefix02",True),("rows_defer","prefix_defer01",True)):
        wd=work/directory/f"s1-p{lead}-c1"
        data=screen(wd,1,0,ordered)
        events=rows(wd/"events")
        traces[name]=events
        # With prefixes, the final descriptor retimes the completion of
        # provisional work. Elapsed time after drain is not total CPU work.
        if ordered:
            for k in ["slowest_map_check_ms","slowest_map_generation","median_map_check_ms"]:
                del data[k]
        assert data["map_bus"]==14812 and data["tile_bus"]==9744 and data["oam"]==3816
        origin=events[0][2]
        slack=[]
        for g,_,t,done,first,last,show,ack,line,n in events:
            seal=origin+(g-907)*BLANK
            assert t>=seal and done>seal
            if ordered:
                assert t==seal
            if g<975:
                slack.append((seal+BLANK-frames[g+1][3][1]-ack,g))
        data["minimum_ack_to_next_capture"],data["tight_generation"]=min(slack)
        data["max_after_seal_to_checked_908_on"]=max(e[3]-e[2] for e in events[1:])
        data["peak_consumed_batches"]=max(e[9] for e in events)
        if ordered:
            assert data["intervals"]==68 and min(slack)[0]>0 and data["latest_display_line"]<=246
        result[name]=data
    for name in ("whole","rows"):
        assert traces[name]==traces[name+"_defer"]
        assert result[name]["dma_sha256"]==result[name+"_defer"]["dma_sha256"]
    before,after=traces["whole"],traces["rows"]
    assert before[0][2]==after[0][2]
    gain=before[-1][7]-after[-1][7]
    assert gain>0
    result.update(ack_gain_clocks=gain,ack_gain_ms=ms(gain),
                  first_three_events={k:v[:3] for k,v in traces.items() if "defer" not in k},
                  publications_advanced=sum(x[6]-y[6]>BLANK//2 for x,y in zip(before,after)),
                  early_tile=tile_cost(work/"rtl01",frames,lead),
                  deferred_tile=tile_cost(work/"rtl01",frames,lead+100))
    return result


def report(work):
    frames,_=collect(work/"capture03")
    warm=[x for g,x in frames.items() if g>=907]
    assert "PASS GEOMETRY230 frames=71" in (work/"capture03/vsim.log").read_text(errors="replace")
    for name in ("ordered.txt","deadlines.txt"):
        if (work/"rows01").exists():
            assert digest(work/"rows01"/name)==digest(work/"rows02"/name)
    for log,ok in (("stream1206_guard_tb","PASS1206 stop"),("stream1206_tb","PASS1206 rows"),
                   ("split1204_tb","PASS1204")):
        assert ok in (work/"rows02"/(log+".log")).read_text(errors="replace")
    seals={g:x[3][1] for g,x in frames.items()}
    slot_count=((P/"nes-slot1201/candidate-slots.bin").stat().st_size-len(warm)*4)//2
    assert len(set(seals.values()))==1
    journal=rows(work/"rows02/ordered.txt")
    final=[(t*CLOCK+83999999)//84000000-seals[g] for g,t,a,*_ in journal if g>=907 and a<0]
    assert len(final)==69 and max(final)<35102
    return dict(stage=1206,clock=CLOCK,period=BLANK,
                scope="Recorded PPU replay. Separate collector, ROM and journal simulations joined by generation and clock. One immutable CHR epoch. Auxiliary code, HDMA, actual release/CDC and board costs excluded.",
                sha256={p.name:digest(p) for p in (RTL,TB/"stream1206.svh",work/"capture03/stream.txt",
                     work/"rows02/ordered.txt",work/"rtl01/pages.bin",work/"rtl01/objects.bin")},
                capture=dict(checked=71,slots=slot_count,
                             descriptors=sum(len(x[0]) for x in warm),
                             first_copy_result=min(x[3][4] for x in warm),seal=seals[907],
                             peak_fifo=max(x[3][3] for x in warm),
                             last_map_before_seal=min(x[3][1]-x[3][5] for x in warm),
                             last_raw_tap_before_seal=min(x[3][1]-x[3][0] for x in warm),
                             last_slot_after_seal=max(x[3][2]-x[3][1] for x in warm),
                             max_journal_after_seal=max(final),return_budget=35102),
                phases={str(k):audit(work,k,frames) for k in (6,24)})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    a.out.write_bytes((json.dumps(report(a.work),indent=2)+"\n").encode())
