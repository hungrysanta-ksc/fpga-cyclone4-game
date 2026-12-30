# SPDX-License-Identifier: MIT
"""Package signed-off MS only. Check other images for matching ownership rules."""
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from tempfile import TemporaryDirectory
from shutil import copyfile
import json,re
from prepare_fps1461 import OUT,ARM,PREV,IMAGES,split_snapshot,hold_gate
from rtl_cart1459 import mother,goemon
from rtl_cart1460 import board as x5u
from package_fps1427 import archive
from package_boards1311 import sha,encode
from package_cart1459 import validate

GUIDE="""기존 저장 파일과 설정을 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
firmware.stm과 nes-ms.bi3를 함께 교체하세요. 저장 형식은 1460과 같습니다.
Cocoron (J-K_v1.0.0_261024).nes를 실행하고 60초간 패드를 누르지 마세요.
디버그판에서 메뉴로 돌아오면 같은 조건으로 총 3번 실행하고 회차별 로그 4개를 보관하세요.
특히 25~60초 자동 시연에서 그래픽 깨짐과 멈춤이 있는지 확인하세요.
배포판에서는 스테이지 진입, 퀵세이브와 퀵로드, 메뉴 복귀를 확인하세요."""

def audit():
    # The same physical chrram board has two receiver variants.
    result={k:[] for k in ('same_contract','existing_early','other')}
    changed={'191':mother,'v4c':goemon,'x5u':x5u}
    for mode in ('debug','release'):
        with ZipFile(PREV/f'handoff/NES-1460-{mode.upper()}-SD-ROOT.zip') as z:
            for name in sorted(n for n in z.namelist() if n.startswith('sd2snes/nes-')):
                key=name[12:-4]
                variant=key+'-debug' if key=='chrram' and mode=='debug' else key
                src=IMAGES/variant
                if key in changed:
                    b=changed[key]
                    image=encode((b.parent/'board.rbf').read_bytes())
                else:
                    b=src/'board'
                    image=(src/Path(name).name).read_bytes()
                assert z.read(name)==image,variant
                if mode=='debug' and key!='chrram':continue
                live=(b/'nes_live_joint.sv').read_text()
                kind='other'
                if 'nes_chr_snapshot snapshot(' in live:
                    if '.retire(plan_closed204 && retire_permitted204)' in live:
                        kind='existing_early'
                    elif '.retire(retire_commit204 && retire_permitted204)' in live:
                        with TemporaryDirectory() as tmp:
                            for n in ('nes_live_joint','nes_capture_lease201','nes_plan_batch206',
                                      'nes_source_tile192','nes_chr_snapshot','nes_direct206'):
                                copyfile(b/(n+'.sv'),Path(tmp)/(n+'.sv'))
                            try:
                                split_snapshot(Path(tmp))
                                hold_gate(Path(tmp))
                            except (AssertionError,ValueError):
                                pass
                            else:kind='same_contract'
                result[kind].append(variant)
    assert sum(map(len,result.values()))==43 and 'ms' in result['same_contract']
    return result

def package():
    dest=OUT/'handoff'
    board=OUT/'fit/inputs'
    info,image=validate(board,'ms')
    info['source'].update({n:sha((board/n).read_bytes()) for n in
        ['board.sdc','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv',
         'nes_native_export203.sv','nes_native_spi165.sv','nes_input_times1035.sv']})
    control=json.loads((OUT/'control.json').read_bytes())
    checks={}
    for key in 'cocoron zelda jesus link ff hokuto herc dragon'.split():
        row=json.loads((OUT/(key+'.json')).read_bytes())
        assert row['menu'] and row['id'] in (0x85,0x8f)
        if key in ('cocoron','zelda'):assert row['bidirectional']
        checks[key]=row
    rates=json.loads((OUT/'speeds.json').read_bytes())
    assert sum(map(len,rates['hz'].values()))==192
    spi=json.loads((OUT/'fit/spi1414/result.json').read_bytes())
    assert len(spi['phases'])==16 and all(sha((board/n).read_bytes())==h
        for n,h in spi['sources'].items() if n!='spi1277_tb.sv')
    log=(OUT/'rtl.log').read_text()
    cases={}
    for phase in (1,2):
        for dirty in (0,1):
            for early in (0,1):
                tag=f'ms-{phase}-{early}-{dirty}'
                m,=re.findall(fr'^{tag} # FIRST clocks=(\d+) bytes=26 before_EA={early} # PASS \w+ early={early} phase={phase} drain owner wrap cold$',log,re.M)
                cases[tag]=int(m)
        assert cases[f'ms-{phase}-1-1']==cases[f'ms-{phase}-1-0']==cases[f'ms-{phase}-0-0']<cases[f'ms-{phase}-0-1']
    candidates=audit()
    print(candidates)
    files={}
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        name,digest=archive(mode,{'nes-ms.bi3':image},edition=1461,previous=PREV,root=ARM,dest=dest,
                            instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
            assert b'/sd2snes/saves/nes/' in fw and b'.slot%lu%c.nsv' in fw
            assert not any(n.lower().endswith(('.nes','.nsv','.srm','.mp4')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') and n.endswith('.bi3') for n in z.namelist())==42
            files[name]=dict(sha256=digest,firmware_sha256=sha(fw),firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    data=dict(edition=1461,prior=1460,boards=42,hardware_verified=False,ms=info,files=files,
              tests=checks,rates=rates,spi=spi,first_block_clocks_phase_early_dirty=cases,
              prior_snapshot_audit=candidates,**control)
    out=Path(__file__).resolve().parents[1]/'analysis/nes-fps1461.json'
    out.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    package()
