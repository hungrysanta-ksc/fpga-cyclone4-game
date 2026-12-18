# SPDX-License-Identifier: MIT
"""Use both phases and both final links, including cold and STOP cuts."""
import csv
import re
from pathlib import Path
from unittest.mock import patch
import sys
import json

import report_nes_slots1297 as previous
from report_nes_slots1298 import demand, blank2, ROOT as BASE
from report_nes_slots1294 import profile, digest, MASTER, screen
from stage_nes_slots1299 import ROOT, SUB
from receiver_nes_slots1299 import build, old

from run_nes_joint1277 import Observe, v
from unicorn import UC_HOOK_MEM_READ


def check_driver(elf):
    class Probe(Observe):
        def write(self,uc,kind,addr,size,value,user):
            super().write(uc,kind,addr,size,value,user)
            if addr==0x40000000 and value==21:
                self.starts.append(self.insns*3)
                if self.issue==len(self.starts):
                    v.write(self,0x42400200,0)  # loss of one FPGA ready input
            if addr==0x40000000 and not value:
                self.waits.append(self.insns*3-self.starts[-1])
            if addr==0x40013004 and value==3:
                self.enabled=True
                if self.issue=='dma':
                    v.write(self,0x40026400,0x08000028)
        def sample(self,uc,kind,addr,size,value,user):
            if self.enabled:
                self.samples+=1
                if self.issue=='busy':
                    v.write(self,addr,0x82 if self.samples<=3 else 2)
                if self.issue=='overrun':
                    v.write(self,addr,0x42)
    cases={}
    for fault in ('ok','busy',1,2,3,4,'dma','overrun'):
        c=Probe(elf)
        c.n=259
        c.issue=fault
        c.enabled=False
        c.samples=0
        c.starts=[]
        c.waits=[]
        c.uc.hook_add(UC_HOOK_MEM_READ,c.sample,begin=0x40013008,end=0x4001300b)
        c.uc.mem_write(c.symbols['nes_board_id'],b'\x95')
        assert c.call('nes_cf86_check094',[])
        c.uc.mem_write(0x2001a000,b'\xe1'+bytes(258))
        ok=c.call('native_transfer165',[0,0x2001a000,0x2001b000,c.n])
        if fault in ('ok','busy'):
            assert ok and len(c.waits)==4 and min(c.waits)>=168
            assert c.samples>=4 if fault=='busy' else c.samples==1
        else:
            assert not ok and c.enabled==(fault not in (1,2))
        assert v.word(c,0x40020400)==0x440 and not v.word(c,0x40013004) and not v.word(c,0x40013000)
        cases[str(fault)]=[ok,c.enabled,c.samples,c.waits]
    return cases


ARM, RECEIVER = 'sense', 'column'
NAME = ARM+'_'+RECEIVER
LINK = ROOT/ARM/SUB
PROTECT = (914, 921, 922, 931, 937, 938, 939, 947, 948, 955, 963, 970, 971)
TARGET = (915, 930, 952, 957, 962, 964)
WATCH = PROTECT+TARGET


def compare(mode, scene, phase):
    suffix=f'-{mode}-{scene}dwt-{phase}'
    ref=BASE/'idlemapbatch2'/('idlemapbatch2'+suffix)
    trial=ROOT/NAME/(NAME+suffix)
    a,initial=profile(ref,WATCH)
    b,rows=profile(trial,WATCH)
    assert a['rom_reads']==b['rom_reads'] and demand(ref)==demand(trial)
    assert a['ppu_hash']==b['ppu_hash'] and b['latest']<=246
    for x,y in zip(initial,rows,strict=True):
        assert all(x.get(k)==y.get(k) for k in ('frame','ppu','fast'))
        if x['dma']!=y['dma']:
            assert abs(x['dma']-y['dma'])==1536-48*(x.get('columns') or y['columns'])
        assert y['last_dma']<=y['pub']<y['ack']
    gain=round(1000*(a['last_ack']-b['last_ack'])/MASTER,4)
    print(mode,scene,phase,a['vblanks'],b['vblanks'],b['latest'],b['fps'],gain,flush=True)
    result=dict(before=a,after=b,ack_saved_ms=gain)
    if scene=='title':
        return result
    assert gain>0 and b['fps']>a['fps']
    all_rows={}
    with patch.object(previous,'WATCH',range(907,976)):
        for role,path,records in [('before',ref,initial),('after',trial,rows)]:
            result[role]['driver']=json.loads((path/'run.json').read_text())['driver']['225']
            result[role]['blank2']=blank2(path,records)
            order=previous.order(path,records)
            all_rows[role]={g:v['map_rows'] for g,v in order.items()}
            row=records[952-905]
            bus=[(int(t),int(v),int(line),op) for gen,t,v,line,op,_ in
                 csv.reader((path/'cpu.csv').read_text().splitlines()) if gen=='48']
            for t,op in [('last_dma','enddma'),('pub','brightness'),('ack','ack')]:
                vb,line=next((v,line) for clock,v,line,k in bus if k==op and clock==row[t])
                result[role]['blank2'][t+'_line']=line
                assert vb==row['vb']
            if role=='after':
                assert row['vb']==records[951-905]['vb']+2 and row['pub_line']<=246
                assert result[role]['blank2']['bytes'][-2:]==[2,112]
            result[role]['transfer']={g:{k:order[g][k] for k in
                ('first_dma','display_dma','seal_spi','map_rows','last_dma_end','publication','ack','column_service')}
                for g in WATCH}
    assert len(all_rows['after'])==69 and all_rows['before']==all_rows['after']
    result['matched_map_sets']=len(all_rows['after'])
    for g in PROTECT:
        if a['detail'][g][0]==2:
            assert b['detail'][g][0]==2,(mode,phase,g)
    assert b['blank2']['spill_bytes']==0 and b['detail'][952][0]==2
    assert all(y['vb']==x['vb']+2 for x,y in zip(rows[2:],rows[3:]))
    print('long', [g for g,d in b['detail'].items() if d[0]>2])
    return result


def main(dest):
    rom=ROOT/RECEIVER
    body=build(bytearray((old.OLD/old.GATE/'body.bin').read_bytes()),RECEIVER)
    assert body==(rom/'body.bin').read_bytes()
    pack=json.loads((rom/'build.json').read_text())
    assert pack['physical_free_B']>=0
    data=dict(candidate=NAME,scope='ARM CPI3, modeled SPI and queue, 1294 warm ROM calendar and Mesen 65816. Not physical FPS.',
              detail_fields=['gap','max_rom_wait','first_e9','seal_head','seal_blank','seal_line','first_bytes','remaining','public_line'],
              links={},cases={},sink=digest(rom/'sink-program.hex'),encoded=pack['encoded_B'],free=pack['physical_free_B'])
    totals={}
    for mode in ('release','debug'):
        binary=LINK/mode/'link/src/obj-nes-100/sd2snes.bin'
        assert binary.stat().st_size<=212992
        data['links'][mode]=dict(driver_tests=check_driver(binary.with_suffix(".elf")),crc_cases=previous.check_crc(binary),size=binary.stat().st_size,sha256=digest(binary))
        for scene in ('stage','title'):
            for lead in (24,6):
                key=f'{mode}-{scene}-{lead}'
                case=data['cases'][key]=compare(mode,scene,lead)
                if scene=='stage':
                    totals[key]=(68,case['after']['vblanks'])
    with patch.object(previous,'SUB',LINK.resolve()):
        data['safety']=previous.safety(ROOT/NAME)
    data['cadence_30']=screen(totals)
    encoded=json.dumps(data,indent=2)
    encoded=re.sub(r'\[[^\[\]{}]*\]',lambda m: json.dumps(json.loads(m[0])),encoded)
    assert json.loads(encoded)==json.loads(json.dumps(data))
    dest.write_text(encoded+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
