# SPDX-License-Identifier: MIT
"""Check both links against 1296 with identical ROM opportunities and input."""
from collections import Counter
import csv
import json
import sys
from pathlib import Path
from stage_nes_slots1296 import ROOT as BASE
from stage_nes_slots1297 import ROOT, SUB
from report_nes_slots1294 import profile, STRIDE, digest, MASTER, screen

TARGET = (938,952,931,955,963)
WATCH = TARGET + (921,947,948,970,971)


def order(folder, rows):
    requests = list(csv.reader((folder/'responses.csv').read_text().splitlines()))
    cpu = list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
    result = {}
    for i,b in enumerate(rows):
        if b['frame'] not in WATCH:
            continue
        a = rows[i-1]
        heads = [bytes.fromhex(x) for g,t,op,x in requests if int(g)==i+1 and op=='225']
        assert heads[0][0]==1 and heads[-1][0]==3
        acks=[(int(v),int(l),bytes.fromhex(x)) for g,t,v,l,k,x in cpu if int(g)==i+1 and k=='ack']
        maps = []
        right = []
        for h,(vb,line,ack) in zip(heads,acks,strict=True):
            assert ack==bytes([int(h[0]==3),h[0]])+h[2:10]+b'\x65\x9a'
            if h[:2]==b'\x02\x02' and vb==a['vb'] and int.from_bytes(h[10:12],'little')>=2048:
                right.append((line,int.from_bytes(h[12:14],'little')))
            if h[0]==10:
                assert h[1]==2 and int.from_bytes(h[10:12],'little')==2048
                maps.extend(range(32,56))
            if h[:2]==b'\x02\x02':
                start = int.from_bytes(h[10:12],'little')
                length = int.from_bytes(h[12:14],'little')
                assert start%64==length%64==0 and 0 < length <= 192 and start+length<=4096
                maps.extend(range(start//64,(start+length)//64))
        assert len(set(maps))==len(maps)
        first=[int(x[5])%65536 for x in cpu if int(x[0])==i+1 and x[4]=='dma' and int(x[2])==a['vb']+1]
        blank=[(int(l),k,int(x)%65536 if k=='dma' else int(x[:4],16) if k=='ack' else int(x))
               for gen,t,v,l,k,x in cpu if int(gen)==i+1 and int(v)==a['vb']+1 and
               int(l)>=225 and k in ('head','ack','dma','progress')]
        events=[(int(t),int(x)) for gen,t,v,l,k,x in cpu if int(gen)==i+1 and k=='head']
        returns=[int(t) for gen,t,v,l,k,x in cpu if int(gen)==i+1 and k=='ack']
        assert [h[0] for h in heads]==[op for _,op in events]
        column=[end-start for (start,op),end in zip(events,returns,strict=True) if op==10]
        result[b['frame']]=dict(column_service=column,seal_spi=int(next(t for g,t,op,x in requests
            if int(g)==i+1 and op=='225' and x.startswith('03')))-a['pub'],
            display_dma=[int(x)%65536 for gen,t,v,l,k,x in cpu
                         if int(gen)==i+1 and int(v)==b['vb'] and k=='dma'],
            last_dma_end=b['last_dma']-a['pub'],publication=b['pub']-a['pub'],ack=b['ack']-a['pub'],
            first_dma=first,map_rows=sorted(maps),blank=blank,
            right_bytes_acked_before_blank=sum(n for line,n in right),
            last_right_ack_line=right[-1][0] if right else None,
            packet_order=[f"m{int.from_bytes(h[10:12],'little')}" if h[:2]==b'\x02\x02' else
                          f"t{int.from_bytes(h[14:16],'little')}" if h[0]==7 else str(h[0]) for h in heads])
    return result


def compare(name,mode,scene,lead):
    suffix=f'-{mode}-{scene}dwt-{lead}'
    prior='both'
    old=BASE/prior/(prior+suffix)
    new=ROOT/name/(name+suffix)
    ref,original=profile(old,WATCH)
    s,rows=profile(new,WATCH)
    assert s['rom_reads']==ref['rom_reads'] and s['ppu_hash']==ref['ppu_hash']
    def demand(d):
        return Counter(g for g,token,start,end in csv.reader((d/'grants.csv').read_text().splitlines()))
    assert demand(old)==demand(new)
    for a,b in zip(original,rows,strict=True):
        for key in ('frame','ppu','fast'):
            assert a.get(key)==b.get(key),(key,b['frame'])
        if a.get('columns')==b.get('columns'):
            assert (a.get('offset'),a.get('changed'))==(b.get('offset'),b.get('changed'))
        delta=abs(a['dma']-b['dma'])
        if delta:
            assert delta==1536-48*(a.get("columns") or b["columns"]),(b['frame'],delta)
    s['gain_ms']=round(1000*(ref['last_ack']-s['last_ack'])/MASTER,4)
    print(name,mode,scene,lead,ref['vblanks'],s['vblanks'],s['latest'],s['fps'],s['gain_ms'])
    assert s['latest']<=246
    if scene=='stage':
        s['faster']=s['vblanks']<ref['vblanks'] and s['gain_ms']>0
        before=order(old,original)
        after=order(new,rows)
        for g in WATCH:
            assert before[g]['map_rows']==after[g]['map_rows'],g
            if g!=952:
                assert s['detail'][g][0]==2,(name,mode,lead,g)
        for g in TARGET+(947,970,971):
            assert after[g]['first_dma'][0]>=960,(mode,lead,g)
            assert list(range(32,56))==[i for i in after[g]['map_rows'] if 32<=i<56]
        # Debug phase 1 already transfers 1792 B in the first blank.
        if ref['detail'][938][7]==2690:
            assert s['detail'][938][7]<2690
        assert s['detail'][952][3]<ref['detail'][952][3]
        assert s['detail'][952][4]==1 and ref['detail'][952][4]==2
        assert before[952]['column_service'] and not after[952]['column_service']
        s['events']=after
        ref['events']=before
    return dict(previous=ref,current=s)


def safety(path):
    r=json.loads((path/'safety01'/'guards.json').read_text())
    assert r['sd']['menu_released'] and set(r['menu'])=={'exit','resume','load','turbo'}
    for mode in ('debug','release'):
        assert len(r[mode]['restarts'])==2
        assert r[mode]['bad_identity']
        assert r[mode]['firmware']['flash_bytes']==(path/SUB/mode/'link/src/obj-nes-100/sd2snes.bin').stat().st_size
        for row in r[mode]['restarts']:
            assert row['no_publish'] and row['cold_map_bytes']==[4096,4096]
        assert {'crc','coverage','ack','token','stop'} <= set(r[mode]['guards'])
    cuts={}
    for case in ('map','progress','pause_map','pause_progress'):
        name='stop_'+case
        gen=27 if case.startswith('pause') else 67
        event='progress' if case.endswith('progress') else 'request1290'
        assert len((path/name/'records.jsonl').read_text().splitlines())==gen-1
        rows=[x for x in csv.reader((path/name/'cpu.csv').read_text().splitlines()) if int(x[0])==gen]
        wanted=next(i for i,x in enumerate(rows) if x[4]==event)
        stop=next(i for i,x in enumerate(rows) if x[4]=='stop')
        assert stop>wanted and not any(x[4] in ('dma','ppu','consume') for x in rows[stop:])
        sizes=[int(x[5])%65536 for x in rows[:stop] if x[4]=='dma']
        assert sizes==([1152] if event=='progress' else [])
        cuts[name]=int(rows[stop][1])-int(rows[wanted][1])
    return dict(guards=r['debug']['guards'],cold_bytes=[4096,4096],menu=r['menu'],
                sd_released=r['sd']['menu_released'],stop_detection_clocks=cuts)


def check_crc(binary):
    """Exercise the linked Thumb routine with an unmapped byte after each input."""
    from binascii import crc_hqx
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
    from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_LR
    image=binary.read_bytes()
    start=bytes.fromhex('0ff2800c042a26d311f8013b')
    assert image.count(start)==1
    entry=0x10000+image.index(start)
    vm=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    vm.mem_map(0x10000,4096)
    vm.mem_write(0x10000,image[:4096])
    vm.mem_map(0x20000,4096)
    data=bytes((i*79+i//7)&255 for i in range(4096))
    vm.mem_write(0x20000,data)
    lengths=[*range(261),511,512,1536,4095,4096]
    for n in lengths:
        for seed in (0,65535):
            vm.reg_write(UC_ARM_REG_R0,seed)
            vm.reg_write(UC_ARM_REG_R1,0x21000-n)
            vm.reg_write(UC_ARM_REG_R2,n)
            vm.reg_write(UC_ARM_REG_LR,0x10fff)
            vm.emu_start(entry|1,0x10ffe,count=100000)
            assert vm.reg_read(UC_ARM_REG_R0)==crc_hqx(data[len(data)-n:],seed)
    return len(lengths)*2


def main(dest):
    # Require one fixed policy per link across both phases and scenes.
    chosen=dict.fromkeys(('release','debug'),'six')
    data=dict(candidate='six',scope='Linked ARM CPI3, modeled queue, periodic 1294 warm grants and Mesen 1292. No board FPS.',
              detail_fields=['gap','max_rom_wait_clocks','first_e9_from_previous_publication',
                             'seal_head_from_previous_publication','seal_vblank_delta','seal_line',
                             'first_vblank_bytes','remaining_bytes','public_line'],
              sink=digest(STRIDE/'sink-program.hex'),links={},cases={})
    totals={}
    for mode,name in chosen.items():
        binary=ROOT/name/SUB/mode/'link/src/obj-nes-100/sd2snes.bin'
        assert binary.stat().st_size<=212992
        data['links'][mode]=dict(crc_cases=check_crc(binary),size=binary.stat().st_size,sha256=digest(binary))
        for scene in ('stage','title'):
            for lead in (24,6):
                key=f'{mode}-{scene}-{lead}'
                case=data['cases'][key]=compare(name,mode,scene,lead)
                if scene=='stage':
                    totals[key]=(68,case['current']['vblanks'])
    # The observer must not move a single baseline event.
    obs=ROOT/'observe'
    old=BASE/'both/both-release-stagedwt-24/records.jsonl'
    assert old.read_bytes()==(obs/'observe-release-stagedwt-24/records.jsonl').read_bytes()
    data['observed_masks']=[list(map(int,x)) for x in csv.reader((obs/'mask.csv').read_text().splitlines())
                            if int(x[0]) in (938,952,970)]
    data['mask_fields']=['screen','confirmed_rows','stale','normalized_columns','count','sent','map_next']
    data.update(safety=safety(ROOT/'six'),cadence_30=screen(totals))
    dest.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
