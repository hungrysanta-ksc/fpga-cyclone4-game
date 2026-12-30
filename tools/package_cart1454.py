# SPDX-License-Identifier: MIT
"""Verify three ARM profiles and retain 40 unchanged board images from 1453."""
import json
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile, ZIP_DEFLATED
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1454 import ARM, LONG, OUT, PRIOR, MODES, GAMES
from package_boards1311 import sha
from package_fps1427 import archive

GUIDE="""기존 저장 폴더를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
1453에서 firmware.stm과 nes-jbk.bi3가 바뀌었습니다. 두 파일을 함께 교체하세요.
저스트 브리드 한글판은 마을 슬롯 1을 불러와 위쪽과 좌우로 걸으며 여러 사람에게 말을 걸어 주세요.
라그랑주 포인트는 전투 슬롯 1을 불러와 조작 없이 메시지창과 배경의 경계를 확인하세요.
디버그판에서 수동 종료 시 L+R을 누른 뒤 EXIT TO MENU를 선택하세요. 리셋하면 로그가 남지 않을 수 있습니다."""


def long_debug(dest):
    # Keep the regular debug board set and change the profile, guide and STM only.
    from package_fps1427 import FIRMWARE
    name='NES-1454-LONG-DEBUG-SD-ROOT.zip'
    fw=(LONG/'debug'/FIRMWARE).read_bytes()
    assert len(fw)<=212992
    guide=('NES 1454 LONG DEBUG\n저스트 브리드 한글판(JBK)만 60초 제한을 해제합니다. '
           '다른 보드는 60초 제한이 유지됩니다. 메뉴 복귀 후 debug1454 로그 네 개를 확인하세요.\n'+GUIDE+'\n')
    with ZipFile(dest/name.replace('LONG-','')) as src, ZipFile(dest/name,'w',ZIP_DEFLATED,compresslevel=9) as out:
        manifest=json.loads(src.read('manifest.json'))
        manifest['profile']='long-debug'
        manifest['files']['firmware.stm']=sha(fw)
        for k in src.namelist():
            if k.startswith('sd2snes/'):
                out.writestr(k,fw if k=='sd2snes/firmware.stm' else src.read(k))
        out.writestr('manifest.json',json.dumps(manifest,indent=2))
        out.writestr('README-KO.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
    return name,sha((dest/name).read_bytes())

def load(path):
    return json.loads(path.read_bytes())

def package():
    metrics=load(OUT/'mixed.json')
    from report_cart1454 import verify
    regression=verify()
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    fit=load(OUT/'jbk-fit.json')
    updates={'nes-jbk.bi3':(OUT/'nes-jbk.bi3').read_bytes()}
    assert sha(updates['nes-jbk.bi3'])==fit['image_sha256'] and fit['min_slack_ns']>0 and fit['STA_checks']==57
    jbr=load(OUT/'jbr-turn.json')
    assert jbr['frames']==14 and jbr['strips']
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga','lagb'],'jbr':['jbra'],'jbk':['jbk']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        if k=='jbk':
            state=Path.home()/'Downloads/5106b981-100000-1a-Just Breed.nsv'
            assert saves[0]['payload_sha256']==sha(state.read_bytes()[36:])
        if k=='lag':
            state=Path.home()/'Downloads/a1e48d00-80000-1b-Lagrange P.nsv'
            assert saves[1]['payload_sha256']==sha(state.read_bytes()[36:])
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    for k in ('cool','m5u'):
        save=load(ARM/f'{k}-save.json')
        assert list(MODES)==save['modes']
        checks[k]=save
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for profile in (*MODES,'long-debug'):
        mode='debug' if profile=='long-debug' else profile
        name,h=long_debug(dest) if profile=='long-debug' else archive(mode,updates,edition=1454,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=41)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            with ZipFile(PRIOR/'handoff'/name.replace('1454','1453').replace('LONG-','')) as prior:
                assert set(z.namelist())==set(prior.namelist())
                changed={n for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=prior.read(n)}
                assert changed=={'sd2snes/firmware.stm','sd2snes/nes-jbk.bi3'},changed
            assert z.read('sd2snes/nes-jbk.bi3')==updates['nes-jbk.bi3']
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['profile']==profile
            assert manifest['files']=={n[8:]:sha(z.read(n)) for n in z.namelist() if n.startswith('sd2snes/')}
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1454' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==41
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    assert len({r['firmware_sha256'] for r in files.values()})==3
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1454,prior=1453,arm_base=1453,files=files,images=41,fit=fit,retained=retained,routes=routes,
                checks=checks,ff3=ff,dq4=dq,jbr=jbr,metrics=metrics,regression=regression,physical_verified=False)
    (REPO/'analysis/nes-cart1454.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':package()
