# SPDX-License-Identifier: MIT
"""Check the matching fit inputs and preserve unrelated SD contents."""
from prepare_cart1467 import OUT,BASE,inputs,sources,audit,CHIPS
from rtl_cart1467 import compare
from package_boards1311 import timing,sha,encode,decode
from package_fps1427 import archive
from image_cart1413 import check_sram
from pathlib import Path
from zipfile import ZipFile
import json

GUIDE="""1467은 ARM과 보드 이미지를 함께 교체해야 합니다. 저장을 백업하고 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
천지를 먹다 II v0.91 치트판 9d406e3a 슬롯 2에서 A로 적장 대사를 넘기고 왼쪽 작은 창의 세로 테두리와 수치, 오른쪽 전리품 메시지를 확인하세요.
슬롯 1의 기령 공격과 구판 f0bb7202 슬롯 1의 피격도 확인하세요.
다른 보드는 마더 한글판, 파판 III v1.21과 v1.25, 드래곤 퀘스트 I 한글판, 여신전생 II, 라그랑주 포인트, 파이널 판타지 I & II 합본의 창과 이동을 확인하세요.
전투 진입에 점멸이 있습니다. 빛에 민감하면 진입 시험은 건너뛰세요."""
def build():
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    report=dict(edition=1467,baseline=1466,physical_tested=False,boards={},scenes={},files={})
    images={}
    report['audit']={k:v['status'] for k,v in audit().items()}
    prior=sources()
    for k,status in report['audit'].items():
        if status!='candidate':continue
        compare(k)
        def log(name):return (OUT/(name+'-vsim.log')).read_text(errors='replace')
        assert 'valid=1 errors=0000000 patcherr=00 rows=224' in log('replay-1338-'+k)
        if k!='sxu':assert log(k).count('# PASS blank')==5
        if k in ('m5f','chrram','chrram-debug'):assert log('gray-'+k).count('# PASS stride=')==10
        fit=OUT/k/'fit'
        info=timing(fit)
        assert info['STA_checks']==57 and info['min_slack_ns']>=0
        check_sram('active' if len((fit/'sram.tsv').read_text().splitlines())>1 else 'mxr',fit,info)
        def inventory(p):return {f.relative_to(p).as_posix():sha(f.read_bytes()) for f in p.rglob('*') if f.is_file()}
        src=inventory(OUT/k/'board')
        assert src==inventory(fit/'inputs')
        before=inventory(inputs(k,prior[k]))
        info['new_inputs']={n:h for n,h in src.items() if before.get(n)!=h}
        raw=(fit/'board.rbf').read_bytes()
        image=encode(raw)
        assert decode(image)==raw
        assert set(info['new_inputs'])=={'nes_native_raster181.sv'} and src.keys()==before.keys()
        images[k]=image
        info['image_sha256']=sha(image)
        report['boards'][k]=info
    for k in CHIPS:
        assert json.loads((OUT/'trial'/(k+'-check.json')).read_text())['retail']['menu_released']
    report['arm']=json.loads((OUT/'arm.json').read_text())
    assert report['arm']['live_min']>=1024
    report['battle']=json.loads((OUT/'battle.json').read_text())
    assert set(report['battle']['ports'])==set(CHIPS)
    assert all(v[4:]==[[9,10]]*3 for v in report['battle']['ports'].values())
    for base,poses in [(BASE,[560]),(OUT,[144,204,416,462,560])]:
        for n in poses:
            d=json.loads((OUT/'screens'/base.name/str(n)/'result.json').read_text())
            assert d['border_x']==([] if n<416 else [9,10] if base==OUT else [1,2])
            report['scenes'][base.name+'-'+str(n)]=d
    for mode in ('debug','release'):
        updates={'nes-'+k+'.bi3':images['chrram-debug' if mode=='debug' and k=='chrram' else k]
                 for k in images if k!='chrram-debug'}
        assert len(updates)==7
        name,h=archive(mode,updates,edition=1467,previous=BASE,root=OUT/'trial',dest=dest,
                       instructions=GUIDE,prior_images=42,reuse_release_firmware=False)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            assert not any(f.endswith(('.nes','.nsv','.srm')) for f in z.namelist())
            report['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')))
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in report['files'].items()))
    Path('analysis/nes-cart1467.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
if __name__=='__main__':build()
