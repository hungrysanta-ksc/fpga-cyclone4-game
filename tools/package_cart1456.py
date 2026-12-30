# SPDX-License-Identifier: MIT
"""Package 1456 only after checking the receiver program, linked profiles and save tests."""
import json
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1456 import ARM,OUT,PRIOR,MODES
from package_boards1311 import sha
from package_fps1427 import archive

GUIDE="""세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
같은 종류의 1455에서 갱신하면 firmware.stm과 nes-lag.bi3 두 파일만 교체해도 됩니다.
여신전생 한글 v54는 기존 슬롯 1을 두 번 불러와 이동과 메뉴 복귀를 확인하세요. 원본 슬롯을 덮어쓸 필요는 없습니다.
라그랑주 포인트는 최근 전투 슬롯 1에서 위아래로 명령을 바꾸고 A로 결과창까지 진행하세요. 오른쪽 테두리와 글자가 아래로 밀리는지 확인하세요.
디버그판에서 수동 종료할 때는 L+R을 누르고 EXIT TO MENU를 선택하세요. 문제가 생기면 리셋 전 SD에 남은 debug1456 로그 4개를 보관하세요."""


def read(key):
    return json.loads((OUT/(key+'.json')).read_bytes())


def verify():
    routes={m:read('candidate/'+m+'-routes') for m in MODES}
    assert all(r['accepted']==116 and not r['changed'] for r in routes.values())
    assert len(read('candidate/retained'))==14
    slots=[read('candidate/lag'+x+'-save') for x in 'ab']
    assert all(s['modes']==list(MODES) and s['bytes']==22280 for s in slots)
    dds=read('megami/summary')
    assert dds['1455']==dds['1456'] and dds['normal_rows']==[224]*3
    assert dds['1456']['wire']['pixels']==172032 and dds['1456']['wire']['ea']==3
    gate=read('reload')
    steps=gate['results']
    assert gate['profiles']==list(MODES) and gate['slot']=='1b'
    assert all(steps[k]['resume_at']==[3] for k in ('normal','menu','reset_busy','legacy_ready'))
    assert not any(steps[k]['resume_at'] for k in ('copy_failure','stop','held_in_reset'))
    assert steps['reset_busy']['words']*8==dds['slot_bytes']
    fit=read('hdma/lag-fit')
    assert fit['modified']==['sink-program.hex'] and fit['STA_checks']==57
    assert fit['sram_pin_paths']==204 and fit['min_slack_ns']>=0
    assert sha((OUT/'hdma/fit/inputs/sink-program.hex').read_bytes())==sha((OUT/'hdma/lag/sink-program.hex').read_bytes())
    prog=sha(bytes.fromhex((OUT/'hdma/lag/sink-program.hex').read_text()))
    recv=read('receiver/final/summary')
    assert prog==recv['program']==fit['program'] and recv['verified_arm']==1456
    assert len(recv['rows'])==15 and recv['pixels']==401408
    for key,item in recv['rows'].items():
        profile,line,mask=key.split('_')
        lost=bool(int(mask)&2) if profile.startswith('old') else int(mask)==18
        assert bool(item['mismatch_max'])==lost and item['display_ack_max_line']<=246
    lower=read('receiver/lowerFinal')
    assert lower['arm']==1456 and lower['synthetic'] and set(lower['tests'])=={'162','163'}
    for y,r in lower['tests'].items():
        assert prog==r['program'] and r['latest_ack']<=246
        assert not any(r['mismatch']['dual_'+y+'_2'])
        assert all(r['mismatch']['old_'+y+'_2'])
    menu=read('hdma/menu03/result')
    assert [x['stop'] for x in menu]==[False,False,True]
    assert all(x['program']==prog for x in menu)
    assert all(x['resume_rgb'] and x['acks']==123 for x in menu[:2])
    regression={}
    for key in ('ladder','mixed','reentry','directed'):
        case=key+'-' if key!='directed' else ''
        r=read('lag-tests/equivalent-candidate-vs-'+case+'candidate-comparison')
        assert r['versions']['second']==r['versions']['candidate']
        regression[key]={k:r[k] for k in ['guards','line_checks','pin_frames']}
    return dict(routes=routes,retained_headers=14,megami=dds,slot_restart=gate,lag_slots=slots,
                camera=read('camera'),nes_registers=read('example'),receiver=recv,
                extra_split=lower,menu=menu,regression=regression,quartus=fit)


def package():
    proof=verify()
    image=(OUT/'hdma/nes-lag.bi3').read_bytes()
    assert sha(image)==proof['quartus']['image_sha256']
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    files={}
    for mode in MODES:
        name,digest=archive(mode,{'nes-lag.bi3':image},edition=1456,previous=PRIOR,
                            root=ARM,dest=dest,instructions=GUIDE,prior_images=41)
        with ZipFile(dest/name) as z,ZipFile(PRIOR/'handoff'/name.replace('1456','1455')) as old:
            assert z.testzip() is None and set(z.namelist())==set(old.namelist())
            names=[n for n in z.namelist() if n.startswith('sd2snes/')]
            changed={n for n in names if z.read(n)!=old.read(n)}
            assert changed=={'sd2snes/firmware.stm','sd2snes/nes-lag.bi3'}
            assert json.loads(z.read('manifest.json'))['files']=={n[8:]:sha(z.read(n)) for n in names}
            assert not any(n.lower().endswith(('.nes','.nsv','.srm','.mp4')) for n in z.namelist())
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'debug1456' in fw)==(mode=='debug')
        files[name]=dict(sha256=digest,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1456,prior=1455,files=files,images=41,fpga_changes=['nes-lag.bi3'],
                physical_verified=False,**proof)
    (REPO/'analysis/nes-cart1456.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(files)


if __name__=='__main__':package()
