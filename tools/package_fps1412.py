# SPDX-License-Identifier: MIT
"""Keep every 1411 FPGA image and change only the ARM firmware."""
from zipfile import ZipFile, ZIP_DEFLATED
from package_boards1311 import sha
from play_fps1410 import REPO
from check_fps1412 import ARM,LAST,OUT,json
from results_fps1412 import verify

def package():
    prior,info=verify()
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        name=f'NES-1412-{mode.upper()}-SD-ROOT.zip'
        old=name.replace('1412','1411')
        src=LAST/'handoff'/old
        assert sha(src.read_bytes())==prior['archives'][old]
        with ZipFile(src) as z:
            files={n[8:]:z.read(n) for n in z.namelist() if n.startswith('sd2snes/')}
            assert json.loads(z.read('manifest.json'))['files']=={k:sha(d) for k,d in files.items()}
        assert all('restore' not in n.lower() for n in files)
        original=files.copy()
        files['firmware.stm']=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        diff={n for n in files if files[n]!=original[n]}
        assert diff=={'firmware.stm'}
        assert sum(k.startswith('nes-') and k.endswith('.bi3') for k in files)==31
        assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in files)
        note=('60초 후 자동 종료합니다. 캡틴 츠바사 2 한글판(KURO7)을 무입력으로 실행하고 회차별 debug1412 로그 4개를 보관하세요.' if mode=='debug'
              else '시간 제한과 자동 로그가 없습니다. L+R 메뉴의 EXIT TO MENU로 종료하세요.')
        with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
            for n,d in files.items():z.writestr('sd2snes/'+n,d)
            z.writestr('manifest.json',json.dumps(dict(edition=1412,profile=mode,files={k:sha(d) for k,d in files.items()}),indent=2))
            z.writestr('README-KO.txt',('NES 1412 '+mode+'\r\n'+note+'\r\n기존 펌웨어와 세이브를 백업한 뒤 이 ZIP 안의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요. 두 판본은 한 번에 하나만 설치하세요. 기존 저장 파일은 삭제하지 마세요.\r\n').encode('utf-8-sig'))
        with ZipFile(out/name) as z:
            assert z.testzip() is None and len(z.namelist())==len(files)+2
            for k,d in files.items():assert z.read('sd2snes/'+k)==d
        info['archives'][name]=sha((out/name).read_bytes())
    (out/'SHA256.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in info['archives'].items()))
    (REPO/'analysis/nes-fps1412.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info['archives'])

if __name__=='__main__':package()
