# SPDX-License-Identifier: MIT
"""Join measured M4 sender costs with unchanged-input RTL and CPU replay evidence."""
import argparse
import json
from pathlib import Path
from report_nes_lease1185 import BLANK, digest, rows


def jsonfile(path):
    return json.loads(path.read_text())


def arm(directory, reference):
    events=jsonfile(directory/'events.json')
    milestones=jsonfile(directory/'milestones.json')
    selected=[e for e in events if e[0]==71]
    def clock(cpi):
        at=0;prior=0;result=[]
        for _,ins,op,length,count in selected:
            at+=(ins-prior)*cpi;prior=ins
            result.append(dict(op=op,bytes=length,clock=at,us_at_84MHz=at/84))
            at+=13+256*length
        return result
    old=(reference/'frame973.metadata').read_bytes()
    new=(reference/'frame975.metadata').read_bytes()
    changed={i for i in range(4096) if old[i]!=new[i]}
    production=[e for e in milestones if e[0]==71 and e[2]=='slot' and (e[3] in changed or e[3]+1 in changed)]
    size=list(map(int,(directory/'size.log').read_text().splitlines()[-1].split()[:3]))
    return dict(text=size[0],data=size[1],bss=size[2],first_transaction_instructions=selected[0][1],
        changed_word_callback_entries=production,transactions=selected,
        cpi1=clock(1),cpi3=clock(3),wire_bytes=sum(e[3] for e in events),
        e1_bytes=len((directory/'warm-wire.bin').read_bytes()),elf_sha256=digest(directory/'planner.elf'),
        events_sha256=digest(directory/'events.json'),wire_sha256=digest(directory/'warm-wire.bin'))


def journal(path):
    result={};data=iter(path.read_text().splitlines())
    for line in data:
        g,ticks,reads,count=map(int,line.split())
        result[g]=[next(data) for _ in range(count)]
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('probes','rtl','consumer','reference','output'):p.add_argument(key,type=Path)
    p.add_argument('--guards',type=Path)
    p.add_argument('--stop',type=Path)
    args=p.parse_args();base=args.probes/'nes-record1197'
    arms={name:arm(args.probes/('nes-producer1198-'+name),args.probes/'nes-delta231/test07')
          for name in ('base','crc','early','word')}
    assert jsonfile(args.probes/'nes-row1188/arm01/events.json')==jsonfile(args.probes/'nes-producer1198-base/events.json')
    assert arms['base']['wire_sha256']==arms['crc']['wire_sha256']==arms['word']['wire_sha256']
    assert digest(args.rtl/'d1.hex')==digest(base/'d1.hex')
    assert journal(args.rtl/'journal0.txt')==journal(base/'journal0.txt')
    returns=[r[-1] for r in rows(args.rtl/'input-timing') if r[0]>=907]
    assert max(returns)<=35102
    traces=[r.split() for r in (args.rtl/'record-calendar0.txt').read_text().splitlines()]
    checks={g:t for g,t,reads,count in rows(args.rtl/'durations0')}
    oldchecks={g:t for g,t,reads,count in rows(base/'durations0')}
    gains=[oldchecks[g]-checks[g] for g in oldchecks]
    phases={}
    for phase in ('phase1','phase2'):
        old=rows(args.reference/phase/'events');new=rows(args.consumer/phase/'events')
        assert len(old)==len(new)==69
        ci=rows(args.consumer/phase/'input-calendar');oi=rows(args.reference/phase/'input-calendar')
        assert [r[2] for r in ci]==[r[2] for r in oi], 'capture epochs changed'
        assert all(225<=r[4]<=246 for r in new)
        oldarm=[json.loads(r) for r in (args.reference/phase/'arm-timeline.jsonl').read_text().splitlines()]
        newarm=[json.loads(r) for r in (args.consumer/phase/'arm-timeline.jsonl').read_text().splitlines()]
        phases[phase]=dict(intervals_before=round((old[-1][2]-old[0][2])/BLANK),
            intervals_after=round((new[-1][2]-new[0][2])/BLANK),
            frame975_before=old[-1],frame975_after=new[-1],
            previous_VBlank=old[-1][2]-new[-1][2]>BLANK/2,
            final_CPU_ACK_gain=old[-1][3]-new[-1][3],
            final_ARM_E0_gain=oldarm[-1]['reply']['e0']-newarm[-1]['reply']['e0'],
            max_publish_line=max(r[4] for r in new),events_sha256=digest(args.consumer/phase/'events'))
    guarddir=args.guards or args.rtl
    guards={name:('PASS' in (guarddir/(name+'.log')).read_text()) for name in
            ('partial_e1','prefix_stop','next_capture','cancel_queue','damage_ring','stop_write','guard1','guard2','guard3','guard4','guard5')}
    assert all(guards.values())
    recovery={}
    if args.stop:
        for phase in ('phase1','phase2'):
            data=rows(args.stop/phase/'events')
            full=[r for r in data if r[8]]
            assert len(data)==69 and [r[0] for r in full]==[916,917]
            assert all(r[4]<=246 for r in data)
            recovery[phase]=dict(full_generations=[916,917],full_publish_lines=[r[4] for r in full],
                events_sha256=digest(args.stop/phase/'events'))
    result=dict(stage=1198,arms=arms,arm_guards=jsonfile(args.probes/'nes-producer1198-word/guards.json'),
        stop_full_recovery=recovery,
        first_partial_guard_failure='Original guard assumed STOP clears sticky transport fault. It correctly failed; unchanged production requires common RUN restart. Original log retained under nes-producer1198-word-rtl/partial_e1.log; guards02 verifies containment, common reset, and full independent recovery.',
        optimistic_cpi3_bound=jsonfile(args.probes/'nes-producer1198-bound/summary.json'),
        rtl_guards=guards,guard_log_sha256={name:digest(guarddir/(name+'.log')) for name in guards},source_return_raw_clocks=[min(returns),max(returns)],
        checker_gain_cycles=dict(minimum=min(gains),maximum=max(gains),improved=sum(g>0 for g in gains),unchanged=sum(g==0 for g in gains),regressed=sum(g<0 for g in gains)),
        frame975_checker_before=oldchecks[975],frame975_checker_after=checks[975],
        frame975_records=[r for r in traces if r[1]=='975'],phases=phases,
        scope='Bounded planner/sender M4 ELF and recorded output transaction replay through real checker RTL; continuous linked ARM input plus actual 65816. Output replay rebases each frame at its first transaction and uses CPI 1 between transactions. CPI 3 and pre-first-output producer costs above are separate measurements, not charged live output firmware timing. No changed-stream WRAM consumer, whole-board FIT or physical FPS claim.',
        limitations=['First-transaction savings are deliberately not subtracted from the 1196 calendar: that calendar never charged this producer prefix.',
                     'ROM/tile times use recorded supply costs, not a new closed-loop whole-console arbitration run.',
                     'Unchanged 1194 FPGA still exceeds whole-board combinational budget by 1140; routed STA remains unavailable.'])
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(phases=phases,source_return=result['source_return_raw_clocks'],checker=[oldchecks[975],checks[975]])))


if __name__=='__main__':main()
