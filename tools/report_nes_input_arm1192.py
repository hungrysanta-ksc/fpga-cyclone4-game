# SPDX-License-Identifier: MIT
"""Verify the complete relink and execute its linked dispatcher against the same SPI epochs."""
import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path

from nes_delta231 import BASE,ROOT,sha
from nes_input_oracle1192 import Oracle,compiler
from run_nes_input_arm1192 import ELF
from elftools.elf.elffile import ELFFile

def body(path,symbol_name):
    with path.open('rb') as f:
        e=ELFFile(f)
        symbol=e.get_section_by_name('.symtab').get_symbol_by_name(symbol_name)[0]
        sec=e.get_section(symbol['st_shndx'])
        at=(symbol['st_value']&~1)-sec['sh_addr']
        return sec.data()[at:at+symbol['st_size']]

def report(root,requests):
    ready=root/'series01/blocks0.txt'
    link=root/'link01'
    linked=link/'candidate/image.elf'
    table={}
    for mode in ('control','candidate'):
        d=link/mode;img=d/'image.elf'
        dis=subprocess.check_output([compiler().with_name('arm-none-eabi-objdump.exe'),'-d',
                                    '--disassemble=wait634',img])
        (d/'wait634.dis').write_bytes(dis)
        w=body(img,'wait634')
        fw=(d/'firmware.stm').read_bytes()
        table[mode]=dict(firmware_B=len(fw),free_B=212992-len(fw),firmware_sha256=sha(d/'firmware.stm'),
                         payload_sha256=hashlib.sha256(fw[512:]).hexdigest(),
                         elf_sha256=sha(img),wait634_B=len(w),wait634_sha256=hashlib.sha256(w).hexdigest())
    old=ELF.with_name('firmware.stm').read_bytes()
    ctl=(link/'control/firmware.stm').read_bytes()
    assert ctl[512:]==old[512:] and body(ELF,'wait634')==body(link/'control/image.elf','wait634')
    assert table['candidate']['wait634_sha256']!=table['control']['wait634_sha256']
    archived=[json.loads(s)['request'] for s in requests.read_text().splitlines() if s.strip()]
    reference=Oracle(root/'arm01',ready,build=False)
    actual=Oracle(root/'linked-arm',ready,production=linked)
    checks=[]
    # First, middle, end and final drain. Use both modes on each identical timeline.
    selected=[]
    for g in (907,941,963,975,976):
        q=next((q for q in archived if q['gen']==g),None)
        if q is not None: selected.append(q)
    for req in selected:
        for borrow in ((False,) if req.get('final_only') else (False,True)):
            req=dict(req,borrow=borrow)
            left=reference.request(req);right=actual.request(req)
            sequence_equal=[(v[0],v[3],v[4]) for v in reference.trace]==[(v[0],v[3],v[4]) for v in actual.trace]
            checks.append(dict(gen=req['gen'],borrow=borrow,same_command_token_size=sequence_equal,
                               first_ready=right['first_ready'],early_blocks=right['early_blocks'],
                               old_E0=right['e0'],old_EA=right['ea'],end_d2=right['end_d2'],
                               final_d2=right['commit_d2'],commit=right['commit'],
                               overlay_to_linked_clocks=right['exit_clock']-left['exit_clock'],
                               instructions=right['insns']))
    ledgers=[]
    for mode in ('off','on'):
        for phase in (1,2):
            path=root/f'fixed-{mode}02/phase{phase}/arm-timeline.jsonl'
            rows=[json.loads(row) for row in path.read_text().splitlines()]
            assert len(rows)==70 and rows[-1]['request']['final_only']
            wires=0
            for row in rows:
                answer=actual.request(row['request'])
                assert actual.trace==row['wire'],(mode,phase,row['request']['gen'],'wire')
                assert answer==row['reply'],(mode,phase,row['request']['gen'],'reply')
                wires+=len(actual.trace)
            ledgers.append(dict(borrow=mode=='on',phase=phase,requests=len(rows),wire_transactions=wires,
                                ledger_sha256=sha(path),final_E0=answer['e0']))
    q=next(q for q in archived if q.get('reservations') and q['gen']<976)
    failures={}
    # STOP after a directed third confirmed POP; make room for it before old EA.
    for fault in ('crc','token','stop','identity','rearm_crc'):
        r=actual.request(dict(q,borrow=True,fault=fault))
        assert r['commit'] is None and r['commit_d2'] is None
        failures[fault]=dict(d3_issued='D3'in r['counts'],valid_EA=r['ea'] is not None)
    raw=json.loads((root/'arm01/input.json').read_text())
    guards=json.loads((root/'arm01/guards.json').read_text())
    report=dict(milestone=1192,linked_base='debug1160',relinked=table,
                original_firmware_sha256=hashlib.sha256(old).hexdigest(),
                control_payload_matches_original=True,
                generated_header_byte_differences=sum(a!=b for a,b in zip(ctl[:512],old[:512])),
                checked_input=dict(frames=len(raw['frames']),d1_blocks=sum(len(f['blocks'])-1 for f in raw['frames'].values()),
                                   d1_sha256=raw['d1_sha256'],old_elf_sha256=raw['elf_sha256'],
                                   rtl_block_calendar_sha256=sha(ready)),
                normal_order_cases=len(guards['cases']),negative_cases=failures,
                clean_restart_after_reset=bool(guards['after_reset']['commit']),
                linked_dispatch=checks,full_elf_exact_Mesen_RPC=ledgers,
                timing='Executed Cortex-M4 Thumb, 3 cycles per decoded instruction; modeled endpoint and peripheral service; 2.4 us per SS + 3.072 us per byte. Prior sealed output context is seeded. Relative availability for each D1 comes from 1192 RTL. No physical flash timing or audio IRQ measurement.')
    dest=ROOT/'analysis/nes-arm1192.json';dest.write_text(json.dumps(report,indent=2)+'\n')
    print([(v['gen'],v['borrow'],v['same_command_token_size'],v['overlay_to_linked_clocks']) for v in checks])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('requests',type=Path)
    a=p.parse_args();report(a.root,a.requests)
