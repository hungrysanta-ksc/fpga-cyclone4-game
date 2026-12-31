# SPDX-License-Identifier: MIT
"""Ship only the three passing pilots. Bind image, firmware and validation."""
from review_cart1468 import *
from arm_review1468 import CHIPS,table
from image_cart1413 import check_sram
from package_boards1311 import encode
from package_fps1427 import archive
from pins_review1468 import compare
from pathlib import Path
import re

GUIDE="""1467로 돌아갈 수 있도록 원본과 세이브를 백업하세요. 한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
먼저 파이널 판타지 II 한글판과 드래곤 퀘스트 III 한글판의 대화와 전투를 확인하세요.
캡틴 츠바사 II KURO7의 전환, 마다라의 마을과 대화, 닌자 거북이 2 한글판 2스테이지의 화면을 확인하세요.
메뉴와 배경이 겹치거나 글자가 사라지는지 보고 각 게임에서 빈 슬롯에 퀵세이브 후 로드하세요.
기믹은 기존 이미지입니다. 문제가 생기면 1467의 sd2snes 폴더 전체를 복원하세요."""

def build():
    def load(f):return json.loads((OUT/f).read_text())
    rows=load('review.json')
    groups=load('pairs.json')
    assert len(groups)==10 and sorted(sum(groups,[]))==sorted(KEYS)
    log=(OUT/'pairs-vsim.log').read_text(errors='replace')
    assert '# PASS 10 variants 256 single pixels 190 blank 2 raw plus fault/release' in log
    result=dict(edition=1468,physical=False,pairs=groups,boards={},pilots={},files={})
    for k,row in rows.items():
        b=OUT/k/'board'
        for n,h in row['inputs'].items():assert sha((b/n).read_bytes())==h
        result['boards'][k]=[row['source'],row['prior']['LAB'],row['prior']['min_slack_ns']]
    selected={'mxr','v26','v47'}
    root=OUT/'trial'
    release=load('all/release-checks.json')
    assert len(release)==76 and set(release)==set(load('all/selectors.json'))
    assert len({tuple(x) for x in release.values()})==1
    gates=load('trial/selectors.json')
    assert gates=={str(i):k for i,k in table(root/'release/link/src').items() if k in selected|set(CHIPS)}
    assert len(gates)==20
    for mode in ['debug','release']:
        assert load('trial/'+mode+'-checks.json')=={i:release[i] for i in gates}
    result['selectors']=gates
    result['all_profiles']=len(release)
    result['replay_hashes']=next(iter(release.values()))
    for k in ['sxu','m5u',*selected]:
        assert load('trial/'+k+'-check.json')['retail']['menu_released']
    assert (OUT/'routes.log').read_text().count('PASS state ')==2
    images={}
    for k in PILOTS:
        fit=OUT/k/'fit'
        def inv(p):return {f.relative_to(p):sha(f.read_bytes()) for f in p.rglob('*') if f.is_file()}
        assert inv(fit/'inputs')==inv(OUT/k/'board')
        pins=compare(k)
        assert pins['pixels']==result['replay_hashes'][0]
        if k not in selected:
            sta=(fit/'board.sta.summary').read_text()
            slacks=[float(s) for s in re.findall(r'Slack\s*:\s*([-.\d]+)',sta)]
            assert len(slacks)==57 and min(slacks)<0 and 'Successful' in (fit/'board.fit.summary').read_text()
            result['pilots'][k]=dict(shipped=False,min_slack_ns=min(slacks),pins=pins)
            continue
        t=timing(fit)
        assert t['STA_checks']==57 and t['min_slack_ns']>=0
        check_sram('mxr' if k=='mxr' else 'v26',fit,t)
        raw=(fit/'board.rbf').read_bytes()
        data=encode(raw)
        assert decode(data)==raw
        images['nes-'+k+'.bi3']=data
        result['pilots'][k]=dict(shipped=True,image_sha256=sha(data),pins=pins,**t)
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    for mode in ['debug','release']:
        name,h=archive(mode,images,edition=1468,previous=BASE,root=root,dest=dest,
                       instructions=GUIDE,prior_images=42)
        with ZipFile(dest/name) as z:
            assert z.testzip() is None
            assert not any(f.endswith(('.nes','.nsv','.srm')) for f in z.namelist())
            assert sha(z.read('sd2snes/nes-gim.bi3'))==rows['gim']['old_image']
            result['files'][name]=dict(sha256=h,firmware_bytes=len(z.read('sd2snes/firmware.stm')))
    (dest/'SHA256.txt').write_text(''.join(v['sha256']+'  '+n+'\n' for n,v in result['files'].items()))
    Path('analysis/nes-cart1468.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')
if __name__=='__main__':build()
