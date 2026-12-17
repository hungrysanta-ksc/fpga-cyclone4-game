# SPDX-License-Identifier: MIT
"""Report bounded M4 raw conversion and independently timed checker/CPU runs."""
import argparse,json
from pathlib import Path
from report_nes_producer1198 import journal
from report_nes_lease1185 import BLANK,digest,rows
from measure_nes_aperture1164 import ROOT


def js(p):return json.loads(p.read_text())
def main(out):
 p=ROOT.parent/'probes';base=p/'nes-tail1199-base03';new=p/'nes-tail1199-raw01'
 rtl=p/'nes-tail1199-rtl01';cpu=p/'nes-tail1199-consumer';stop=p/'nes-tail1199-stop'
 equal={}
 for f in ('warm-wire.bin','videos.bin','plans.bin'):
  assert (base/f).read_bytes()==(new/f).read_bytes(),f
  equal[f]=dict(bytes=(new/f).stat().st_size,sha256=digest(new/f))
 assert js(base/'events.json')==js(p/'nes-row1188/arm01/events.json')
 costs={}
 for name,d in (('baseline',base),('raw',new)):
  profile=js(d/'tail-profile.json')
  costs[name]=dict(events=[e for e in js(d/'events.json') if e[0]==71],profile=profile,
   size=list(map(int,(d/'size.log').read_text().splitlines()[-1].split()[:3])),elf_sha256=digest(d/'planner.elf'),
   stack_usage=(d/'planner.elf-nes_planner211.su').read_text())
 gains={}
 for old,n in zip(costs['baseline']['profile'],costs['raw']['profile']):
  assert old['kind']==n['kind']
  count=old['instructions']-n['instructions']
  gains[old['kind']]=dict(instructions=count,cpi3_ms=count*3/84000,
   after_last_word_saved=old['after_last_word']['instructions']-n['after_last_word']['instructions'],
   after_last_changed_word_saved=old['after_last_change']['instructions']-n['after_last_change']['instructions'])
 assert journal(rtl/'journal0.txt')==journal(p/'nes-record1197/journal0.txt')
 assert digest(rtl/'d1.hex')==digest(p/'nes-record1197/d1.hex')
 returned=[r[-1] for r in rows(rtl/'input-timing') if r[0]>=907];assert max(returned)<=35102
 mem=next(r for r in rows(rtl/'memory-calendar0.txt') if r[0]==975)
 g,total,req,cell,own,other,idle,rest=mem
 assert total==req+cell+rest and req==own+other+idle
 memory=dict(generation=g,total=total,request=req,cell=cell,own_bus=own,other_client=other,idle_or_admission=idle,non_memory=rest,
  cycle_ns=12,meaning='Disjoint scanner-clock categories. Cell includes the two physical source reads and their arbitration; own bus includes mandatory service. Other-client clocks are not all safely removable. Total starts at scanner start, whereas durations includes pre-start binding.')
 oldchecks={g:t for g,t,_,_ in rows(p/'nes-record1197/durations0')};checks={g:t for g,t,_,_ in rows(rtl/'durations0')}
 phases={};recovery={}
 for phase in ('phase1','phase2'):
  ref=p/'nes-consumer1196'/phase;cur=cpu/phase
  before=rows(ref/'events');after=rows(cur/'events');assert len(before)==len(after)==69
  assert [r[2] for r in rows(ref/'input-calendar')]==[r[2] for r in rows(cur/'input-calendar')]
  assert all(r[4]<=246 for r in after)
  prior=[json.loads(r) for r in (ref/'arm-timeline.jsonl').read_text().splitlines()]
  latest=[json.loads(r) for r in (cur/'arm-timeline.jsonl').read_text().splitlines()]
  phases[phase]=dict(intervals_before=round((before[-1][2]-before[0][2])/BLANK),intervals_after=round((after[-1][2]-after[0][2])/BLANK),
   frame975_before=before[-1],frame975_after=after[-1],previous_VBlank=before[-1][2]-after[-1][2]>BLANK/2,
   final_CPU_ACK_gain=before[-1][3]-after[-1][3],final_ARM_E0_gain=prior[-1]['reply']['e0']-latest[-1]['reply']['e0'],
   events_sha256=digest(cur/'events'),same_capture_epochs=True)
  data=rows(stop/phase/'events');full=[r for r in data if r[8]]
  assert len(data)==69 and [r[0] for r in full]==[916,917] and all(r[4]<=246 for r in data)
  recovery[phase]=dict(full_generations=[916,917],publish_lines=[r[4] for r in full],events_sha256=digest(stop/phase/'events'))
 guards={f:'PASS' in (rtl/(f+'.log')).read_text() for f in ('partial_e1','prefix_stop','next_capture','cancel_queue','damage_ring','stop_write','guard1','guard2','guard3','guard4','guard5')}
 assert all(guards.values())
 report=dict(stage=1199,byte_equality=equal,arm=costs,gains=gains,raw_unit=js(p/'nes-tail1199-rawguard01/result.json'),memory=memory,
  checker_saved_cycles={g:oldchecks[g]-checks[g] for g in checks},scanner_total_975_before=oldchecks[975],scanner_total_975_after=checks[975],source_return_raw_clocks=[min(returned),max(returned)],
  rtl_guards=guards,stop_full_recovery=recovery,phases=phases,
  integrated_output_timing=False,target_passed=False,post_first_output_gate=all(v['previous_VBlank'] and v['intervals_after']<v['intervals_before'] and v['final_ARM_E0_gain']>0 for v in phases.values()),
  scope='Opt-in raw-plane converter in standalone Cortex-M4 planner. Complete 71-screen video/plan/wire equality; unchanged physical checker RTL; linked input ARM and actual 65816 continuous replay. Producer-prefix CPI3 conversion is an instruction sensitivity, NOT linked firmware wall time. Output replay rebases at first E9 and uses CPI1 thereafter; its displayed intervals cannot validate pre-E9 savings.',
  limitations=['Full output planner is not yet coupled to input restore and live E9/ROM arbitration on one CPU timeline. Prefix gain is deliberately NOT subtracted from the old calendar.',
   'ROM/tile completion costs are recorded fixtures. No physical FPS improvement claim.',
   'Board RTL unchanged: existing whole-board 1140-combinational excess and absent routed STA remain. No repeated FIT, no release package.'],
  source_pins={f:digest(ROOT/f) for f in ('tools/nes_raw1199.h','tools/run_nes_row_arm1187.py','tools/probe_nes_planner285.py','tools/test_nes_row1187.py','tools/test_nes_raw1199.py')},artifacts={f:digest(rtl/f) for f in ('memory-calendar0.txt','record-calendar0.txt','durations0','journal0.txt','input-timing')})
 out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(dict(gains=gains,memory=memory,phases=phases,source=report['source_return_raw_clocks'],passed=report['target_passed'])))

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('out',type=Path);main(a.parse_args().out)
