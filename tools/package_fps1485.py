# SPDX-License-Identifier: MIT
"""Build paired archives from the last shipped debug and retail sets."""
from arm_fps1485 import OUT,PRIOR
from package_fps1470 import archive,sha,read
from measure_fps1485 import measure
from struct import unpack_from
from zlib import crc32
from zipfile import ZipFile
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]

GUIDE="""저장 파일을 백업하고 선택한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
닌자거북이 2 한글판에서 슬롯 3을 불러와 60초 동안 공격하며 진행하세요.
가능하면 같은 방식으로 3회 반복하고 적이 늘어나는 후반부의 끊김과 잔상, 피격 점멸을 확인하세요.
디버그판은 마지막 퀵로드 후 60초에 자동 종료됩니다. 각 회차의 debug1485 로그 4개를 보관하세요.
배포판은 시간 제한이 없습니다. L+R 메뉴와 복귀, 퀵로드를 확인하세요.
터틀 파워 에디션의 슬롯 3은 무입력으로 배 위까지 전환되는지 확인할 수 있습니다."""

def build():
    root=OUT/'fixed'
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    ids=read(root/'selectors.json')
    cross=read(root/'cross.json')
    assert len(ids)==76 and len(set(ids.values()))==42
    assert cross.keys()==ids.keys() and len(set(cross.values()))==1
    physical=measure()
    capture=read(OUT/'attackProbe.json')[0]
    assert capture['frames']==3606
    combat={}
    for name in ['1484-release','1485-release','1485-debug']:
        a=read(OUT/f'combat-{name}.json')
        assert [row['frames'] for row in a]==[50]*4
        if combat:
            assert [v['pixels'] for v in a]==[v['pixels'] for v in combat['1484-release']['batches']]
        combat[name]=dict(batches=a,totals={k:sum(r[k] for r in a) for k in ('obj','bulk','thumb','wire','heavy')})
    assert combat['1485-release']['totals']['bulk']<combat['1484-release']['totals']['bulk']
    scenes=read(OUT/'scenes.json')
    assert sum(v[0]['frames'] for v in scenes.values())==57
    assert all(len({row['pixels'] for row in v})==1 for v in scenes.values())
    clients=[]
    for i in (0,50,100,150):
        pair=read(OUT/(f'client-{i}.json' if i!=100 else 'client.json'))
        assert pair[0]['rgb']==pair[1]['rgb'] and len(pair[0]['rgb'])==50
        for j,row in enumerate(pair):
            path=OUT/('client-blast'+str(1484+j)+(f'-{i}' if i!=100 else '')+'-fixed')
            events=[line.split(',') for line in (path/'events.csv').read_text().splitlines()]
            start=next(k for k,v in enumerate(events) if v[1:]==['head','1'])
            assert events[-1][1]=='show'
            sizes=[int(v)%65536 for t,k,v in events[start:] if k=='dma']
            # Exclude the two map clears before the first BEGIN.
            assert row['dma']==len(sizes)+2 and row['total']==sum(sizes)+4096
            row.update(dma=len(sizes),total=sum(sizes),elapsed=int(events[-1][0])-int(events[start][0]))
            for n,h in enumerate(row.pop('rgb'),1):
                data=(path/f'{n}.rgb').read_bytes()
                assert len(data)==239*256*3 and sha(data)==h
            assert len(row['lines'])==50 and min(row['lines'])>=225 and max(row['lines'])<262
            row['last_line']=max(row.pop('lines'))
        clients.append(pair)
    totals=[{k:sum(c[j][k] for c in clients) for k in ('dma','total','begin_ack','seal_ack','elapsed')} for j in (0,1)]
    assert totals[1]['dma']<totals[0]['dma']
    print(totals)
    check=read(root/'transition.json')
    assert check==read(PRIOR/'fixed/transition.json')
    assert check['debug']==check['release'] and len(check['samples'])==12
    report=dict(edition=1485,physical_1484=physical,attack_capture=capture,combat=combat,
                matched_client_rgb=200,client_1484_1485=clients,client_totals=totals,scenes=scenes,
                transition=check,shared_inputs=len(cross),images=42,packages={})
    hashes=[]
    for mode in ['debug','release']:
        name=mode+'-checks.json'
        assert read(root/name)==read(PRIOR/'fixed'/name) and read(root/name).keys()==ids.keys()
        for k in ('previous','guards'):
            assert [row[-1]['error'] for row in check[k][mode]]==[5]*(2 if k=='previous' else 3)
        src=PRIOR/'handoff'/f'NES-1484-{mode.upper()}-SD-ROOT.zip'
        n,h=archive(mode,{},edition=1485,previous=PRIOR,root=root,dest=dest,
                    instructions=GUIDE,prior_images=42,debug_only_images=('nes-mn4.bi3','nes-m36.bi3','nes-v47.bi3'))
        with ZipFile(dest/n) as z,ZipFile(src) as old:
            assert all(z.read(k)==old.read(k) for k in z.namelist() if k.startswith('sd2snes/') and k!='sd2snes/firmware.stm')
            assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
            report['packages'][mode]=dict(name=n,base=1484,sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
        hashes.append(h+'  '+n)
        print(n,len(fw),h)
    (dest/'SHA256.txt').write_text('\n'.join(hashes)+'\n')
    (ROOT/'analysis/nes-fps1485.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')

if __name__=='__main__':build()
