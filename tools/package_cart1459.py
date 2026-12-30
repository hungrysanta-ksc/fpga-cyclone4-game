# SPDX-License-Identifier: MIT
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
import json,re
from prepare_cart1459 import OUT,ARM,BASE
from package_fps1427 import archive
from package_boards1311 import timing,encode,decode,sha
from receiver1458 import program,read
from image_cart1413 import check_sram
from rtl_cart1459 import mother,goemon

GUIDE="""1458의 저장 경로와 화면 분할 보호를 유지합니다. 저장과 설정을 먼저 백업한 후,
선택한 ZIP 안의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 두 판본을 섞지 마세요.
마더 한글판은 일반 저장을 불러와 물건을 여러 번 선택하고 취소하세요.
기존 saves/nes 안의 두 세대 파일을 그대로 두세요.
고에몽 외전 2는 이름 입력 후 첫 마을 진입, 이동과 대화, 퀵세이브·퀵로드를 확인하세요.
L+R 메뉴에서 종료한 뒤 다시 실행해 저장 내용이 남는지도 확인하세요.
길게 플레이할 때는 배포판을 사용하세요. 문제가 있으면 디버그판의 같은 회차 로그 4개를 보관하세요."""

def validate(inp,receiver):
    fit=inp.parent
    info=timing(fit)
    sram=fit/'sram.tsv'
    live=re.sub(rb'\s+',b'',(inp/'nes_live_joint.sv').read_bytes())
    assert b'.rom_ready(rom_ready&&!state_sleep)' in live
    if sram.exists() and len(sram.read_text().splitlines())>1:
        check_sram('active',fit,info)
    else:
        check_sram('mxr' if b'assignsram_drive=0;' in live else 'v26',fit,info)
    raw=(fit/'board.rbf').read_bytes()
    image=encode(raw)
    assert decode(image)==raw
    assert read(inp)==program(receiver,'release',raw=True)==program(receiver,'debug',raw=True)
    info.update(image_sha256=sha(image),rbf_sha256=sha(raw),receiver_sha256=sha(read(inp)),
                source={n:sha((inp/n).read_bytes()) for n in ['nes_probe.sv','rtl/nes.v','nes_live_joint.sv',
                 'cart_nrom.sv','fxpak_nes_screen137_top.sv','nes_rom_spi.sv','nes_rom_loader.sv','nes_rom_boot.sv','nes_rom_service.sv']})
    return info,image

def package():
    dest=OUT/'handoff'
    images={}
    updates={}
    for key,inp,ref in [('191',mother,'191'),('v4c',goemon,'x5u')]:
        images[key],updates['nes-'+key+'.bi3']=validate(inp,ref)
    routes=json.loads((OUT/'routes.json').read_bytes())
    assert routes['profiles']==42 and not routes['previous_routes_changed']
    checks={}
    for key in ['mother','goemon']:
        report=json.loads((ARM/(key+'-check.json')).read_bytes())
        assert report['retail']['menu_released']
        checks[key]=report
    for name in ('guard','loader-mother','loader-goemon'):
        path=OUT/(name+'-vsim.log')
        assert path.stat().st_mtime>=max(p.stat().st_mtime for p in [mother/'nes_rom_loader.sv',goemon/'nes_rom_spi.sv'])
        result=path.read_text(errors='replace')
        assert '** Fatal' not in result and '** Error' not in result
        checks[name]=next(s[7:] for s in result.splitlines() if s.startswith('# PASS '))
    files={}
    dest.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        name,digest=archive(mode,updates,edition=1459,previous=BASE,root=ARM,dest=dest,
                            instructions=GUIDE,prior_images=41,new_files=['nes-v4c.bi3'])
        with ZipFile(dest/name) as z:
            fw=z.read('sd2snes/firmware.stm')
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
            assert b'/sd2snes/saves/nes/' in fw and b'.slot%lu%c.nsv' in fw
            assert all(len(checks[k]['retail']['commands'])==4 and checks[k][mode]==len(fw) for k in ('mother','goemon'))
            assert not any(n.lower().endswith(('.nes','.nsv','.srm','.mp4')) for n in z.namelist())
            assert sum(n.startswith('sd2snes/nes-') and n.endswith('.bi3') for n in z.namelist())==42
            files[name]=dict(sha256=digest,firmware_sha256=sha(fw),firmware_bytes=len(fw))
    (dest/'SHA256.txt').write_bytes(''.join(v['sha256']+'  '+n+'\n' for n,v in files.items()).encode())
    data=dict(edition=1459,prior=1458,boards=42,hardware_verified=False,images=images,files=files,
              routes=routes,tests=checks)
    out=Path(__file__).resolve().parents[1]/'analysis/nes-cart1459.json'
    out.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    package()
