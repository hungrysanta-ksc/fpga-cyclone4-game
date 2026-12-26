# SPDX-License-Identifier: MIT
"""Validate the five final boards, then replace only the affected 1407 entries."""
import sys,json
from zipfile import ZipFile, ZIP_DEFLATED
from package_boards1311 import image,sha,decode
from play_fps1408 import OLD,OUT,REPO
from check_fps1408 import GAMES

TREES={'fk':'fk02','b153':'jp02','m5j':'m5j03','m5a':'m5a01','bnd':'band01'}
ARM=OUT/'arm03'
def verify(tree):
    result=image(ARM,OUT/TREES[tree],tree=tree,filename=f'nes-{tree}.bi3',chr_sram=tree in ('b153','fk','m5j'))
    print(tree,result['image_bytes'],result['min_slack_ns'],flush=True)

def package():
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    info={'edition':1408,'baseline':1407,'boards':{},'arm':{},'archives':{}}
    updates={}
    for tree,trial in TREES.items():
        name=f'nes-{tree}.bi3'
        r=OUT/trial
        data=(r/name).read_bytes()
        result=json.loads((r/'verified.json').read_bytes())
        assert sha(data)==result['image_sha256'] and decode(data)==(r/'fit/board.rbf').read_bytes()
        assert result['min_slack_ns']>=0
        info['boards'][tree]=result
        updates[name]=data
    for game,(code,tree,words) in GAMES.items():
        checks=json.loads((ARM/(game+'-check.json')).read_bytes())
        assert checks['retail']['menu_released']
        for mode in ('debug','release'):
            assert f'PASS {mode} {game} {8*words}' in (OUT/'saves03.log').read_text().splitlines()
        info['arm'][game]=dict(board=tree,id=code,words=words,**checks)
    for mode in ('debug','release'):
        name=f'NES-1408-{mode.upper()}-SD-ROOT.zip'
        with ZipFile(OLD/'handoff'/name.replace('1408','1407')) as src:
            files={k[8:]:src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
            assert json.loads(src.read('manifest.json'))['files']=={n:sha(d) for n,d in files.items()}
        assert set(files)&set(updates)=={'nes-bnd.bi3'}
        files.update(updates)
        files['firmware.stm']=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(files['firmware.stm'])==checks[mode]<=212992
        assert len([k for k in files if k.startswith('nes-')])==31
        hashes={n:sha(d) for n,d in files.items()}
        if mode=='debug':base=hashes
        else:assert {k for k in hashes if hashes[k]!=base[k]}=={'firmware.stm','nes-chrram.bi3'}
        note='디버그판은 60초 후 종료합니다. 종료 로그 파일 이름은 debug1408을 포함합니다.' if mode=='debug' else '배포판에는 60초 제한이 없습니다.'
        with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as dest:
            for key,data in files.items():dest.writestr('sd2snes/'+key,data)
            dest.writestr('manifest.json',json.dumps(dict(edition=1408,profile=mode,files=hashes),indent=2))
            dest.writestr('README-KO.txt',('NES 1408 '+mode+'\r\n'+note+'\r\n기존 저장 파일을 백업하고 이 ZIP 안의 sd2snes 폴더를 SD 루트에 덮어쓰세요. 두 판본은 한 번에 하나만 설치하세요.\r\n패미컴 점프 1은 타이틀에서 시작에 커서를 두고 A를 누르세요. 대화와 필드 진입을 확인한 뒤 L+R 메뉴에서 저장과 복원을 확인하세요.\r\n패미컴 점프 2 일본판은 기존 저장이 없을 때 배터리 RAM을 FF로 초기화합니다. 기존 파일을 삭제하지 마세요.\r\n').encode('utf-8-sig'))
        with ZipFile(out/name) as z:
            assert z.testzip() is None and len(z.namelist())==len(files)+2
            for key,data in files.items():assert z.read('sd2snes/'+key)==data
        info['archives'][name]=sha((out/name).read_bytes())
    (out/'SHA256.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in info['archives'].items()))
    (REPO/'analysis/nes-fps1408.json').write_text(json.dumps(info,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1:]:
        for name in sys.argv[1:]:verify(name)
    else:package()
