# SPDX-License-Identifier: MIT
"""Attribute Cortex-M4 instructions between the last metadata D1 and its D2."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from nes_input_oracle1194 import EarlyOracle
from nes_input_oracle1192 import compiler
from run_nes_input_arm1192 import REGS, UC_ARM_REG_LR


class Profile(EarlyOracle):
    def __init__(self,*args,**kw):
        self.enabled=False
        self.tally=Counter()
        super().__init__(*args,**kw)

    def count(self,uc,addr,size,userdata):
        before=self.insns
        super().count(uc,addr,size,userdata)
        if not self.enabled or self.insns==before:
            return
        code=uc.mem_read(addr,size)
        at=0
        caller=(uc.reg_read(UC_ARM_REG_LR)&~1)-2
        while at<size:
            self.tally[(addr+at,caller)]+=1
            at+=4 if code[at+1]>>3>=29 else 2

    def transfer(self,uc,addr,size,userdata):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        watched=self.gen==975 and self.index==14
        if watched and op==0xd2:
            self.enabled=False
        super().transfer(uc,addr,size,userdata)
        if watched and op==0xd1:
            self.enabled=True


def symbols(image, addresses):
    tool=compiler().with_name('arm-none-eabi-addr2line.exe')
    raw=subprocess.check_output([tool,'-afie',image],
              input=''.join(f'{pc:x}\n' for pc in sorted(addresses)).encode()).decode(errors='replace')
    results={};locations={}
    for line in raw.splitlines():
        if line.startswith('0x'):
            pc=int(line,16);results[pc]=[];locations[pc]=[]
        elif not line.strip().endswith('?') and not ':' in line:
            results[pc].append(line.strip())
        elif ':' in line:
            locations[pc].append(line.rsplit(':',1)[-1])
    return results,locations


def run(input_dir,source,late,elf,wrapper,out,phases=('phase1','phase2')):
    summary={}
    for phase in phases:
        path=input_dir/phase/'arm-timeline.jsonl'
        rows=[json.loads(line) for line in path.read_text().splitlines()]
        assert rows and rows[-1]['request']['gen']>=975, (phase,'incomplete capture')
        cpu=Profile(wrapper,late,production=elf,capture_profile=source)
        for row in rows:
            if row['request']['gen']>975:
                break
            reply=cpu.request(row['request'])
            assert cpu.trace==row['wire'],(phase,row['request']['gen'])
        wire=cpu.trace
        d1_end=next(e for op,b,e,i,n in wire if op=='D1' and i==14)
        d2_start=next(b for op,b,e,i,n in wire if op=='D2' and i==14)
        assert cpu.tally
        addrs={item for pc,lr in cpu.tally for item in (pc,lr)}
        names,locations=symbols(elf,addrs)
        source_lines=(elf.parent/'nes_native165.c').read_text().splitlines()
        totals=Counter();origins=Counter()
        for (pc,lr),num in cpu.tally.items():
            line=names[pc]
            if 'intern' in line:
                cat='tile directory intern'
                caller=' / '.join(names[lr])
                if names[lr] and names[lr][0]=='finish_tiles1023':
                    line_nr=int(locations[lr][0].split(' ')[0])
                    caller+=f' line {line_nr}: '+source_lines[line_nr-1].strip()
                origins[caller]+=num
            elif 'blockloop' in line or any('crc_xmodem' in n for n in line):
                cat='wire or payload CRC'
            elif any(n in line for n in ('finish_tiles1023','page964')):
                cat='finish tile/map and OBJ page scan outside intern'
            else:
                cat=' / '.join(line) or 'unresolved'
            totals[cat]+=num
        total=sum(totals.values())
        clocks=d2_start-d1_end
        assert abs(clocks-total*3*21477272/84000000)<1,(clocks,total)
        summary[phase]=dict(gen=975,index=14,payload_B=len(cpu.data[975][14]),D1_end=d1_end,
                   D2_start=d2_start,elapsed_master=clocks,instructions=total,
                   instructions_by_function=dict(totals.most_common()),
                   intern_caller_instructions=dict(origins.most_common()))
    out.write_bytes((json.dumps(summary,indent=2)+'\n').encode())
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('input_dir','source','late','elf','wrapper','out'):
        p.add_argument(key,type=Path)
    p.add_argument('--phase',action='append',choices=('phase1','phase2'))
    a=p.parse_args()
    print(run(a.input_dir,a.source,a.late,a.elf,a.wrapper,a.out,a.phase or ('phase1','phase2')))
