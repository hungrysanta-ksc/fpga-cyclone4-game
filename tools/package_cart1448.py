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
from prepare_cart1448 import ARM,OUT,PRIOR,MODES,GAMES
from board_jbr1448 import SOURCE,check
from audit_left1448 import audit
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요. firmware.stm과 nes-jbr.bi3를 모두 교체하세요. 음량은 1447과 같습니다.
저스트 브리드 디버그판에서 슬롯 1을 불러와 위쪽으로 걷다가 막히면 좌우로 이동하세요. 자동 종료 전에 튕기면 로그 네 개를 보관하세요.
라그랑주 포인트는 슬롯 1을 불러와 같은 장소에서 이동하고 대화한 뒤 L+R 메뉴와 복귀를 확인하세요.
기존 슬롯과 별도의 빈 슬롯에 저장하고 불러오기와 SD 메뉴 복귀도 확인하세요."""

def image(k):
    assert k=='jbr'
    root=OUT/k
    fit=root/'fit'
    def files(b):
        return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
    current=files(root/k)
    assert current==files(fit/'inputs')
    prior=files(SOURCE)
    assert current.keys()==prior.keys()
    changed=sorted(n for n in current if current[n]!=prior[n])
    assert changed==['sink-program.hex'],changed
    info=timing(fit)
    report=(fit/'board.map.rpt').read_text(errors='replace')
    for pin in ('RAM_WE','RAM_OE'):
        assert f'Pin "{pin}" is stuck at VCC' in report
    info.update(receiver=check(),external_sram='OE and WE tied high')
    info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1448-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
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
    clients=audit()
    lag=load(OUT/'lag-metrics.json')
    assert lag['current']['ack_count']==1037 and lag['current']['groups_431']==26
    loans=load(OUT/'lag-loans.json')
    a,b=loans['nes-window1447'],loans['nes-window1448']
    assert a['2']==b['2'] and b['stop18'] and b['identity']
    assert all(b[k]['polls']<a[k]['polls'] and b[k]['pixels_cgram']==a[k]['pixels_cgram'] for k in ('68','120'))
    jbr=load(OUT/'column.json')
    assert jbr['old_strip'].startswith('e00a0200') and jbr['matched_full_map']
    assert jbr['tests']['strip'][0]==7 and jbr['images']==check()
    turn=load(OUT/'jbr-turn.json')
    assert turn['strips'] and turn['frames']==14
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    ff=load(OUT/'ff.json')
    dq=load(OUT/'dq.json')
    assert all(not ff[k]['scene']['changed_pixels'] for k in ('item','menu','boss'))
    assert [dq[k]['frames'] for k in ('north','turn')]==[6,12]
    updates={'nes-jbr.bi3':(OUT/'nes-jbr.bi3').read_bytes()}
    fit=load(OUT/'jbr-fit.json')
    assert sha(updates['nes-jbr.bi3'])==fit['image_sha256']
    assert sha((OUT/'jbr/fit/board.rbf').read_bytes())==fit['rbf_sha256']
    assert fit['STA_checks']==57 and fit['min_slack_ns']>=0 and fit['receiver']==jbr['images']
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
        name,h=archive(mode,updates,edition=1448,previous=PRIOR,root=ARM,dest=dest,instructions=GUIDE,prior_images=40)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1448' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') for n in z.namelist())==40
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1448,prior=1447,files=files,images=40,retained=retained,routes=routes,
                checks=checks,lag=lag,lag_loans=loans,fit=fit,left_columns=clients,jbr=jbr,jbr_turn=turn,
                ff3=ff,dq4=dq,physical_verified=False)
    (REPO/'analysis/nes-cart1448.json').write_text(json.dumps(report,indent=2)+'\n')
    print(files)

if __name__=='__main__':
    for k in sys.argv[1:] or ['package']:
        if k=='package':package()
        elif k=='regress':regress()
        else:image(k)
