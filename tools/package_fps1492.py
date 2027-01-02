# SPDX-License-Identifier: MIT
"""Package both linked senders with the checked partial-map receiver images."""
from arm_fps1492 import OUT,PRIOR,BASE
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
    assert manifest['edition']==1491
    report=read(Path(__file__).resolve().parents[1]/'analysis/nes-fps1491.json')
    prior=report['packages'][mode]
    assert sha256(old.read_bytes()).hexdigest()==prior['sha256']
    checks=prior['receiver']
    for k,meta in checks.items():
        assert sha256(data['nes-'+k+'.bi3']).hexdigest()==meta['sha256']
    fw=data['firmware.stm']=(OUT/'fixed'/mode/FIRMWARE).read_bytes()
    n,crc,inv=unpack_from('<III',fw,8)
    assert fw[:4]==b'STM3' and n+512==len(fw)<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
    assert (b'debug1492' in fw)==debug
    if debug:assert b'DEBUG1492' in fw
    manifest.update(edition=1492,files={k:sha256(v).hexdigest() for k,v in data.items()})
    title='1492 닌자거북이 전용 디버그판' if debug else '1492 전체 보드 배포판'
    guide=title+'\n전원을 끈 뒤 SD 루트에 sd2snes 폴더를 덮어쓰세요. 세이브와 기존 파일을 삭제하지 마세요.\n'
    if debug:
        guide+='''NES는 한글판 1f590c8c, 미국판 dbb3bc30, 터틀 파워 a86bdda9만 지원합니다.
1491 또는 1492 전체 배포판이 설치된 카드에 디버그판 폴더 전체를 덮어쓰세요.
펌웨어만 따로 교체하지 마세요.
미국 원본 The Manhattan Project를 실행할 때마다 바로 BUILDING 엘리베이터 슬롯 1을 불러오세요.
1. 좌우로 이동하며 적을 공격하고 60초 자동 종료까지 진행
2. 같은 슬롯을 불러온 후 60초 자동 종료까지 무입력
벽면, 점수판, 적과 주인공 주변에 잔상이나 누락이 있는지 확인하세요.
매회 자동 종료 후 debug1492 로그 네 개를 보관하세요. 일반 사용 시 1492 배포판 전체를 덮어쓰세요.
'''
    else:
        guide+='60초 제한과 진단 로그 기록이 없습니다. 펌웨어와 NES 보드 이미지를 함께 교체하세요.\n'
    name='NES-1492-'+('TMNT-' if debug else '')+mode.upper()+'-SD-ROOT.zip'
    with ZipFile(dest/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,v in data.items():z.writestr('sd2snes/'+k,v)
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
        z.writestr('README-KO.txt',guide.encode('utf-8-sig'))
    with ZipFile(dest/name) as z:
        assert z.testzip() is None and all(z.read('sd2snes/'+k)==v for k,v in data.items())
        assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
    return dict(receiver=checks,name=name,sha256=sha256((dest/name).read_bytes()).hexdigest(),firmware=len(fw),free=212992-len(fw),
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
    dest=BASE/'handoff'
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
    stages['lift']=read(OUT/'fixed-lift.json')
    assert len(stages['lift'])==3 and len({e['pixels'] for e in stages['lift']})==1
    assert stages['lift'][1]['warm_map']<stages['lift'][0]['warm_map']
    clients={k:read(OUT/f'client-{k}.json') for k in stages}
    for k,values in clients.items():
        for i,v in enumerate(values):
            assert v['frames']==stages[k][0]['n']
            v.update(phases(k,1491+i,v))
            log=OUT/f'client-{k}{1491+i}-fixed'/'mesen.log'
            v['warnings']=[line for line in log.read_text(errors='replace').splitlines() if 'uninitialized' in line.lower()]
    assert read(OUT/'boundaries.json')['frames']==84
    profiles=read(OUT/'profiles.json')
    assert set(read(OUT/'restore.json'))==set(stages)-{'lift'}
    assert len(profiles)==14 and len(read(OUT/'guards.json'))==4
    compat=read(OUT/'compat.json')
    assert set(compat)==set(ids) and sum(bool(q['cuts']) for q in compat.values())==14
    assert clients['lift'][1]['staggered']['seal_show']<clients['lift'][0]['staggered']['seal_show']
    from nes_library1458 import save
    h=sha256(save(0xdbb3bc30,1,6).read_bytes()).hexdigest()
    assert h==read(PRIOR/'building/report.json')['slot']
    assert stages['lift'][1]['warm_wire']<stages['lift'][0]['warm_wire']
    for k in ('v47','m36','mn4'):
        assert stages[k][1]['warm_wire']==stages[k][0]['warm_wire']
    assert read(BASE/'selected1492/fixed-lift.json')[1]['pixels']==stages['lift'][1]['pixels']
    variants={k:read(BASE/'selected1492'/f'client-{k}.json') for k in stages}
    report=dict(slot_sha256=h,compat=compat,profiles=profiles,guards=read(OUT/'guards.json'),edition=1492,
                physical1491=read(PRIOR/'building/report.json')['runs'],selectors=len(ids),physical1492=None,
                boundaries=read(OUT/'boundaries.json'),arm_1491_release_1492_release_debug=work,
                stage3=stages,restore=read(OUT/'restore.json'),mesen_1491_1492=clients,
                unbounded_split=variants,packages={})
    lines=[]
    for mode in ('debug','release'):
        item=report['packages'][mode]=package(mode,dest)
        lines.append(item['sha256']+'  '+item['name'])
        print(item)
    (dest/'SHA256.txt').write_text('\n'.join(lines)+'\n')
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1492.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':main()
