# SPDX-License-Identifier: MIT
"""Validate the three independent expansions and package the SD root."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1447 import ARM,OUT,PRIOR,MODES,GAMES
from image_cart1413 import check_sram
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""세이브를 백업한 후 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 1446과 음량은 같습니다.
저스트 브리드 디버그판에서 슬롯 1을 불러와 위쪽으로 걷다가 막히면 좌우로 이동하세요. 자동 종료 전에 튕기면 로그 네 개를 보관하세요.
라그랑주 포인트는 슬롯 1을 불러와 같은 장소에서 이동하고 대화한 뒤 L+R 메뉴와 복귀를 확인하세요.
기믹은 이번에 표시 방식을 바꾸지 않았습니다. 우측 상단 적의 깜빡임은 PC에서도 나타납니다.
기존 슬롯과 별도의 빈 슬롯에 저장하고 불러오기와 SD 메뉴 복귀도 확인하세요."""

def image(k):
    assert k=='lag'
    root=OUT/k
    fit=root/'fit'
    def files(b):
        return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
    current=files(root/k)
    assert current==files(fit/'inputs')
    prior=files(PRIOR/k/'fit/inputs')
    assert current.keys()==prior.keys()
    changed=sorted(n for n in current if current[n]!=prior[n])
    assert changed==['nes_chr_snapshot.sv','nes_live_joint.sv'],changed
    info=timing(fit)
    check_sram(k,fit,info)
    info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1447-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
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
    from metrics_lag1447 import validate
    lag=load(OUT/'lagwork/comparison.json')
    assert validate()==lag['rtl']
    assert lag['comparison']['1447']['replay']==lag['comparison']['1446']['replay']
    assert lag['comparison']['1447']['hz']['D1']==5250000
    jbr=load(OUT/'jbr-guards.json')
    assert len(jbr)==4 and len(set(row['sha'] for row in jbr.values()))==1
    for m in MODES:
        cases=jbr['1447-'+m]['checks']
        assert len(cases)==11 and {k for k,v in cases.items() if v['accepted']}=={'clean','crc','header'}
    gim=load(OUT/'gimwork/gim-check.json')
    assert not gim['mesen']['first_mesen_pin_mismatches'] and not gim['mesen']['second_outside_enemy']
    assert all(gim['oam'][y]['phase_flips']==239 for y in ('34','50'))
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={'nes-lag.bi3':(OUT/'nes-lag.bi3').read_bytes()}
    fit=load(OUT/'lag-fit.json')
    assert sha(updates['nes-lag.bi3'])==fit['image_sha256']
    assert sha((OUT/'lag/fit/board.rbf').read_bytes())==fit['rbf_sha256']
    assert fit['STA_checks']==57 and fit['min_slack_ns']>=0 and fit['sram_pin_paths']==204
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga'],'jbr':['jbra']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1447,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=40)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1447' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==40
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1447,prior=1446,files=files,images=40,retained=retained,routes=routes,
                checks=checks,lag=lag,fit=fit,gim=gim,jbr=jbr,ff3=ff,dq4=dq,
                jbr_fault_source="Replayed saved 444th plan with controlled E8 replies. Original E8 unavailable.",
                physical_verified=False)
    (REPO/'analysis/nes-cart1447.json').write_text(json.dumps(report,indent=2)+'\n')
    print(files)

if __name__=='__main__':
    for k in sys.argv[1:] or ['package']:
        if k=='package':package()
        elif k=='regress':regress()
        else:image(k)
