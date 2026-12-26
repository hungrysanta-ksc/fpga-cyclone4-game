# SPDX-License-Identifier: MIT
"""Only the linked ARM and the two CHR-RAM image files change from 1409."""
from zipfile import ZipFile,ZIP_DEFLATED
from check_fps1410 import OUT,BASE,ARM,GAMES,TARGETS,trial,slot,json
from play_fps1410 import REPO,D,CARTS
from package_boards1311 import sha,decode
from decode_cart1155 import decode as decode_trace

def hardware():
    data={k:(D/f'nes-{k}-debug1409.{fmt}').read_bytes() for k,fmt in [('game-last','txt'),('progress','txt'),('stop','bin'),('frame','bin')]}
    last=dict(v.split('=') for v in data['game-last'].decode().split())
    assert last['id']=='bc' and int(last['crc'],16)==CARTS['adv']
    assert [int(last[k]) for k in ('start','rom','frames','err','rt','rx','stop','base')]==[1,0,0,4,4,2,1,1]
    assert len(data['stop'])==328 and data['stop'][20]==4 and data['stop'][33]==1 and data['stop'][41]==0
    assert b'MENU_PREPARED' in data['progress']
    d=decode_trace(data['frame'],board=0xbc)
    assert d['runtime']['receiver_error']==2 and not d['frames']
    counts={k:d['transfers'][k]['bytes'] for k in ('D0','D1','D2','E1')}
    assert list(counts.values())==[8,255,0,0]
    return dict(summary=last,bytes=counts,runtime=d['runtime'],sha256={k:sha(v) for k,v in data.items()})

def verify():
    prior=json.loads((REPO/'analysis/nes-fps1409.json').read_bytes())
    info=dict(edition=1410,baseline=1409,hardware1409=hardware(),boards={},arm={},archives={},scenes={})
    info['routes']=json.loads((OUT/'routes.json').read_bytes())
    assert info['routes']==prior['routes']
    for name in TARGETS:
        root=trial(name)
        r=json.loads((root/'verified.json').read_bytes())
        assert r['STA_checks']==57 and r['min_slack_ns']>=0
        data=(root/f'nes-{name}.bi3').read_bytes()
        assert sha(data)==r['image_sha256'] and decode(data)==(root/'fit/board.rbf').read_bytes()
        changes=[]
        for p in (root/name).rglob('*'):
            if p.is_file():
                key=p.relative_to(root/name)
                assert p.read_bytes()==(root/'fit/inputs'/key).read_bytes()
                if p.read_bytes()!=(BASE/root.name/name/key).read_bytes():changes.append(key.as_posix())
        assert sorted(changes)==['nes_native_raster181.sv','sink-program.hex']
        info['boards'][name]=dict(changed=sorted(changes),**r)
    assert all('PASS menu '+s in (OUT/'menu.log').read_text().splitlines() for s in ('m5j b153','m5a'))
    info['slots']={}
    for key,(chip,name,words) in GAMES.items():
        check=json.loads((ARM/(key+'-check.json')).read_bytes())
        assert check['retail']['menu_released']
        for mode in ('debug','release'):
            assert check[mode]==(ARM/mode/'link/src/obj-nes-100/firmware.stm').stat().st_size<=212992
            trace=key+'-'+mode+'.spi'
            assert (ARM/trace).read_bytes()==(BASE/'arm01'/trace).read_bytes()
            lines=(OUT/'saves.log').read_text().splitlines()
            if key in ('adv','chaos'):
                assert f'PASS {mode} {key} {8*words}' in lines
            else:
                for k in (('jka','jkb') if key=='jk' else (key+'a',)):
                    assert f'PASS existing {mode} {k} {8*words}' in lines
                    info['slots'][k]=sha(slot(k))
        info['arm'][key]=dict(board=name,board_id=chip,checkpoint_bytes=words*8,**check)
    for k in ['jk130','jp260','adv1860']:
        live=OUT/k/'live'
        r=json.loads((live/'result.json').read_bytes())
        assert r['reference_pixels']==57344 and r['status']=='match'
        assert all(p['valid'] and not p['reconstructed_mismatches'] for p in r['plans'].values())
        assert len(r['ack']['debug'])==3 and r['ack']['debug']==r['ack']['release']
        if k=='adv1860':
            assert r['first_debug']==r['first_release']==[[0,2],[1,0],[0,2],[0,2]]
        else:
            assert 'patcherr=08' in r['old_capture'] and 'raw=0' in r['capture']
        tree=GAMES[k.rstrip('0123456789')][1]
        for p in (live/tree).rglob('*'):
            if p.is_file():assert (trial(tree)/tree/p.relative_to(live/tree)).read_bytes()==p.read_bytes()
        info['scenes'][k]=r
    info['scope']='NMI snapshots from slot replay or reference, production RTL capture, repacketized ARM input, separate 65816 replay with tile fixture. No physical console timing.'
    return prior,info

def package():
    prior,info=verify()
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    for mode in ('debug','release'):
        name=f'NES-1410-{mode.upper()}-SD-ROOT.zip'
        old=name.replace('1410','1409')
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
        assert diff=={f'nes-{t}.bi3' for t in TARGETS}|{'firmware.stm'}
        assert sum(k.startswith('nes-') and k.endswith('.bi3') for k in files)==31
        assert not any(k.lower().endswith(('.nes','.nsv','.srm')) for k in files)
        note=('60초 후 자동 종료합니다. 오류가 나면 debug1410 로그 4개를 보관해 주세요.' if mode=='debug'
              else '시간 제한이 없습니다. ARM 펌웨어와 패미컴 점프 2의 FPGA 파일 두 개를 함께 교체하세요.')
        with ZipFile(out/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
            for n,d in files.items():z.writestr('sd2snes/'+n,d)
            z.writestr('manifest.json',json.dumps(dict(edition=1410,profile=mode,files={k:sha(d) for k,d in files.items()}),indent=2))
            z.writestr('README-KO.txt',('NES 1410 '+mode+'\r\n'+note+'\r\n기존 펌웨어와 세이브를 백업한 뒤 이 ZIP 안의 sd2snes 폴더 전체를 SD 루트에 덮어쓰세요. 두 판본은 한 번에 하나만 설치하세요. 기존 저장 파일은 삭제하지 마세요.\r\n').encode('utf-8-sig'))
        with ZipFile(out/name) as z:
            assert z.testzip() is None and len(z.namelist())==len(files)+2
            for k,d in files.items():assert z.read('sd2snes/'+k)==d
        info['archives'][name]=sha((out/name).read_bytes())
    (out/'SHA256.txt').write_text(''.join(f'{digest}  {name}\n' for name,digest in info['archives'].items()))
    (REPO/'analysis/nes-fps1410.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info['archives'])

if __name__=='__main__':package()
