# SPDX-License-Identifier: MIT
"""Package 1464 from checked 1463 archives. No ROMs, states or recordings."""
from zipfile import ZipFile,ZIP_DEFLATED
from struct import unpack_from
from zlib import crc32
from pathlib import Path
import json
from prepare_cart1464 import OUT,BASE,fit_for,read,client
from package_fps1427 import archive,FIRMWARE
from package_boards1311 import encode,decode,sha,timing
from image_cart1413 import check_sram

DEST=OUT/'handoff'
GUIDE="""기존 저장을 백업한 뒤 한 판본의 sd2snes 폴더만 SD 루트에 덮어쓰세요.
마더 한글판에서 필드를 이동하고 물건 메뉴와 전투, 퀵로드와 메뉴 복귀를 확인하세요.
파이널판타지 III 전투 전환에 반복되는 밝기 변화가 있습니다. 빛에 민감하다면 해당 시험을 피하세요.
흑백과 컬러 교대, 전환 후 색 복원, 전투창과 아이템창을 확인하세요."""

def board(k,fit):
    root=OUT/fit
    info=timing(root)
    assert info['STA_checks']==57 and info['min_slack_ns']>=0
    check_sram('mxr' if k=='191' else 'active',root,info)
    b=root/'inputs'
    a=fit_for(k)/'inputs'
    assert read(b)==read(client(k))
    def names(d):return {f.relative_to(d).as_posix() for f in d.rglob('*') if f.is_file()}
    assert names(a)==names(b)
    target=root.parent/('committed' if k=='191' else 'compact' if k=='chrram-debug' else 'board')
    assert all((target/f).read_bytes()==(b/f).read_bytes() for f in names(b))
    changes={f:sha((b/f).read_bytes()) for f in sorted(names(b)) if (a/f).read_bytes()!=(b/f).read_bytes()}
    expected={'rtl/nes.v'} if k=='191' else {'nes_live_joint.sv'}
    if k=='chrram-debug':expected.add('nes_native_raster181.sv')
    assert changes.keys()-{'sink-program.hex'}==expected
    raw=(root/'board.rbf').read_bytes()
    data=encode(raw)
    assert decode(data)==raw
    info.update(source=changes,image_sha256=sha(data),receiver_sha256=sha(read(b)))
    print(k,info['LE'],info['LAB'],info['min_slack_ns'],flush=True)
    return info,data

def package():
    DEST.mkdir(exist_ok=True)
    files,images,fits={},{},{}
    for k,fit in [('191','fit2'),('chrram','chrram/fit'),('m5f','m5f/fit'),('chrram-debug','chrram-debug/fit2')]:
        fits[k],images[k]=board(k,fit)
    log=(OUT/'rtl.log').read_text()
    assert 'PASS matched 1463 ROM error 2 e200c31ff421a7f2' in log and 'PASS 1464 committed' in log
    assert 'PASS 191 sampled=256 grants=256 max_hold=10' in log and 'PASS 1458 context' in log
    assert log.count('# PASS stride=')==40
    for phase in (0,1):
        for n,total in [(0,1),(31,3)]:
            assert log.count(f'PASS stride=2 phase={phase} flips={n} seen=32')==total
    assert len(json.loads((OUT/'clock.json').read_bytes()))==5
    for game in ['mother','121','124','125']:
        entry=json.loads((OUT/'trial'/(game+'-check.json')).read_bytes())
        assert entry['retail']['menu_released'] and entry['debug_begin'][-1]==0x61
    for mode in ['debug','release','long-debug']:
        if mode!='long-debug':
            updates={f'nes-{k}.bi3':images[k+'-debug' if mode=='debug' and k=='chrram' else k] for k in ['191','m5f','chrram']}
            name,_=archive(mode,updates,edition=1464,previous=BASE,root=OUT/'trial',dest=DEST,
                          instructions=GUIDE,prior_images=42,reuse_release_firmware=True)
        else:
            name='NES-1464-LONG-DEBUG-SD-ROOT.zip'
            fw=(OUT/'long/debug'/FIRMWARE).read_bytes()
            assert b'm191=5250' in fw and b'debug1464' in fw
            note='NES 1464 장시간 디버그판\n마더 191 보드는 시간 제한이 없고 다른 보드는 60초입니다.\n수동 종료는 L+R에서 EXIT TO MENU입니다. SD 목록 복귀 후 debug1464 로그 4개를 보관하세요.\n'
            with ZipFile(DEST/'NES-1464-DEBUG-SD-ROOT.zip') as orig,ZipFile(DEST/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
                manifest=json.loads(orig.read('manifest.json'))
                manifest['profile']=mode
                manifest['files']['firmware.stm']=sha(fw)
                for f in manifest['files']:
                    z.writestr('sd2snes/'+f,fw if f=='firmware.stm' else orig.read('sd2snes/'+f))
                z.writestr('manifest.json',json.dumps(manifest,indent=2))
                z.writestr('README-KO.txt',(note+GUIDE).encode('utf-8-sig'))
        with ZipFile(DEST/name) as z,ZipFile(BASE/'handoff'/name.replace('1464','1463')) as old:
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc==crc32(fw[512:])==inv^0xffffffff
            assert z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(old.namelist())
            hashes=json.loads(z.read('manifest.json'))['files']
            assert all(sha(z.read('sd2snes/'+f))==h for f,h in hashes.items())
            expected={'nes-191.bi3','nes-m5f.bi3','nes-chrram.bi3'}
            if mode!='release':expected.add('firmware.stm')
            assert {f for f in hashes if sha(old.read('sd2snes/'+f))!=hashes[f]}==expected
            assert not any(f.endswith(('.nes','.nsv','.srm')) for f in hashes)
            files[name]=dict(sha256=sha((DEST/name).read_bytes()),firmware_bytes=len(fw))
        print(name,len(fw),flush=True)
    (DEST/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()))
    survey=json.loads((OUT/'survey.json').read_bytes())
    assert set(survey['plain']) <= {x['board'] for x in survey['traces'].values()}
    assert survey['traces']['4be84aa7']['alternating_edges']==64
    from hardware_cart1464 import analyze
    hardware=analyze(Path.home()/'Downloads')
    assert hardware['context']=='e200c31ff421a7f2'
    report=dict(edition=1464,baseline=1463,hardware_tested=False,files=files,boards=fits,
        directed_191=dict(context='e200c31ff421a7f2',sample='21a7f2',pending='218ffa',line=84,dot=278,
                          matched_before=True,passed_after=True,cpu_write_inferred=True),
        flash=dict(reference=['3b0f3aa5','cb387002'],frames=[109,172],stride_2_before=[0,0],stride_2_after=[31,31]),
        survey=survey,input1463=hardware)
    (Path(__file__).resolve().parents[1]/'analysis/nes-cart1464.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':package()
