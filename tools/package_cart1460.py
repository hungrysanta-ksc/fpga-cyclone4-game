# SPDX-License-Identifier: MIT
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
import json
from prepare_cart1460 import OUT,ARM,BASE
from package_fps1427 import archive
from package_boards1311 import sha
from rtl_cart1460 import board,cases
from package_cart1459 import validate

GUIDE="""1459의 저장 방식과 기존 보드 구성을 유지합니다. 저장과 설정을 먼저 백업하세요.
한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 펌웨어와 nes-x5u.bi3를 함께 교체하세요.
Gun Sight (J)에서 GAME START를 선택하고 브리핑과 장비 선택을 지나 첫 스테이지까지 진행하세요.
상단 시야와 하단 계기판이 동시에 갱신되는지, 조작과 퀵세이브·퀵로드, 메뉴 복귀를 확인하세요.
디버그판은 60초 후 자동 종료하므로 긴 플레이는 배포판으로 확인하세요.
문제가 있으면 디버그판의 같은 회차 로그 4개를 보관하세요."""

def package():
    dest=OUT/'handoff'
    info,image=validate(board,'x5u')
    info['source'].update({n:sha((board/n).read_bytes()) for n in
        ['board.sdc','nes_spi_boot.sv','nes_source_epoch207.sv','nes_rom_physical.sv','nes_exrom_voyage1073.sv']})
    images={'x5u':info}
    updates={'nes-x5u.bi3':image}
    routes=json.loads((OUT/'routes.json').read_bytes())
    assert routes['profiles']==42 and not routes['previous_routes_changed']
    checks={}
    for key in cases:
        report=json.loads((ARM/(key+'-check.json')).read_bytes())
        assert report['retail']['menu_released']
        checks[key]=report
    for name in ['gun']+['loader-'+k for k in cases]:
        path=OUT/(name+'-vsim.log')
        assert path.stat().st_mtime>=max(p.stat().st_mtime for p in [board/'nes_rom_loader.sv',board/'nes_rom_spi.sv',OUT/'gun.pins'])
        result=path.read_text(errors='replace')
        assert '** Fatal' not in result and '** Error' not in result
        checks['rtl-'+name]=next(s[7:] for s in result.splitlines() if s.startswith('# PASS '))
    files={}
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        name,digest=archive(mode,updates,edition=1460,previous=BASE,root=ARM,dest=dest,
                            instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
            assert b'/sd2snes/saves/nes/' in fw and b'.slot%lu%c.nsv' in fw
            assert all(len(checks[k]['retail']['commands'])==4 and checks[k][mode]==len(fw) for k in cases)
            assert not any(n.lower().endswith(('.nes','.nsv','.srm','.mp4')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') and n.endswith('.bi3') for n in z.namelist())==42
            files[name]=dict(sha256=digest,firmware_sha256=sha(fw),firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    data=dict(edition=1460,prior=1459,boards=42,hardware_verified=False,images=images,files=files,
              routes=routes,tests=checks)
    out=Path(__file__).resolve().parents[1]/'analysis/nes-cart1460.json'
    out.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    package()
