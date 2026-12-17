# SPDX-License-Identifier: MIT
"""Verify NROM-only image change, final ARM links, and the Galaga comparison."""
from copy import deepcopy
from pathlib import Path
from shutil import copyfile
from unittest.mock import patch
from zipfile import ZipFile
import json
import package_galaga1302 as base
from stage_nes_slots1303 import ROOT,LINK,prior
from test_galaga1302 import GAMES,CARTS,rom,scene
from report_galaga1302 import physical
from check_cart1102 import linked,menu,reload
from package_nes_slots1300 import passed,read,digest,REPO,retail,decode
from package_cart1104 import timing,archives
import image_nes_slots1300 as programmer
from nes_cf68_pair_preflight import encode
from tempfile import TemporaryDirectory
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from pixels_galaga1303 import verify_pixels
from audit_galaga1303 import audit

def stage_check():
    key='galaga'
    parts=fields(key,OUT=ROOT,edition=1303)
    def pixels(p):
        return bytes(int(c,16) for _,_,y,x,c in (s.split() for s in p.read_bytes().splitlines())
                     if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    pic=pixels(ROOT/'galaga-pins.txt')
    assert len(pic)==57344 and pic==pixels(prior.ROOT/'board1126/galaga-pins.txt')
    result={}
    for mode in ('debug','release'):
        def plan(p,hook=None):
            return execute(LINK,mode,key,p,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        hook=inspect_plans({key:pic},rom(key).read_bytes()[16+32768:],explicit_alt=True)
        r=plan(parts,hook)
        assert r['valid'] and r['reconstructed_mismatches']==0 and r['reconstructed_pixels']==57344
        bad=deepcopy(parts)
        obj=next(v for v in parts[2] if not v&(1<<37) and (v>>13)&511<210)
        bad[2]=[obj,obj]
        assert plan(bad)['error']==10
        bad[2]=[(obj&~((7<<46)|(7<<32)))|((i>>3)<<46)|((i&7)<<32) for i in range(9)]
        assert plan(bad)['error']==10
        result[mode]=dict(**r,rejected=['duplicate owner','ninth sprite'])
    return result

def main():
    fit=ROOT/'fit-nr0'
    for f in (ROOT/'nr0').rglob('*'):
        if f.is_file():assert f.read_bytes()==(fit/'inputs'/f.relative_to(ROOT/'nr0')).read_bytes()
    t=timing(fit)
    assert len((fit/'sram.tsv').read_text().splitlines())==1
    raw=(fit/'board.rbf').read_bytes()
    image=encode(raw)
    with TemporaryDirectory(prefix='nr01303-') as tmp, patch.object(programmer,'LINK',LINK):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        # The host fixture has a fixed input filename. The SD filename is nes-nr0.bi3.
        (work/'nes-m4b.bi3').write_bytes(image)
        programmer.check(work)
        proof=read(work/'programmer/result.json')
        assert proof['passed'] and proof['image_sha256']==digest(image) and proof['rbf_sha256']==digest(raw)
    assert decode(image)==(fit/'board.rbf').read_bytes()
    trace=passed('galaga','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',ROOT)
    assert sum('visible pixels=61440' in x for x in trace)==3
    passed('checkpoint','PASS cart SPI 2658 words each way',ROOT)
    passed('replay-1303-galaga','PASS replay normal=224 blank=0 raw=0 clip=0 valid=1',ROOT)
    capture=next(line[2:] for line in (ROOT/'replay-1303-galaga-vsim.log').read_text().splitlines()
                 if line.startswith('# CAPTURE '))
    assert 'owned=1 valid=1 errors=0000000' in capture and 'objects=79' in capture
    obj=passed('obj','PASS fixed OAM replay frames=3600 overflow=0 checked records',ROOT)
    render=stage_check()
    linked(OUT=LINK,GAMES=GAMES,CARTS=CARTS,rom=rom)
    with patch.object(retail,'OUT',LINK):
        retail.long_run()
        retail.reset_exit(direct_gpio=True)
    menu(ROOT,CARTS,settle=True,client_root=ROOT.parent)
    saved=(ROOT/'galaga-gameplay.bin').read_bytes()
    assert len(saved)==21264 and saved!=scene('galaga')
    assert saved==(prior.ROOT/'board1126/galaga-gameplay.bin').read_bytes()
    fw,links,restored={},{},{}
    old=read(REPO/'analysis/nes-window1302.json')
    for mode in ('release','debug'):
        entry=old['archives'][mode]
        path=prior.ROOT/'handoff'/entry['zip']
        assert digest(path.read_bytes())==entry['sha256']
        with ZipFile(path) as z:
            baseline=z.read('sd2snes/firmware.stm')
            entry['files']=json.loads(z.read('manifest.json'))['files']
        data=(LINK/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(data)==len(baseline)<=212992
        changed=[(x,y) for x,y in zip(baseline[512:],data[512:]) if x!=y]
        assert sorted(changed)==([] if mode=='release' else sorted([(50,51)]*5+[(22,23)]*2))
        fw[mode]=digest(data)
        links[mode]=dict(sha256=fw[mode],flash=len(data),payload_changes=len(changed))
        restored[mode]=reload('galaga',mode,saved,OUT=LINK,GAMES=GAMES,CARTS=CARTS,rom=rom)
    game=dict(game='galaga',rom_crc32='0602f982',scene='Stage 1 NMI 985',saved_bytes=len(saved),
              saved_sha256=digest(saved),firmware=fw,reloaded=restored,trace=trace,
              cold_load=True,continued=True,compared_pixels=61440,cpu_fetches=64)
    with patch.object(base,'LINK',LINK):
        spi=base.driver()
    arm=read(ROOT/'linked.json')
    assert arm['after_all_debug']==arm['after_all_release'] and arm['after_all_debug']['frames']==600
    report=dict(edition=1303,baseline=1302,archives={},links=links,gameplay_roundtrips=[game],
                arm=read(LINK/'arm.json'),collector=capture,isolated_oam=obj,stage_plans=render,
                board_sha256=digest(image),rbf_sha256=proof['rbf_sha256'],fit=t,spi_hz=spi,
                hardware_1302=physical(Path.home()/'Downloads',1302,''),
                mesen_20_30=verify_pixels(),arm_cold_20_30=arm,
                model_from_boot=read(ROOT/'model.json'),baseline_boards=audit(),
                scope='Fixed end-of-frame OAM replay. Live NROM stage save and restore. Matched ARM plans with immediate simulated commit, no timing or hardware FPS claim.')
    archives(report,prior.ROOT/'handoff',LINK,old,{'nes-nr0.bi3':image},'nes-slots1303')
    dst=ROOT/'handoff'
    dst.mkdir(exist_ok=True)
    for mode,entry in report['archives'].items():
        prev=old['archives'][mode]['files']
        files=entry.pop('files')
        assert set(files)==set(prev)
        changes={n for n in files if files[n]!=prev[n]}
        assert 'nes-nr0.bi3' in changes and changes<={'firmware.stm','nes-nr0.bi3'}
        assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in files)
        for name,b in report['baseline_boards'].items():
            assert prev['nes-'+name+'.bi3']==b.get(mode+'_board',b['board'])
        entry['changes']=sorted(changes)
        copyfile(LINK/entry['zip'],dst/entry['zip'])
        assert digest((dst/entry['zip']).read_bytes())==entry['sha256']
    copyfile(REPO/'docs/nes-slots1303.ko.md',dst/'README-KO.txt')
    (REPO/'analysis/nes-window1303.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main()
