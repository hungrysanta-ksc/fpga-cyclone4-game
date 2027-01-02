# SPDX-License-Identifier: MIT
"""Verify paired firmware, placed images and 65816 replay before packaging."""
from arm_fps1486 import OUT,PRIOR,WIDE
from receiver_fps1486 import fitdir,receiver
from package_fps1470 import archive,sha,read,encode,decode,timing,check_sram
from struct import unpack_from
from zlib import crc32
from zipfile import ZipFile
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
GUIDE="""1486 한글판 닌자거북이 2 슬롯 3
전원을 끄고 이 압축 파일의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
firmware.stm과 nes-v47.bi3, nes-mn4.bi3, nes-m36.bi3를 이전 판과 섞지 마세요.
디버그판은 마지막 퀵로드 후 60초에 자동 종료합니다. 배포판에는 시간 제한이 없습니다.
슬롯 3을 불러와 좌우 이동과 공격, 점프를 섞어 적이 많아지는 구간까지 3회 반복하세요.
수면 깨짐, 잔상, 피격 점멸과 긴 정지를 확인하고 매회 debug1486 로그 4개를 보관하세요.
배포판에서는 같은 장면과 L+R 메뉴 복귀 및 재로드를 확인하세요."""

def compare(key):
    pair=read(OUT/(key+'.json'))
    assert len(pair)==2 and [x['rgb'] for x in pair[0]]==[x['rgb'] for x in pair[1]]
    results=[]
    for j,rows in enumerate(pair):
        label=key.replace('-','')+('client' if j else 'prior')
        d=OUT/('client-'+label+'-fixed')
        for i,row in enumerate(rows,1):
            assert 225<=row['scanline']<262
            rgb=(d/f'{i}.rgb').read_bytes()
            assert len(rgb)==239*256*3 and sha(rgb)==row['rgb']
            n=row['rows']
            if n:
                size=192*n if n<=2 else 256*n if j else 2048
                assert row['wire_size']==1370+size
        results.append(dict(frames=len(rows),rows=[x['rows'] for x in rows],
            latest_line=max(x['scanline'] for x in rows),
            seal_dma=sum(sum(x['dma']) for x in rows),seal_jobs=sum(len(x['dma']) for x in rows),
            **{k:sum(x[k] for x in rows) for k in ('begin_ack','seal_to_last_dma','seal_ack','frames_elapsed','wire_size')}))
    assert results[1]['seal_dma']<results[0]['seal_dma']
    assert results[1]['seal_ack']<results[0]['seal_ack']
    return results

def build():
    root=OUT/'fixed'
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    ids=read(root/'selectors.json')
    cross=read(root/'cross.json')
    formats=read(OUT/'formats.json')
    assert ids.keys()==formats.keys()==cross.keys() and len(ids)==76 and len(set(ids.values()))==42
    assert len(set(cross.values()))==len({x[2] for x in formats.values()})==1
    assert {int(i) for i,(k,s,d) in formats.items() if s==[2138,3162]}==WIDE
    scenes=read(OUT/'scenes.json')
    assert sum(r[0]['frames'] for r in scenes.values())==77
    assert all(len({x['pixels'] for x in r})==1 for r in scenes.values())
    clients={key:compare(key) for key in ('wave-v47','mixed-v47','stress-v47','stress-m36','stress-mn4')}
    check=read(root/'transition.json')
    assert check==read(PRIOR/'fixed/transition.json') and check['debug']==check['release']
    baseline=read(PRIOR/'physical1485.json')[:3]
    assert all(x['slot']==3 and not x['failed'] for x in baseline)
    report=dict(edition=1486,physical_1485=[x['by_window']['0-60'] for x in baseline],
                physical_1486=None,selectors=len(ids),receivers=sorted(WIDE),scenes=scenes,
                cpu_1485_1486=clients,transition_samples=check['samples'],images=42,packages={})
    hashes=[]
    for mode in ['debug','release']:
        name=mode+'-checks.json'
        assert read(root/name)==read(PRIOR/'fixed'/name) and read(root/name).keys()==ids.keys()
        images={}
        checks={}
        for k in ('v47','mn4','m36'):
            fit=fitdir(k,mode)
            work=OUT/k/mode
            t=timing(fit)
            check_sram('v26',fit,t)
            assert t['min_slack_ns']>=0 and t['STA_checks']==57
            raw=(work/'route/board.rbf').read_bytes()
            assert raw!=(fit/'board.rbf').read_bytes()
            rom=bytes.fromhex((work/'client/sink-program.hex').read_text())
            assert rom==receiver(bytes.fromhex((fit/'inputs/sink-program.hex').read_text()))
            assert rom==bytes.fromhex((OUT/k/'release/client/sink-program.hex').read_text())
            data=encode(raw)
            assert len(data)<=1048576 and decode(data)==raw
            images['nes-'+k+'.bi3']=data
            checks[k]=dict(placed_fit=str(fit.relative_to(PRIOR.parent)).replace(chr(92),'/'),
                           sta_checks=t['STA_checks'],min_slack_ns=t['min_slack_ns'],
                           rom_sha256=sha(rom),image_sha256=sha(data))
        n,h=archive(mode,images,edition=1486,previous=PRIOR,root=root,dest=dest,
                    instructions=GUIDE,prior_images=42,debug_only_images=tuple(images))
        with ZipFile(dest/n) as z:
            assert z.testzip() is None and not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
            report['packages'][mode]=dict(name=n,base=1485,sha256=h,firmware_bytes=len(fw),
                                           firmware_sha256=sha(fw),mif_updates=checks)
        hashes.append(h+'  '+n)
        print(n,len(fw),h)
    (dest/'SHA256.txt').write_text('\n'.join(hashes)+'\n')
    (ROOT/'analysis/nes-fps1486.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')

if __name__=='__main__':build()
