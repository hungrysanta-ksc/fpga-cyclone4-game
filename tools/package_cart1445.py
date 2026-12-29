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
from prepare_cart1445 import ARM,OUT,PRIOR,MODES,GAMES
from test_cart1445 import folder
import verify_jbr1445
import verify_lag1445
from image_cart1413 import check_sram
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing
from package_fps1427 import archive

GUIDE="""기존 세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
기믹 일본판에서 타이틀과 첫 스테이지의 반주, 점프 효과음을 확인하세요.
라그랑주 포인트 일본판에서 오프닝과 새 게임의 FM 선율과 반주를 확인하세요.
저스트 브리드 일본판에서 타이틀과 마을의 반주, 대사창을 확인하세요.
세 게임 각각 게임에 진입한 뒤 L+R로 빈 슬롯에 저장하세요. 조금 움직인 뒤 로드하세요.
화면과 소리가 이어지는지 확인하고 SD 메뉴로 돌아와 재실행 후 같은 슬롯도 확인하세요.
일반 저장은 라그랑주 포인트와 저스트 브리드에서 확인하세요.
라그랑주 포인트의 FM 음색과 음량은 근사치입니다. 저스트 브리드는 직접 음량을 쓰는 펄스 2채널을 지원합니다.
두 게임의 색 강조 효과는 기본 밝기로 표시되는 구간이 있습니다. 이상이 있으면 장면과 발생 시점을 알려주세요."""

def image(k):
    root=folder(k)
    fit={'lag':OUT/'lag/fit7','jbr':root/'town-fit','gim':root/'fit'}[k]
    if k=='lag':
        info=verify_lag1445.verify(7)
    elif k=='jbr':
        info=verify_jbr1445.verify()
    else:
        def files(b):
            return {f.relative_to(b):sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
        assert files(root/k)==files(fit/'inputs')
        info=timing(fit)
        check_sram('v26',fit,info)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1445-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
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

def evidence(path,markers):
    text=path.read_text(errors='replace')
    assert '# Errors: 0,' in text and all(m in text for m in markers), path

def package():
    from display_cart1445 import verify as display
    usage=load(OUT/'usage.json')
    assert {k:v['channels_observed'] for k,v in usage.items()}=={'lag':6,'gim':3,'jbr':2}
    for path,markers in [
        ('gim/extended/tones-vsim.log',['# PASS 16 envelope shapes','# PASS 32 PRG pages']),
        ('jbr/pulse-vsim.log',['# PASS two pulse duty','restore 2048']),
        ('lag/synth-fm-vsim.log',['# PASS feedback and rectification','# PASS VRC7a six voices','restore 256 samples']),
        ('lag/mapper-vsim.log',['# PASS VRC7a PRG banks']),
        ('lag/live/epoch-vsim.log',['# PASS epoch carry']),
        ('lag/live/replay-1445-lag-flash-vsim.log',['owned=1 valid=1 errors=0000000 patcherr=00 rows=224'])]:
        evidence(OUT/path,markers)
    def payload(name):
        return [line for line in (folder('lag')/name).read_bytes().splitlines() if line.startswith(b'# WORD ')]
    normal=payload('replay-1445-lag-vsim.log')
    assert normal and normal==payload('replay-1445-lag-flash-vsim.log')
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    checks={}
    updates={}
    for k,(chip,name,words) in GAMES.items():
        f=f'nes-{name}.bi3'
        updates[f]=(OUT/f).read_bytes()
        fit=load(OUT/f'{k}-fit.json')
        assert sha(updates[f])==fit['image_sha256']
        route={'lag':OUT/'lag/fit7','jbr':folder(k)/'town-fit','gim':folder(k)/'fit'}[k]
        assert sha((route/'board.rbf').read_bytes())==fit['rbf_sha256']
        assert fit['STA_checks']==57 and fit['min_slack_ns']>=0
        arm=load(ARM/f'{k}-check.json')
        assert arm['retail']['menu_released']
        slot=load(ARM/f'{k}-save.json')
        assert slot['bytes']==words*8
        path=folder(k)
        log=(path/f'{k}-vsim.log').read_text(errors='replace')
        assert '# PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in log and '# Errors: 0,' in log
        evidence(path/'checkpoint-vsim.log',[f'# PASS cart SPI {words} words each way'])
        evidence(path/f'loader-{k}-vsim.log',[f'# PASS {k} ','bank fault, retained restart, STOP'])
        checks[k]=dict(id=hex(chip),board=fit,menu=arm,slot=slot,usage=usage[k],display=display(k),
                      cold_load_fetches=64,cold_load_pixels=61440)
    routes={mode:load(ARM/f'{mode}-routes.json') for mode in MODES}
    retained=load(ARM/'retained.json')
    assert len(retained)==14 and all(row['accepted']==116 and not row['changed'] for row in routes.values())
    files={}
    for mode in MODES:
        name,h=archive(mode,updates,edition=1445,previous=PRIOR,root=ARM,dest=dest,
                       instructions=GUIDE,new_files=tuple(updates))
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            assert fw[:4]==b'STM3' and (b'debug1445' in fw)==(mode=='debug')
            size,crc,inv=unpack_from('<III',fw,8)
            assert size+512==len(fw) and crc32(fw[512:])==crc==inv^0xffffffff
            assert not any(n.endswith(('.nes','.nsv','.srm')) for n in z.namelist())
        files[name]=dict(sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    report=dict(edition=1445,prior=1444,files=files,images=40,retained=retained,routes=routes,
                checks=checks,lag_flash_words_equal=len(normal),physical_verified=False)
    (REPO/'analysis/nes-cart1445.json').write_text(json.dumps(report,indent=2)+'\n')
    print(files)
if __name__=='__main__':
    for op in sys.argv[1:] or ['package']:
        if op=='package':package()
        else:image(op)
