# SPDX-License-Identifier: MIT
"""Verify both fitted images, the linked ARM and the complete SD roots."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1450 import ARM, BASE, OUT, PRIOR, MODES, GAMES
from prepare_fps1435 import RTL as ORIGINAL_M5U
from prepare_fps1440 import ARM as ORIGINAL_COOL
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요. 기존 세이브는 먼저 백업하세요.
firmware.stm, nes-m5u.bi3, nes-cool.bi3 세 파일이 함께 바뀝니다.
라그랑주 포인트는 1번 슬롯에서 왼쪽 사다리를 오가며 복잡한 방으로 돌아와 걸어 보세요. 배경 어긋남과 잔상을 확인하세요.
천지를 먹다 II v0.91은 황제 대화 후 오른쪽 장수, 아래쪽 관우, 궁궐 밖 장비의 대사와 글자 갱신을 확인하세요.
천지를 먹다 2 (K)는 필드 슬롯 1을 불러와 전투에 진입한 뒤 적 그림, 명령창과 음악이 이어지는지 확인하세요.
각 게임에서 빈 슬롯 저장과 불러오기, L+R 메뉴와 SD 메뉴 복귀도 확인하세요. 디버그 로그는 회차별 네 파일을 같이 보관하세요."""

BOARDS={
 'm5u':('battle','shared',ORIGINAL_M5U,['cart_nrom.sv','rtl/nes.v']),
 'cool':('palace','fixed',ORIGINAL_COOL,['nes_checkpoint_memory.sv','nes_live_joint.sv',
                                      'nes_native_capture201.sv','nes_native_frame201.sv'])}

def image(k):
    case,build,old,expected=BOARDS[k]
    root=OUT/case
    fit=root/'fit02'
    def files(b):
        return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
    current=files(root/build/k)
    assert current==files(fit/'inputs')
    prior=files(old/k)
    assert current.keys()==prior.keys()
    changed=sorted(n for n in current if current[n]!=prior[n])
    assert changed==expected,changed
    from image_cart1413 import check_sram
    info=timing(fit)
    check_sram(k,fit,info)
    info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1450-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_text())
        assert proof['passed'] and proof['image_sha256']==sha(blob) and proof['rbf_sha256']==sha(raw)
    info.update(rbf_sha256=sha(raw),image_sha256=sha(blob),image_bytes=len(blob),
                programmer_sha256=proof['programmer_sha256'])
    (OUT/f'nes-{k}.bi3').write_bytes(blob)
    (OUT/f'{k}-fit.json').write_text(json.dumps(info,indent=2)+'\n')
    print('PASS',k,len(blob),info['min_slack_ns'],flush=True)

def load(path):
    return json.loads(path.read_bytes())

def regress():
    import regress_cart1446 as test
    with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
        test.main()

def package():
    from summary1450 import summary
    metrics=summary()
    fits={}
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={}
    for k,(case,_,_,_) in BOARDS.items():
        image(k)
        fit=load(OUT/f'{k}-fit.json')
        blob=(OUT/f'nes-{k}.bi3').read_bytes()
        assert sha(blob)==fit['image_sha256'] and fit['STA_checks']==57 and fit['min_slack_ns']>=0
        assert sha((OUT/case/'fit02/board.rbf').read_bytes())==fit['rbf_sha256']
        fits[k]=fit
        updates['nes-'+k+'.bi3']=blob
    jbr=load(OUT/'jbr-turn.json')
    assert jbr['frames']==14 and jbr['strips']
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga'],'jbr':['jbra']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    for k in BOARDS:
        save=load(ARM/f'{k}-save.json')
        assert list(MODES)==save['modes']
        checks[k]=save
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1450,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=40)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1450' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==40
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1450,prior=1449,arm_base=1448,files=files,images=40,retained=retained,routes=routes,
                checks=checks,fit=fits,ff3=ff,dq4=dq,jbr=jbr,metrics=metrics,physical_verified=False)
    (REPO/'analysis/nes-cart1450.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    for k in sys.argv[1:] or ['package']:
        if k=='package':package()
        elif k=='regress':
            regress()
            import turn_jbr1448 as test
            with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
                test.main()
        else:image(k)
