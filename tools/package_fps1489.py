# SPDX-License-Identifier: MIT
"""Package both linked senders with the original verified receiver images."""
from arm_fps1489 import OUT,PRIOR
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
    assert (b'debug1489' in fw)==debug
    if debug:assert b'DEBUG1489' in fw
    manifest.update(edition=1489,files={k:sha256(v).hexdigest() for k,v in data.items()})
    title='1489 닌자거북이 전용 디버그판' if debug else '1489 전체 보드 배포판'
    guide=title+'\n전원을 끈 뒤 SD 루트에 sd2snes 폴더를 덮어쓰세요. 세이브와 기존 파일을 삭제하지 마세요.\n'
    if debug:
        guide+='''NES는 한글판 1f590c8c, 미국판 dbb3bc30, 터틀 파워 a86bdda9만 지원합니다.
1488 또는 1489 전체 배포판이 설치된 카드에서 사용하세요.
한글판 슬롯 3 로드 후 60초씩 거리 유지, 근접 공격, 자유 플레이 순으로 진행하세요.
점프, 피격 점멸, 적이 겹칠 때 잔상과 물결을 확인하세요.
매회 자동 종료 후 debug1489 로그 네 개를 보관하세요. 일반 사용 시 1489 배포판 전체를 덮어쓰세요.
'''
    else:
        guide+='60초 제한과 진단 로그 기록이 없습니다. 42개 NES 보드 이미지는 1488과 같습니다.\n'
    name='NES-1489-'+('TMNT-' if debug else '')+mode.upper()+'-SD-ROOT.zip'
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
    clients=read(OUT/'clients.json')
    assert sum(v[0]['frames'] for v in clients.values())==261
    for k,values in clients.items():
        for i,v in enumerate(values):
            v.update(phases(k,1488+i,v))
    schedule=read(OUT/'schedule.json')
    assert len(schedule['guards'])==4 and read(OUT/'boundaries.json')['frames']==84
    assert all(v[0]['obj']==v[1]['obj'] for v in work.values())
    sweep=read(OUT/'phases.json')
    assert len(sweep)==3 and sum(v[0]['n'] for v in sweep.values())==118
    report=dict(staggered=sweep,schedule=schedule,edition=1489,physical1488=read(PRIOR/'physical1488.json'),selectors=len(ids),
                boundaries=read(OUT/'boundaries.json'),arm_1488_release_1489_release_debug=work,
                mesen_1488_1489=clients,packages={},physical1489=None)
    lines=[]
    for mode in ('debug','release'):
        item=report['packages'][mode]=package(mode,dest)
        lines.append(item['sha256']+'  '+item['name'])
        print(item)
    (dest/'SHA256.txt').write_text('\n'.join(lines)+'\n')
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1489.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':main()
