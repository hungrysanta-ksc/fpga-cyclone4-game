# SPDX-License-Identifier: MIT
"""Compare the 1404 control, independent schedule changes and linked 1406 builds."""
from prepare_fps1406 import LAST05, OUT, REPO
from compare_fps1406 import case,read
from statistics import mean
from pathlib import Path
from unittest.mock import patch
import csv
import json
import compare_fps1406 as grid

def summarize(rows):
    return dict(vb=sum(q['vb'] for q in rows),after246=sum(q['line']>246 for q in rows),
                total_ms=round(sum(q['ack'] for q in rows),4),
                banks=sum(len(q['returns']) for q in rows),
                last_production_sum_ms=round(sum(q['tiles'][-1]['ready'] for q in rows),4),
                last_return_sum_ms=round(sum(q['returns'][-1] for q in rows),4),
                pre=sum(q['pre'] for q in rows),post=sum(q['post'] for q in rows))

def series(label,mode,end,us):
    return read(OUT/f'chain/{label}/{mode}-{end}-{us}/sequence.json')

def five():
    # Two preceding warm-up frames are included in the independent check.
    profiles={}
    traces={}
    for end in (3343,3344,3347,3349,3351,3350,3352):
        for us in (5100,5600,8000):
            if us==8000 and end in (3344,3350,3352):continue
            tag=f'{end}-{us}'
            profiles[tag]={}
            labels=['control','bg','map','both','clean','third']
            if end in (3343,3347):
                if us!=8000:labels+=['prior','hits','fast']
                else:labels=['control','bg','clean','third']
            if end in (3343,3347,3349,3351):labels+=['select','flow']
            labels+=['pages']
            if us!=8000:labels+=['release']
            base=series('control','debug',end,us)
            for label in labels:
                data=series('pages','release',end,us) if label=='release' else series(label,'debug',end,us)
                assert data['inputs']==base['inputs'] and len(base['identity'])==7
                assert data['identity']==base['identity'],(tag,label)
                rows=data['feedback']
                assert [q['g'] for q in rows]==[3,4,5,6,7]
                for q,b in zip(rows,base['feedback'],strict=True):
                    assert q['pre']+q['post']==b['pre']+b['post']==sum(d[4] for d in q['dma'])
                    assert q['seal_wire']-.001<=q['seal']<q['publish']<q['ack']
                    assert q['dma'][-1][1]<q['publish']
                    for tile,returned in zip(q['tiles'],q['returns'],strict=True):
                        assert tile['ready']<=tile['submit']<=returned,(tag,q['g'],tile,returned)
                profiles[tag][label]=summarize(rows)
                if label in ('control','clean','pages','release') and tag in ('3343-5100','3344-5600','3350-5600','3352-5100'):
                    traces[tag+'-'+label]=dict(inputs=data['inputs'],identity=data['identity'],frames=rows)
    totals={}
    for group,keys in [('regular',[k for k in profiles if not k.endswith('-8000')]),
                       ('stress',[k for k in profiles if k.endswith('-8000')])]:
        totals[group]={}
        for l in ('control','bg','clean','third','pages','release'):
            if group=='stress' and l=='release':continue
            totals[group][l]={k:round(mean(profiles[g][l][k] for g in keys),4)
                              for k in profiles[keys[0]][l]}
        print(group,totals[group])
    return dict(profiles=profiles,totals=totals,traces=traces)

def split():
    result={}
    for pair in ('849/14500','849/15000','851/151000','855/151000','1583/26000','1585/133000','1588/133000','3338/7000','3339/30000'):
        rows={}
        for trial in ('control','bg','map','both','hits','fast','select','flow','third','pages','clean'):
            if trial=='clean' and pair=='3339/30000':continue
            with patch.object(grid,'OUT',LAST05 if trial=='clean' else OUT):
                rows[trial]=case(trial,pair,'debug',True)
            assert rows[trial]['digest']==rows['control']['digest']
        result[pair]=rows
    return result

def sweep():
    result={}
    for key in ('132000','132500','133000','133500','134000'):
        d={}
        for label,trial,mode in (('control','control','debug'),('control-release','control','release'),
                                 ('third','third','debug'),('pages','pages','debug'),('release','pages','release')):
            d[label]=case(trial,'1585/'+key,mode,True)
            assert d[label]['digest']==d['control']['digest']
        result[key]=d
    return result

def timeline(d):
    # One row per displayed generation. No in-game timestamp substitution.
    folder=OUT/'handoff'
    folder.mkdir(exist_ok=True)
    with (folder/'NES-1406-55s-replay.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['재생 조건','비교판','순서','수집 표본','첫 D1 ms','COMMIT ms','E9 완료 ms',
            '타일 준비 ms','타일 크기 B','타일 뱅크 반환 ms','SEAL 전송 완료 ms','SEAL 읽기 ms',
            '선행 DMA B','잔여 DMA B','DMA 시작 ms','DMA 종료 ms','DMA 크기 B','공개 ms','공개 주사선','VBlank 간격','최종 ACK ms'])
        for key,v in d['late']['traces'].items():
            end,us,name=key.split('-')
            who=dict(control='1404 + 진단 수정',clean='1405',pages='1406 디버그',release='1406 배포')[name]
            def join(vals):return ' / '.join(str(a) for a in vals)
            for source,r in zip(v['inputs'][2:],v['frames'],strict=True):
                writer.writerow([end+' +'+us+' us',who,r['g']-2,source,r['first_d1'],r['commit'],join(r['e9']),
                    join(v['ready'] for v in r['tiles']),join(v['bytes'] for v in r['tiles']),join(r['returns']),
                    r['seal_wire'],r['seal'],r['pre'],r['post'],join(x[0] for x in r['dma']),
                    join(x[1] for x in r['dma']),join(x[4] for x in r['dma']),r['publish'],r['line'],r['vb'],r['ack']])

if __name__=='__main__':
    d=dict(selected='pages',control='1404 with corrected ROM observer, phase sync unchanged',
           labels=dict(bg='16th BG suffix',map='refresh credit and defer sparse map',both='bg + map',
             hits='retained lookup',fast='bg + hits',clean='1405 linked firmware',prior='1404 linked firmware',
             select='adjacent slot only',flow='select + drain after 2 packets',
             third='select + one drain at row offset 9 on a long first-page tail',
             pages='third + refresh early map credit when the second page also has 3 opening rows'),
           limitations='CPI 2, 5.25 MHz, relative ACK offsets. Presampled source frames. Measured 65816 head service fed back once. Expanded tile keys and output bytes checked separately from DMA timing. Not measured physical FPS or exact frame correspondence.',
           samples=split(),boundary=sweep(),late=five())
    (OUT/'results.json').write_text(json.dumps(d,indent=2)+'\n')
    timeline(d)
