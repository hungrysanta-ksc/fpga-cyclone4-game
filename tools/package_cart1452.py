# SPDX-License-Identifier: MIT
"""Verify the new MMC5 image, the linked ARM and the complete SD roots."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1452 import ARM, BASE, OUT, PRIOR, MODES, GAMES
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""기존 저장 폴더를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
firmware.stm과 nes-jbk.bi3를 함께 교체하세요. 1451 펌웨어와 섞어서 사용하지 마세요.
저스트 브리드 v1.6 한글판은 슬롯 1에서 위와 좌우로 이동하며 화면과 소리, 메뉴, 다른 슬롯 저장 및 복원을 확인하세요.
천지를 먹다 2 (K)는 전투 중 저장한 슬롯 1에서 A를 반복해 적의 반격 때 대사창과 전장 경계를 봐 주세요.
디버그판은 60초 뒤 자동으로 돌아옵니다. 배포판은 시간 제한이 없습니다."""

BOARDS={'jbk':('jbr','trial02','fit02')}

def image(k):
    case,build,trial=BOARDS[k]
    root=OUT/case
    fit=root/trial
    from board_cart1452 import BOARDS as sources,generate
    old=sources[k]
    def files(b):
        return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
    current=files(root/build/k)
    assert current==files(fit/'inputs')
    generate(k,root/'rebuild')
    assert current==files(root/'rebuild'/k)
    prior=files(old)
    assert not prior.keys()-current.keys()
    changed=sorted(n for n in current if current[n]!=prior.get(n))
    assert changed==['nes_chr_snapshot.sv','nes_rom_loader.sv','sink-program.hex'],changed
    from image_cart1413 import check_sram
    info=timing(fit)
    check_sram(k,fit,info)
    info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1452-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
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

def replay():
    from report_cart1452 import verify
    return verify()

def package():
    metrics=load(OUT/'retention.json')
    regression=replay()
    fits={}
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={}
    for k,(case,_,trial) in BOARDS.items():
        image(k)
        fit=load(OUT/f'{k}-fit.json')
        blob=(OUT/f'nes-{k}.bi3').read_bytes()
        assert sha(blob)==fit['image_sha256'] and fit['STA_checks']==57 and fit['min_slack_ns']>=0
        assert sha((OUT/case/trial/'board.rbf').read_bytes())==fit['rbf_sha256']
        fits[k]=fit
        updates['nes-'+k+'.bi3']=blob
    jbr=load(OUT/'jbr-turn.json')
    assert jbr['frames']==14 and jbr['strips']
    checks={}
    for k,(chip,name,words) in GAMES.items():
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        saves=[load(ARM/(n+'-save.json')) for n in {'gim':['gima','gimb'],'lag':['laga'],'jbr':['jbra'],'jbk':['jbk']}[k]]
        assert all(slot['bytes']==words*8 and list(MODES)==slot['modes'] for slot in saves)
        if k=='jbk':
            state=Path.home()/'Downloads/5106b981-100000-1a-Just Breed.nsv'
            assert saves[0]['payload_sha256']==sha(state.read_bytes()[36:])
        checks[k]=dict(id=hex(chip),menu=arm,saves=saves)
    for k in ('cool','m5u'):
        save=load(ARM/f'{k}-save.json')
        assert list(MODES)==save['modes']
        checks[k]=save
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1452,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=41)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1452' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==41
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1452,prior=1451,arm_base=1451,files=files,images=41,retained=retained,routes=routes,
                checks=checks,fit=fits,ff3=ff,dq4=dq,jbr=jbr,metrics=metrics,regression=regression,physical_verified=False)
    (REPO/'analysis/nes-cart1452.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    for k in sys.argv[1:] or ['package']:
        if k=='package':package()
        elif k=='regress':
            regress()
            import turn_jbr1448 as test
            with patch.multiple(test,ARM=ARM,BASE=BASE,OUT=OUT):
                test.main()
        elif k=='lag':
            import lagbench1450 as lab
            with patch.multiple(lab,ARM=ARM,PREV=BASE,OUT=OUT):
                for scene in ('ladder','reentry','mixed','directed'):
                    lab.test(scene)
        else:image(k)
