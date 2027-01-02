# SPDX-License-Identifier: MIT
"""Build paired archives from the last shipped debug and retail sets."""
from arm_fps1482 import OUT,BASE,PRIOR
from package_fps1470 import archive,sha,read
from measure_fps1482 import summarize,ROOT
from zipfile import ZipFile
from shutil import copyfile
from tempfile import TemporaryDirectory
from pathlib import Path
import json

GUIDE="""저장 파일을 백업하고 선택한 판본의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요.
Turtle Power Edition (U)에서 슬롯 3을 불러온 뒤 20초간 입력 없이 기다리세요.
바다가 사라지고 검은 화면을 지나 배 위 화면과 조작이 정상으로 돌아오는지 확인하세요.
L+R로 메뉴를 열고 게임으로 복귀한 다음 슬롯 3을 다시 불러와 같은 전환을 확인하세요.
디버그판은 마지막 퀵로드부터 60초 후 자동 종료됩니다. 문제가 생기면 debug1482 로그 4개를 보관하세요."""

def build():
    root=OUT/'fixed'
    dest=OUT/'handoff'
    dest.mkdir(exist_ok=True)
    ids=read(root/'selectors.json')
    cross=read(root/'cross.json')['profiles']
    assert len(ids)==76 and len(set(ids.values()))==42
    assert cross.keys()==ids.keys() and set(cross.values())=={30}
    check=read(root/'transition.json')
    assert check['debug']==check['release'] and check['samples'][-3:]==[500]*3
    report=dict(edition=1482,physical_1481=summarize(),transition=check,shared_inputs=len(cross),images=42,packages={})
    hashes=[]
    for mode in ['debug','release']:
        prior,number,sub=(PRIOR,1481,'fixed') if mode=='debug' else (BASE,1480,'edge')
        name=mode+'-checks.json'
        assert read(root/name)==read(prior/sub/name) and read(root/name).keys()==ids.keys()
        assert check['previous'][mode][-1]['error']==check['shift_guard'][mode][-1]['error']==5
        # archive() expects consecutive numbers. 1481 shipped debug only.
        # Give it an isolated alias of the exact retail ZIP, never published.
        with TemporaryDirectory(dir=OUT) as tmp:
            src=prior/'handoff'/f'NES-{number}-{mode.upper()}-SD-ROOT.zip'
            adapter=Path(tmp)/'handoff'
            adapter.mkdir()
            copyfile(src,adapter/src.name.replace(str(number),'1481'))
            n,h=archive(mode,{},edition=1482,previous=adapter.parent,root=root,dest=dest,
                        instructions=GUIDE,prior_images=42,debug_only_images=('nes-mn4.bi3','nes-m36.bi3','nes-v47.bi3'))
        with ZipFile(dest/n) as z,ZipFile(src) as old:
            assert all(z.read(k)==old.read(k) for k in z.namelist() if k.startswith('sd2snes/') and k!='sd2snes/firmware.stm')
            assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in z.namelist())
            fw=z.read('sd2snes/firmware.stm')
            report['packages'][mode]=dict(name=n,base=number,sha256=h,firmware_bytes=len(fw),firmware_sha256=sha(fw))
        hashes.append(h+'  '+n)
        print(n,len(fw),h)
    (dest/'SHA256.txt').write_text('\n'.join(hashes)+'\n')
    (ROOT/'analysis/nes-fps1482.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')

if __name__=='__main__':build()
