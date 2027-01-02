# SPDX-License-Identifier: MIT
"""Package both linked senders with the checked partial-map receiver images."""
from arm_fps1491 import OUT,PRIOR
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
    import receiver_fps1491 as rx
    from package_fps1470 import encode,decode,timing,check_sram
    checks={}
    for k in ('mn4','m36','v47'):
        name='nes-'+k+'.bi3'
        work=OUT/k/mode
        assert decode(data[name])==(rx.CPU/k/mode/'route/board.rbf').read_bytes()
        fit=rx.fitdir(k,mode)
        info=timing(fit)
        check_sram('v26',fit,info)
        assert info['min_slack_ns']>=0 and info['STA_checks']==57
        prog=bytes.fromhex((work/'client/sink-program.hex').read_text())
        assert prog==rx.receiver(bytes.fromhex((rx.CPU/k/mode/'client/sink-program.hex').read_text()))
        assert prog==bytes.fromhex((OUT/k/'release/client/sink-program.hex').read_text())
        raw=(work/'route/board.rbf').read_bytes()
        assert raw!=decode(data[name])
        data[name]=encode(raw)
        assert decode(data[name])==raw and len(data[name])<=1048576
        checks[k]=dict(min_ns=info['min_slack_ns'],checks=info['STA_checks'],sha256=sha256(data[name]).hexdigest(),rom=sha256(prog).hexdigest())
    fw=data['firmware.stm']=(OUT/'fixed'/mode/FIRMWARE).read_bytes()
    n,crc,inv=unpack_from('<III',fw,8)
    assert fw[:4]==b'STM3' and n+512==len(fw)<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
    assert (b'debug1491' in fw)==debug
    if debug:assert b'DEBUG1491' in fw
    manifest.update(edition=1491,files={k:sha256(v).hexdigest() for k,v in data.items()})
    title='1491 닌자거북이 전용 디버그판' if debug else '1491 전체 보드 배포판'
    guide=title+'\n전원을 끈 뒤 SD 루트에 sd2snes 폴더를 덮어쓰세요. 세이브와 기존 파일을 삭제하지 마세요.\n'
    if debug:
        guide+='''NES는 한글판 1f590c8c, 미국판 dbb3bc30, 터틀 파워 a86bdda9만 지원합니다.
1490 또는 1491 전체 배포판이 설치된 카드에 디버그판 폴더 전체를 덮어쓰세요.
수신기 3종도 바뀌었습니다. 펌웨어만 따로 교체하지 마세요.
미국 원본 The Manhattan Project를 실행할 때마다 바로 BUILDING 엘리베이터 슬롯 1을 불러오세요.
1. 좌우로 이동하며 적을 공격하고 60초 자동 종료까지 진행
2. 같은 슬롯을 불러온 후 60초 자동 종료까지 무입력
벽면, 점수판, 적과 주인공 주변에 잔상이나 누락이 있는지 확인하세요.
매회 자동 종료 후 debug1491 로그 네 개를 보관하세요. 일반 사용 시 1491 배포판 전체를 덮어쓰세요.
'''
    else:
        guide+='60초 제한과 진단 로그 기록이 없습니다. 펌웨어와 NES 보드 이미지를 함께 교체하세요.\n'
    name='NES-1491-'+('TMNT-' if debug else '')+mode.upper()+'-SD-ROOT.zip'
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
    stages['lift']=read(OUT/'fixed-lift.json')
    assert len(stages['lift'])==3 and len({e['pixels'] for e in stages['lift']})==1
    cycle=read(OUT/'cycle.json')
    assert len(cycle)==4 and len({e['pixels'] for e in cycle})==1
    assert cycle[2]['total_map']<cycle[1]['total_map']<cycle[0]['total_map']
    assert stages['lift'][1]['warm_map']<stages['lift'][0]['warm_map']
    clients={k:read(OUT/f'client-{k}.json') for k in stages}
    for k,values in clients.items():
        for i,v in enumerate(values):
            assert v['frames']==stages[k][0]['n']
            v.update(phases(k,1490+i,v))
            log=OUT/f'client-{k}{1490+i}-fixed'/'mesen.log'
            v['warnings']=[line for line in log.read_text(errors='replace').splitlines() if 'uninitialized' in line.lower()]
    assert read(OUT/'boundaries.json')['frames']==84
    strides={k:read(OUT/f'stride-{k}.json') for k in stages if k!='lift'}
    assert all(len(rows)==5 for rows in strides.values())
    profiles=read(OUT/'profiles.json')
    assert set(read(OUT/'restore.json'))==set(stages)-{'lift'}
    assert len(profiles)==14 and len(read(OUT/'guards.json'))==4
    compat=read(OUT/'compat.json')
    assert set(compat)==set(ids) and sum(bool(q['cuts']) for q in compat.values())==14
    assert len(read(OUT/'negative.json'))==4
    assert clients['lift'][1]['staggered']['seal_show']<clients['lift'][0]['staggered']['seal_show']
    from nes_library1458 import save
    h=sha256(save(0xdbb3bc30,1,6).read_bytes()).hexdigest()
    assert h==read(PRIOR/'building/report.json')['slot']
    report=dict(slot_sha256=h,before_alignment=read(OUT/"before-alignment-client-lift.json"),compat=compat,strides=strides,profiles=profiles,guards=read(OUT/'guards.json'),edition=1491,physical1490=read(PRIOR/'building/report.json')['runs'],lift=read(OUT/'cycle.json'),negative=read(OUT/'negative.json'),selectors=len(ids),
                boundaries=read(OUT/'boundaries.json'),arm_1490_release_1491_release_debug=work,
                stage3=stages,restore=read(OUT/'restore.json'),mesen_1490_1491=clients,packages={},physical1491=None)
    lines=[]
    for mode in ('debug','release'):
        item=report['packages'][mode]=package(mode,dest)
        lines.append(item['sha256']+'  '+item['name'])
        print(item)
    (dest/'SHA256.txt').write_text('\n'.join(lines)+'\n')
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1491.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':main()
