"""Check linked output bytes and retirement timing against the paired capture grid."""
import argparse,json
from pathlib import Path
from measure_nes_aperture1164 import ROOT
from report_nes_lease1185 import BLANK,CLOCK,digest,rows
from report_nes_producer1198 import journal

def trace(folder):
    return [json.loads(s) for s in (folder/'arm-timeline.jsonl').read_text().splitlines()]

def report(work,cpu_base,cpu_raw,out):
    result={'stage':1200,'clock':CLOCK,'cpi':3,'phases':{}}
    for phase in ('phase1','phase2'):
        paths=[x/phase for x in (cpu_base,cpu_raw)]
        hist=ROOT.parent/'probes/nes-consumer1196'/phase
        events=[rows(x/'events') for x in paths]
        calendars=[rows(x/'input-calendar') for x in paths]
        traces=[trace(x) for x in paths]
        assert len(events[0])==len(events[1])==69
        assert [r[2] for r in calendars[0]]==[r[2] for r in calendars[1]],'unequal capture epochs'
        max_replay_skew=[]
        for tag,es,ts,cal in zip(('base','raw'),events,traces,calendars):
            stage=[json.loads(line) for line in (work/(tag+'02')/'schedule.jsonl').read_text().splitlines()]
            skews=[]
            for t,record in zip(ts[:-1],stage,strict=True):
                live=t['reply']['output_events']
                replay=record['events']
                assert record['gen']==t['request']['gen'] and [e[:2] for e in live]==[e[:2] for e in replay]
                skews.extend(abs((a[k]-live[0][2])-(b[k]-replay[0][2])) for a,b in zip(live,replay) for k in (2,3))
            max_replay_skew.append(max(skews))
            assert max(skews)<=1, ('staged SPI schedule drift',max(skews))
            assert ts[-1]['reply']['last_history_retired']
            assert [r[0] for r in es]==list(range(907,976))
            assert all(225<=r[4]<=246 for r in es)
            for frame,t,c,nxt in zip(es,ts,cal,ts[1:]):
                r=t['reply']
                assert r['commit_d2']<=r['planner_start']<=r['first_output']<=r['exit_clock']<=frame[3]
                assert nxt['request']['start']>=r['exit_clock']
                assert c[13]==r['first_output']
        def interval(es):return sum(round((y[2]-x[2])/BLANK) for x,y in zip(es,es[1:]))
        control,candidate=(e[-1] for e in events)
        first=[t[-2]['reply'] for t in traces]
        h=rows(hist/'events')[-1]
        orig=trace(hist)[-2]['reply']
        # Earliest possible E9 even if every earlier output had met the
        # historical calendar. Omit duration of COMMIT-D2 to planner entry.
        optimistic=orig['commit_d2']+first[1]['first_output']-first[1]['planner_start']
        deadline=h[2]-(h[4]-246)*1364-BLANK
        # Use reported field boundaries only; "complete" is before the
        # wrapper return, "result" is a status code and has no timestamp.
        stages=[]
        for r in first:
            m=r['output_marks']
            stages.append(dict(ack_history_and_layout=m['begin285']-r['planner_start'],
                begin=m['plan285']-m['begin285'],plan_to_first_output=r['first_output']-m['plan285'],
                first_output_to_return=r['exit_clock']-r['first_output']))
        result['phases'][phase]=dict(stage_master_ticks=stages,rtl_replay_max_master_tick_difference=max_replay_skew,interval_sum=[interval(e) for e in events],
            capture_delta_vs1196_last=calendars[0][-1][2]-rows(hist/'input-calendar')[-1][2],
            first_E9_after_planner_entry=[r['first_output']-r['planner_start'] for r in first],
            first_E9_after_commit_D2=[r['first_output']-r['commit_d2'] for r in first],
            interval_count=len(events[0])-1,
            median_commit_D2_to_first_output=[sorted(r['reply']['first_output']-r['reply']['commit_d2'] for r in ts[:-1])[34] for ts in traces],
            output_marks=[{m:t-r['planner_start'] for m,t in r['output_marks'].items() if m!='result'} for r in first],
            last_publish=[control[2],candidate[2]],publish_lines=[control[4],candidate[4]],
            prior_publish_gain=events[0][-2][2]-events[1][-2][2],
            last_display_interval=[round((es[-1][2]-es[-2][2])/BLANK) for es in events],
            last_commit_D2_gain=first[0]['commit_d2']-first[1]['commit_d2'],
            previous_vblank=control[2]-candidate[2]>BLANK//2,
            cpu_ack_gain=control[3]-candidate[3],arm_ack_gain=traces[0][-1]['reply']['e0']-traces[1][-1]['reply']['e0'],
            historical_prior_246_estimate=deadline,historical_optimistic_first_output=optimistic,
            historical_miss_at_least=optimistic-deadline-1364,
            events_sha256=[digest(x/'events') for x in paths],calendar_sha256=[digest(x/'input-calendar') for x in paths])
    rtl={}
    for v in ('base','raw'):
        path=work/(v+'-rtl')
        assert journal(path/'journal0.txt')==journal(ROOT.parent/'probes/nes-record1197/journal0.txt')
        releases=[r[-1] for r in rows(path/'input-timing') if r[0]>=907]
        assert len(releases)==69 and max(releases)<=35102
        assert rows(path/'durations0')==rows(path/'durations1')
        g,total,req,cell,own,other,idle,rest=next(r for r in rows(path/'memory-calendar0.txt') if r[0]==975)
        assert total==req+cell+rest and req==own+other+idle
        rtl[v]=dict(scanner975=dict(total=total,cell=cell,own_bus=own,other_client=other,
                    admission_or_idle=idle,non_memory=rest,clock_ns=12),raw_return_range=[min(releases),max(releases)],
                    generation975=rows(path/'durations0')[-1],journal_sha256=digest(path/'journal0.txt'),
                    elf_sha256=digest(work/(v+'02')/'output.elf'))
    recovery={}
    for phase in ('phase1','phase2'):
        folder=work/'exact-stop'/phase
        events=rows(folder/'events');cpu=trace(folder)
        assert len(events)==69 and all(225<=e[4]<=246 for e in events)
        full=[e for e in events if e[8]];assert [e[0] for e in full]==[916,917]
        assert [x['request']['gen'] for x in cpu if x['reply'].get('full_required')]==[917]
        recovery[phase]=dict(full_generations=[e[0] for e in full],publish_lines=[e[4] for e in full],
            next_planner_selected_full=917,verified_delta_resumption=918,events_sha256=digest(folder/'events'))
    result['stopside']=recovery
    prof=json.loads((work/'hot/schedule.jsonl').read_text().splitlines()[-1])
    assert prof['gen']==975
    raw=json.loads((work/'raw02/schedule.jsonl').read_text().splitlines()[-1])
    assert prof['events']==raw['events']
    result['raw_first_output_instruction_profile']=prof['functions']
    result['rtl']=rtl
    result['both_phase_gain_on_charged_calendar']=all(p['previous_vblank'] and p['interval_sum'][1]<p['interval_sum'][0]
        and p['cpu_ack_gain']>0 and p['arm_ack_gain']>0 for p in result['phases'].values())
    result['partial_input']=json.loads((work/'faults.json').read_text())
    guards=['partial_e1','prefix_stop','next_capture','cancel_queue','damage_ring','stop_write',*['guard'+str(i) for i in range(1,6)]]
    result['rtl_guards']={g:'PASS' in (work/'raw-rtl'/(g+'.log')).read_text() for g in guards}
    assert all(result['rtl_guards'].values())
    original_grid=(work/'fixed-smoke/phase1/error').read_text(encoding='utf-8',errors='replace')
    assert original_grid.startswith('909 ') and 'fixed source opportunity not admissible' in original_grid
    result['strict_1196_first_rejected_generation_phase1']=909
    result['historical_975_deadline_met']=all(p['historical_miss_at_least']<=0 for p in result['phases'].values())
    result['scope']='One emulated ARM address space for linked input and relocated bounded output code. Counts charge ABI conversion, previous acknowledged history, output calls and serialized SPI. RTL replays those transactions. Tile service costs are recorded. No placed board or physical FPS measurement.'
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['phases']))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['work','cpu_base','cpu_raw','out']:p.add_argument(k,type=Path)
    a=p.parse_args();report(a.work,a.cpu_base,a.cpu_raw,a.out)
