# SPDX-License-Identifier: MIT
"""Check the matching fit inputs and preserve unrelated SD contents."""
from prepare_cart1466 import OUT,BASE
from package_boards1311 import timing,sha,encode,decode
from package_fps1427 import archive
from image_cart1413 import check_sram
from pathlib import Path
from zipfile import ZipFile
from guard_cart1466 import guard
import json

GUIDE="""저장을 백업하고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
1466은 ARM과 보드 이미지를 함께 교체해야 합니다. 이전 판과 섞지 마세요.
전투 진입에 점멸이 있습니다. 빛에 민감하면 진입 시험은 건너뛰세요.
구판 f0bb7202 슬롯 1에서 A를 반복해 여러 번 피격될 때 창이나 배경이 겹치는지 확인하세요.
v0.91 치트판 9d406e3a 슬롯 1에서 기령 공격 메시지와 아군의 흔들림을 확인하세요.
같은 판 슬롯 2에서 적장 대사를 확인한 뒤 A로 넘겨 전리품 창과 글자를 확인하세요.
문제가 남으면 판본, 슬롯과 디버그 로그를 함께 알려주세요."""
def build():
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    report=dict(edition=1466,baseline=1465,physical_tested=False,boards={},scenes={},files={})
    images={}
    for k,v in [('cool','fit4'),('m5u','fit')]:
        fit=OUT/k/v
        info=timing(fit)
        assert info['STA_checks']==57 and info['min_slack_ns']>=0
        check_sram('active',fit,info)
        def inventory(p):return {f.relative_to(p).as_posix():sha(f.read_bytes()) for f in p.rglob('*') if f.is_file()}
        src=inventory(OUT/k/'board')
        assert src==inventory(fit/'inputs')
        before=inventory(BASE/k/('board' if k=='cool' else 'compact'))
        info['new_inputs']={n:h for n,h in src.items() if before.get(n)!=h}
        raw=(fit/'board.rbf').read_bytes()
        image=encode(raw)
        assert decode(image)==raw
        images['nes-'+k+'.bi3']=image
        info['image_sha256']=sha(image)
        report['boards'][k]=info
        assert json.loads((OUT/'trial'/(k+'-check.json')).read_text())['retail']['menu_released']
    report['arm']=json.loads((OUT/'arm.json').read_text())
    assert report['arm']['live_min']>=1024
    assert 'PASS 255 masks, STOP and empty' in (OUT/'mask1466-vsim.log').read_text(errors='replace')
    for k in ('old','attack','end'):
        report['scenes'][k]=json.loads((OUT/(k+'-compare.json')).read_text())
    for mode in ('debug','release'):
        guard(mode)
        name,h=archive(mode,images,edition=1466,previous=BASE,root=OUT/'trial',dest=dest,
                       instructions=GUIDE,prior_images=42,reuse_release_firmware=False)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            assert not any(f.endswith(('.nes','.nsv','.srm')) for f in z.namelist())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')))
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    Path('analysis/nes-cart1466.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':build()
