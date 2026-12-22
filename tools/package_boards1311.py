# SPDX-License-Identifier: MIT
"""Gate and package a 65-image pair. No legacy files are deleted from SD."""
import hashlib
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import image_nes_slots1300 as pgm
from check_boards1311 import save_pair
from check_cart1102 import menu
from compare_cart120 import render
from nes_cf68_pair_preflight import encode, decode
from package_nes_kirby1027 import timing
from play_cart1144 import CARTS, GAMES, rom
from prepare_boards1311 import BASE, OUT, PLAN, PROBES, REPO


def sha(data):
    return hashlib.sha256(data).hexdigest()


def image(arm, final, *, tree='fcgu', filename='nes-f16.bi3', chr_sram=False):
    fit=final/'fit'
    result=timing(fit)
    if chr_sram:
        import csv
        with (fit/'sram.tsv').open() as f:
            rows=list(csv.DictReader(f,delimiter='\t'))
        corners={r['corner'] for r in rows}
        assert corners==set(result['io']) and len(corners)==3
        for corner in corners:
            assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
        result['sram_pin_paths']=len(rows)
    else:
        assert len((fit/'sram.tsv').read_text().splitlines())==1
    for f in (final/tree).rglob('*'):
        if f.is_file():
            assert f.read_bytes()==(fit/'inputs'/f.relative_to(final/tree)).read_bytes()
    raw=(fit/'board.rbf').read_bytes()
    data=encode(raw)
    assert decode(data)==raw and len(data)<=1048576
    with TemporaryDirectory(prefix='fcg1311-') as temp, patch.object(pgm,'LINK',arm), patch.object(sys,'argv',[]):
        work=Path(temp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(data)  # fixed host fixture name
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_bytes())
        assert proof['passed'] and proof['rbf_sha256']==sha(raw) and proof['image_sha256']==sha(data)
    result.update(rbf_sha256=sha(raw),image_sha256=sha(data),image_bytes=len(data),
                  programmer='linked source FatFS and RLE, simulated GPIO')
    (final/filename).write_bytes(data)
    (final/'verified.json').write_text(json.dumps(result,indent=2))
    return result


def passed(root, log, token):
    text=(root/(log+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in text and '** Fatal' not in text
    return next(s[2:] for s in text.splitlines() if s.startswith('# PASS '+token))


def verify(arm, final):
    # The full gameplay suite uses the same core and ROM service. Only
    # the receiving SPI controller and CDC constraint changed after it.
    changed=sorted(str(f.relative_to(arm/'fcgu')) for f in (arm/'fcgu').rglob('*')
                   if f.is_file() and f.read_bytes()!=(final/'fcgu'/f.relative_to(arm/'fcgu')).read_bytes())
    if arm==final:
        assert not changed
    else:
        assert changed==['board.sdc','nes_rom_spi.sv'],changed
    report=dict(edition=1311,baseline=1310,core_trial=arm.name,final_trial=final.name,
                changes_after_gameplay=changed,arm=json.loads((arm/'checks.json').read_bytes()),
                fit=json.loads((final/'verified.json').read_bytes()),games={})
    assert timing(final/'fit')['min_slack_ns']==report['fit']['min_slack_ns']
    prior=json.loads((REPO/'analysis/nes-cart1144.json').read_bytes())
    for game,(name,crc) in GAMES.items():
        key=game+'16'
        raw=rom(game).read_bytes()
        board,p,c,_=CARTS[name]
        assert report['arm'][name+'_faults']['bound']['held_reset']
        assert len((OUT/'captures'/(game+'.stats')).read_bytes().splitlines())==7212
        game_state=(arm/(key+'-gameplay.bin')).read_bytes()
        save_pair(arm,board,raw,False,game_state)
        (arm/'following').mkdir(exist_ok=True)
        shutil.copyfile(OUT/'captures/following'/(key+'.png'),arm/'following'/(key+'.png'))
        now=render(arm,key,1311,arm,CARTS,GAMES[game],raw[16+(1<<p):])
        assert now['status']=='match' and now['reference_diff']==0
        assert now['pin_sha256']==prior['display'][key]['pin_sha256']
        report['games'][name]=dict(
            crc32=f'{crc:08x}',scene=key,reference_frames=7212,display=now,
            save_sha256=sha(game_state),save_bytes=len(game_state),
            loader=passed(final,'loader-'+name,f'fcgu {(1<<p)+(1<<c):08x}'),
            registers=passed(final,'registers-'+name,'Bandai'),
            restore=passed(arm,key,'SAVE STOP cold LOAD'),spi=passed(arm,name+'-checkpoint','cart SPI'))
    report['menu']={k:next(line for line in (arm/f'menu-{k}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    return report


def package_pair(arm,final,report,*,work,source,archives,retired,target,filename,expected_count,firmware_only=False,unchanged_firmware=()):
    edition=report['edition']
    assert filename in target and not retired.intersection(target)
    out=work/'handoff'
    out.mkdir(exist_ok=True)
    blob=(final/filename).read_bytes()
    assert sha(blob)==report['fit']['image_sha256']
    assert decode(blob)==(final/'fit/board.rbf').read_bytes()
    guide=(REPO/f'docs/nes-boards{edition}.ko.md').read_bytes()
    report['archives']={}
    for mode,info in archives.items():
        base=source/'handoff'/info['zip']
        assert sha(base.read_bytes())==info['sha256']
        with ZipFile(base) as z:
            prior=json.loads(z.read('manifest.json'))['files']
            files={k:z.read('sd2snes/'+k) for k in prior}
            assert {k:sha(v) for k,v in files.items()}==prior
        for k in retired:
            del files[k]
        fw=(arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        if 'sha256' in report['arm'][mode]:
            assert sha(fw)==report['arm'][mode]['sha256']
        assert len(fw)==report['arm'][mode]['flash']<=212992
        files.update({'firmware.stm':fw,filename:blob})
        assert {k for k in files if k.startswith('nes-') and k.endswith('.bi3')}==target
        assert not any(k.encode() in fw for k in retired)
        assert len(target)==len(set(sha(files[k]) for k in target))==expected_count
        hashes={k:sha(v) for k,v in files.items()}
        expected_changes={'firmware.stm'} if firmware_only else {'firmware.stm',filename}
        if mode in unchanged_firmware:
            assert not firmware_only
            expected_changes={filename}
        assert {k for k in hashes if hashes[k]!=prior.get(k)}==expected_changes
        # Clean and overlay trees resolve the same current entries.
        for tree in (hashes,prior|hashes):
            assert all(tree.get(n)==hashes[n] for n in target)
        path=out/info['zip'].replace(str(report['baseline']),str(edition))
        with ZipFile(path,'w',compression=ZIP_DEFLATED) as z:
            for k,v in files.items():
                assert '/' not in k and k.endswith(('.bin','.bi3','.stm'))
                z.writestr('sd2snes/'+k,v)
            z.writestr('README-KO.txt',guide)
            z.writestr('manifest.json',json.dumps(dict(edition=edition,profile=mode,files=hashes),indent=2)+'\n')
        with ZipFile(path) as z:
            assert z.testzip() is None and z.read('README-KO.txt')==guide
            assert {k:sha(z.read('sd2snes/'+k)) for k in files}==json.loads(z.read('manifest.json'))['files']
        total=sum(len(files[k]) for k in target)
        report['archives'][mode]=dict(zip=path.name,sha256=sha(path.read_bytes()),flash_sha256=sha(fw),
                                      images=len(target),image_bytes=total,saved_bytes=info['image_bytes']-total)
    (out/'README-KO.txt').write_bytes(guide)


def packs(arm,final,report):
    retired={'nes-'+n+'.bi3' for n in ('unv','uorom','fcg','fcgx')}
    target={'nes-'+n+'.bi3' for n in PLAN['routes']}-retired|{'nes-f16.bi3'}
    package_pair(arm,final,report,work=OUT,source=PROBES/'nes-window1310',archives=PLAN['archives'],
                 retired=retired,target=target,filename='nes-f16.bi3',expected_count=65)
    report['scope']='120 s Mesen reference per game. One post-start NMI/ROM in Questa plus linked ARM pixel replay. SD tree checks in memory, linked FatFS using virtual disk. No physical FPS or board test.'
    (REPO/'analysis/nes-boards1311.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(report['archives'])


def audit(arm):
    from check_nes_retail_return1054 import run
    path=REPO/'analysis/nes-boards1311.json'
    report=json.loads(path.read_bytes())
    retired={'nes-fcg.bi3','nes-fcgx.bi3','nes-unv.bi3','nes-uorom.bi3'}
    for mode in ('debug','release'):
        entry=report['archives'][mode]
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            hashes=json.loads(z.read('manifest.json'))['files']
            assert len(z.namelist())==len(hashes)+2 and not retired.intersection(hashes)
            assert sum(k.startswith('nes-') and k.endswith('.bi3') for k in hashes)==65
            assert all(sha(z.read('sd2snes/'+k))==v for k,v in hashes.items())
            assert hashes['firmware.stm']==sha((arm/mode/'link/src/obj-nes-100/firmware.stm').read_bytes())
            assert hashes['nes-f16.bi3']==report['fit']['image_sha256']
    # run() executes the release ELF, with mocked SD configuration and SPI.
    for game in (*GAMES,'ux'):
        if game=='ux':
            raw=b'NES\x1a'+bytes((8,0,33))+bytes(9)+bytes(131072)
            board,image=0xa4,'nes-unh.bi3'
        else:
            raw=rom(game).read_bytes()
            board,image=CARTS[GAMES[game][0]][0],'nes-f16.bi3'
        kwargs=dict(raw=raw,image='/sd2snes/'+image,fcg_v1=game!='ux')
        for tree in (set(hashes),set(hashes)|retired):
            assert run(board,arm,1,installed=tree,**kwargs)['menu_released']
        missing=(set(hashes)|retired)-{image}
        assert run(board,arm,1,installed=missing,**kwargs)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=3,
                                release_mock_overlay=3,missing_rejected_before_start=3)
    path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(report['installation'])


if __name__=='__main__':
    # Default to the recorded trials. A clean rerun uses a single new trial
    # with the final board sources for gameplay, loader and static timing.
    arm,final=OUT/'pilot02',OUT/'pilot03'
    if len(sys.argv)>2:
        arm=final=OUT/sys.argv[2]
    if sys.argv[1]=='image':
        image(arm,final)
    elif sys.argv[1]=='menu':
        menu(arm,['fcgu'],settle=True,client_root=PROBES)
    elif sys.argv[1]=='package':
        packs(arm,final,verify(arm,final))
    if sys.argv[1] in ('package','audit'):
        audit(arm)
