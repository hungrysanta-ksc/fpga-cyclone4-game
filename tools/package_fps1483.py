# SPDX-License-Identifier: MIT
"""Build paired archives from the last shipped debug and retail sets."""
from arm_fps1483 import OUT,PRIOR
from package_fps1470 import archive,sha,read
from measure_fps1483 import measure
from zipfile import ZipFile
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]

GUIDE="""저장 파일을 백업하고 선택한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Turtle Power Edition (U)에서 슬롯 3을 불러온 뒤 20초간 입력 없이 기다리세요.
바다가 사라지고 검은 화면을 지나 배 위 화면과 조작이 정상으로 돌아오는지 확인하세요.
L+R로 메뉴를 열고 게임으로 복귀한 다음 슬롯 3을 다시 불러와 같은 전환을 확인하세요.
디버그판은 마지막 퀵로드부터 60초 후 자동 종료됩니다. 문제가 생기면 debug1483 로그 4개를 보관하세요."""

def build():
    root=OUT/'fixed'
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    ids=read(root/'selectors.json')
    cross=read(root/'cross.json')
    assert len(ids)==76 and len(set(ids.values()))==42
    assert cross.keys()==ids.keys() and len(set(cross.values()))==1
    check=read(root/'transition.json')
    assert check['debug']==check['release'] and len(check['samples'])==12
    report=dict(edition=1483,physical_1482=measure(),transition=check,shared_inputs=len(cross),images=42,packages={})
    hashes=[]
    for mode in ['debug','release']:
        name=mode+'-checks.json'
        assert read(root/name)==read(PRIOR/'fixed'/name) and read(root/name).keys()==ids.keys()
        for k in ('previous','guards'):
            assert [row[-1]['error'] for row in check[k][mode]]==[5]*(2 if k=='previous' else 3)
        src=PRIOR/'handoff'/f'NES-1482-{mode.upper()}-SD-ROOT.zip'
        n,h=archive(mode,{},edition=1483,previous=PRIOR,root=root,dest=dest,
                    instructions=GUIDE,prior_images=42,debug_only_images=('nes-mn4.bi3','nes-m36.bi3','nes-v47.bi3'))
        with ZipFile(dest/n) as z,ZipFile(src) as old:
            assert all(z.read(k)==old.read(k) for k in z.namelist() if k.startswith('sd2snes/') and k!='sd2snes/firmware.stm')
            assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            fw=z.read('sd2snes/firmware.stm')
            report['packages'][mode]=dict(name=n,base=1482,sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
        hashes.append(h+'  '+n)
        print(n,len(fw),h)
    (dest/'SHA256.txt').write_text('\n'.join(hashes)+'\n')
    (ROOT/'analysis/nes-fps1483.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')

if __name__=='__main__':build()
