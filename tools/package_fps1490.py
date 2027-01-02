# SPDX-License-Identifier: MIT
"""Package both linked senders with the original verified receiver images."""
from arm_fps1490 import OUT,PRIOR
from measure_fps1487 import FIRMWARE,unpack_from,crc32,sha256,ZipFile,ZIP_DEFLATED
from pathlib import Path
import json

def read(p):return json.loads(p.read_bytes())

def package(mode,dest):
    debug=mode=='debug'
    base=PRIOR
    old=next((base/'handoff').glob('*-'+mode.upper()+'-SD-ROOT.zip'))
    data={}
    with ZipFile(old) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('manifest.json'))
        assert len(manifest['files'])==(6 if debug else 47)
        for name,digest in manifest['files'].items():
            member=z.read('sd2snes/'+name)
            assert sha256(member).hexdigest()==digest
            data[name]=member
    fw=data['firmware.stm']=(OUT/'fixed'/mode/FIRMWARE).read_bytes()
    n,crc,inv=unpack_from('<III',fw,8)
    assert fw[:4]==b'STM3' and n+512==len(fw)<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
    assert (b'debug1490' in fw)==debug
    if debug:assert b'DEBUG1490' in fw
    manifest.update(edition=1490,files={k:sha256(v).hexdigest() for k,v in data.items()})
    title='1490 닌자거북이 전용 디버그판' if debug else '1490 전체 보드 배포판'
    guide=title+'\n전원을 끈 뒤 SD 루트에 sd2snes 폴더를 덮어쓰세요. 세이브와 기존 파일을 삭제하지 마세요.\n'
    if debug:
        guide+='''NES는 한글판 1f590c8c, 미국판 dbb3bc30, 터틀 파워 a86bdda9만 지원합니다.
1489 또는 1490 전체 배포판이 설치된 카드에서 사용하세요.
각 게임을 실행한 뒤 바로 슬롯 4를 불러오고, 스테이지 3 초반을 60초 자동 종료까지 진행하세요.
1. 닌자거북이 2 한글판
2. Turtle Power Edition
3. The Manhattan Project 미국 원본
전과 같은 방식으로 오른쪽으로 이동하면서 공격하세요. 종료 전까지 수동 종료와 퀵메뉴 재진입은 피하세요.
처음 30초의 스크롤과 배경 일부가 어긋나는지, 하단 상태창 경계와 점멸을 확인하세요.
미국 원본은 특히 25~30초 무렵의 끊김을 살펴보고, 후반 30초에도 같은 방식으로 진행하세요.
매회 자동 종료 후 debug1490 로그 네 개를 보관하세요. 일반 사용 시 1490 배포판 전체를 덮어쓰세요.
'''
    else:
        guide+='60초 제한과 진단 로그 기록이 없습니다. 42개 NES 보드 이미지는 1489와 같습니다.\n'
    name='NES-1490-'+('TMNT-' if debug else '')+mode.upper()+'-SD-ROOT.zip'
    with ZipFile(dest/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,v in data.items():z.writestr('sd2snes/'+k,v)
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
        z.writestr('README-KO.txt',guide.encode('utf-8-sig'))
    with ZipFile(dest/name) as z:
        assert z.testzip() is None and all(z.read('sd2snes/'+k)==v for k,v in data.items())
        assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
    return dict(name=name,sha256=sha256((dest/name).read_bytes()).hexdigest(),firmware=len(fw),free=212992-len(fw),
                firmware_sha256=sha256(fw).hexdigest())

def phases(label,ver,expected):
    # Receiver head to first DMA includes validation and any beam wait.
    path=OUT/('client-'+label+str(ver)+'-fixed')/'events.csv'
    rows=[]
    start=None
    for line in path.read_text().splitlines():
        t,k,v=line.split(',')
        t=int(t)
        if k=='head' and v=='3':
            assert start is None
            start=t
            first=None
            end=None
        if start and k=='dma' and first is None:first=t
        if start and k=='enddma':end=t
        if k=='show':
            assert start and first and end and 225<=int(v)<262
            rows.append([first-start,end-first,t-end])
            start=None
    assert len(rows)==expected['frames'] and sum(map(sum,rows))==expected['seal_ack']
    return dict(zip(('seal_first','dma_span','last_show'),map(sum,zip(*rows))))

def main():
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for name in ('fixed/release-checks.json','fixed/cross.json','formats.json','fixed/transition.json'):
        assert read(OUT/name)==read(PRIOR/name)
    ids=read(OUT/'fixed/selectors.json')
    assert len(ids)==76 and len(set(ids.values()))==42
    assert sum(v['frames'] for v in read(OUT/'checked.json').values())==101
    work=read(OUT/'fixed-work.json')
    assert sum(v[0]['n'] for v in work.values())==301
    assert all(len(v)==3 and len({e['pixels'] for e in v})==1 for v in work.values())
    stages={k:read(OUT/f'fixed-{k}.json') for k in ('v47','mn4','m36')}
    assert all(len(v)==3 and len({e['pixels'] for e in v})==1 for v in stages.values())
    assert sum(v[0]['n'] for v in stages.values())==38
    clients={k:read(OUT/f'client-{k}.json') for k in stages}
    for k,values in clients.items():
        for i,v in enumerate(values):
            assert v['frames']==stages[k][0]['n']
            v.update(phases(k,1489+i,v))
            log=OUT/f'client-{k}{1489+i}-fixed'/'mesen.log'
            v['warnings']=[line for line in log.read_text(errors='replace').splitlines() if 'uninitialized' in line.lower()]
    assert read(OUT/'boundaries.json')['frames']==84
    strides={k:read(OUT/f'stride-{k}.json') for k in stages}
    assert all(len(rows)==5 for rows in strides.values())
    profiles=read(OUT/'profiles.json')
    assert set(read(OUT/'restore.json'))==set(stages)
    assert len(profiles)==14 and len(read(OUT/'guards.json'))==4
    report=dict(strides=strides,profiles=profiles,guards=read(OUT/'guards.json'),edition=1490,physical1489=read(OUT/'physical1489.json'),selectors=len(ids),
                boundaries=read(OUT/'boundaries.json'),arm_1489_release_1490_release_debug=work,
                stage3=stages,restore=read(OUT/'restore.json'),mesen_1489_1490=clients,packages={},physical1490=None)
    lines=[]
    for mode in ('debug','release'):
        item=report['packages'][mode]=package(mode,dest)
        lines.append(item['sha256']+'  '+item['name'])
        print(item)
    (dest/'SHA256.txt').write_text('\n'.join(lines)+'\n')
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1490.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':main()
