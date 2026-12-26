# SPDX-License-Identifier: MIT
"""Package 1408 plus four changed board images, preserving the 1407 timing policy."""
from zipfile import ZipFile,ZIP_DEFLATED
import json
from board_fps1409 import OUT,BASE,REPO,TARGETS,TREES
from images_fps1409 import ARM,trial
from package_boards1311 import sha,decode,passed
from check_fps1408 import GAMES
from test_fps1409 import frames
from late_fps1409 import CONTEXT,PPU

def changed(tree):
    source=trial(tree)/tree
    files=[]
    for path in source.rglob('*'):
        if not path.is_file():continue
        rel=path.relative_to(source)
        assert path.read_bytes()==(trial(tree)/'fit/inputs'/rel).read_bytes()
        if path.read_bytes()!=(BASE/TREES[tree]/tree/rel).read_bytes():files.append(rel.as_posix())
    return sorted(files)

def verify():
    prior=json.loads((REPO/'analysis/nes-fps1408.json').read_bytes())
    info=dict(edition=1409,baseline=1408,boards={},arm={},archives={})
    info['routes']=json.loads((OUT/'routes.json').read_bytes())
    assert info['routes']==prior['validation']['routes']
    for name in TARGETS:
        r=json.loads((trial(name)/'verified.json').read_bytes())
        assert r['STA_checks']==57 and r['min_slack_ns']>=0
        data=(trial(name)/f'nes-{name}.bi3').read_bytes()
        assert sha(data)==r['image_sha256'] and decode(data)==(trial(name)/'fit/board.rbf').read_bytes()
        changes=changed(name)
        assert changes=={'fk':['rtl/nes.v'],'b153':['nes_rom_loader.sv','nes_rom_spi.sv']}.get(name,['nes_rom_spi.sv'])
        info['boards'][name]=dict(changed=changes,**r)
    for key,(chip,name,words) in GAMES.items():
        check=json.loads((ARM/(key+'-check.json')).read_bytes())
        assert check['retail']['menu_released']
        for mode in ('debug','release'):
            assert f'PASS {mode} {key} {words*8}' in (OUT/'saves01.log').read_text().splitlines()
            assert check[mode]==(ARM/mode/'link/src/obj-nes-100/firmware.stm').stat().st_size<=212992
        info['arm'][key]=result=dict(board=name,board_id=chip,checkpoint_bytes=words*8,**check)
        if key=='jump':continue
        result['begin']={mode:next(v for v in frames(key,mode) if v[0]==0x60).hex() for mode in ('debug','release')}
        result['spi']=passed(OUT,'spi-'+name,f'{chip:02x} ARM release')
        live=OUT/('live-fk02' if name=='fk' else 'live')
        if name!='fk':
            result['old_release']=passed(OUT,'spi-'+name+'-old','reproduced release BEGIN fault')
        assert 'PASS scene-'+key+'-boot' in (OUT/('final.log' if name=='fk' else 'cold01.log')).read_text().splitlines()
        for f in (live/name).rglob('*'):
            if f.is_file():assert (trial(name)/name/f.relative_to(live/name)).read_bytes()==f.read_bytes()
        passed(live,dict(jp='cocoron',jk='dqk').get(key,key),'reset vector and 256 ROM reads')
    assert 'PASS delay' in (OUT/'late02.log').read_text().splitlines()
    fk=OUT/'live-fk02'
    scene=passed(fk,'chaos3520','SAVE STOP cold LOAD 64 fetches 61440 pixels')
    state=(fk/'chaos3520-gameplay.bin').read_bytes()
    assert len(state)==8*GAMES['chaos'][2]
    for mode in ('debug','release'):
        assert f'PASS {mode} chaos {len(state)}' in (OUT/'town.log').read_text().splitlines()
    info['chaos']=dict(context=f'{CONTEXT:016x}',ppu=f'{PPU:016x}',line=PPU>>55,dot=(PPU>>46)&511,
          address=hex(CONTEXT&0x1ffffff),pending=hex((CONTEXT>>25)&0x3fffff),age=(CONTEXT>>47)&255,
          replay=[passed(OUT,'delay'+str(i),'FK prior='+str(i)) for i in (1,0)],
          scene=scene,town_checkpoint_sha256=sha(state),town_virtual_fat=['debug','release'])
    info['scope']='Release linked ARM SPI replay, debug first packet and selected boundaries, seeded FK town RTL, separate ARM virtual SD and FPGA tests. Console pending.'
    return prior,info

def package():
    prior,info=verify()
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        name=f'NES-1409-{mode.upper()}-SD-ROOT.zip'
        old=name.replace('1409','1408')
        src=BASE/'handoff'/old
        assert sha(src.read_bytes())==prior['archives'][old]
        with ZipFile(src) as z:
            files={n[8:]:z.read(n) for n in z.namelist() if n.startswith('sd2snes/')}
            assert json.loads(z.read('manifest.json'))['files']=={k:sha(d) for k,d in files.items()}
        original=files.copy()
        for tree in TARGETS:
            fn=f'nes-{tree}.bi3'
            files[fn]=(trial(tree)/fn).read_bytes()
        files['firmware.stm']=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        diff={n for n in files if files[n]!=original[n]}
        assert diff=={f'nes-{t}.bi3' for t in TARGETS}|({'firmware.stm'} if mode=='debug' else set())
        assert sum(k.startswith('nes-') and k.endswith('.bi3') for k in files)==31
        assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in files)
        note=('60초 후 자동 종료합니다. 오류가 나면 debug1409 로그 4개를 보관해 주세요.' if mode=='debug'
              else '시간 제한이 없습니다. 기존 1408 배포판과 ARM 파일이 같아도 FPGA 파일 4개를 꼭 교체해야 합니다.')
        with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
            for n,d in files.items():z.writestr('sd2snes/'+n,d)
            z.writestr('manifest.json',json.dumps(dict(edition=1409,profile=mode,files={k:sha(d) for k,d in files.items()}),indent=2))
            z.writestr('README-KO.txt',('NES 1409 '+mode+'\r\n'+note+'\r\n기존 펌웨어와 세이브를 백업한 뒤 이 ZIP 안의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요. 두 판본은 한 번에 하나만 설치하세요. 기존 저장 파일은 삭제하지 마세요.\r\n').encode('utf-8-sig'))
        with ZipFile(out/name) as z:
            assert z.testzip() is None and len(z.namelist())==len(files)+2
            for k,d in files.items():assert z.read('sd2snes/'+k)==d
        info['archives'][name]=sha((out/name).read_bytes())
    (out/'SHA256.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in info['archives'].items()))
    (REPO/'analysis/nes-fps1409.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info['archives'])

if __name__=='__main__':package()
