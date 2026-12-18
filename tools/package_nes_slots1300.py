# SPDX-License-Identifier: MIT
"""Pair the final ARM links with the exact M4B build used for the gameplay test."""
import json
import shutil
from pathlib import Path
from unittest.mock import patch

import check_cart_stage1057 as retail
import report_nes_slots1294 as board
import report_nes_slots1299 as proof
from check_cart1102 import reload
from nes_cf68_pair_preflight import decode
from nes_delta231 import sha
from package_cart1104 import archives, passed, digest
from play_cart1104 import CARTS, GAMES, rom
from report_nes_hybrid1275 import fit_info
from stage_nes_slots1300 import ROOT, FINAL, LINK

REPO = Path(__file__).resolve().parents[1]
MODES = ('debug','release')


def read(path):
    return json.loads(path.read_bytes())


def validate(proof_run=None, link=LINK, final=FINAL):
    fit = ROOT/'fit01'
    inputs = fit/'inputs'
    with patch.object(board,'ROOT',ROOT), patch.object(board,'STRIDE',final/'column'):
        timing = board.timing('fit01')
    assert fit_info(fit/'output_files')['le'] == timing['le']
    assert 'sink-program.hex' in (fit/'output_files/board.map.rpt').read_text(errors='replace')
    image = ROOT/'image'
    info = read(image/'result.json')
    blob = (image/'nes-m4b.bi3').read_bytes()
    assert info['passed'] and digest(blob)==info['image_sha256']
    assert decode(blob)==(image/'board.rbf').read_bytes()
    assert sha(image/'board.rbf')==info['rbf_sha256']
    assert sha(image/'board.sof')==sha(fit/'output_files/board.sof')

    if proof_run is None:
        with patch.object(proof,'ROOT',FINAL), patch.object(proof,'LINK',LINK):
            proof.main(FINAL/'verify.json')
        report = read(FINAL/'verify.json')
        assert report['cases']==read(REPO/'analysis/nes-window1299.json')['cases']
        assert report['cadence_30']['test_candidate']
    else:
        report=proof_run()
    assert report['sink']==sha(inputs/'sink-program.hex')
    results = {key:{k:c['after'][k] for k in ('fps','vblanks','latest','last_ack')}
               for key,c in report['cases'].items()}

    game = ROOT/'gameplay'
    for f in inputs.rglob('*'):
        if f.is_file():
            assert sha(f)==sha(game/'m4b'/f.relative_to(inputs))
    trace = passed('smb3','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',game)
    assert sum('visible pixels=61440' in line for line in trace)==3
    passed('replay-1275-smb3','PASS replay normal=222 blank=0 raw=2 clip=0 valid=1',game)
    state = (game/'smb3-gameplay.bin').read_bytes()
    assert len(state)==21264
    check = read(final/'sense_column/safety01/guards.json')
    fw, reloaded = {}, {}
    for mode in MODES:
        src = link/mode/'link/src'
        binary = (src/'obj-nes-100/firmware.stm').read_bytes()
        fw[mode] = digest(binary)
        assert fw[mode]==report['links'][mode]['sha256']==check[mode]['firmware']['firmware_sha256']
        assert len(binary)<=212992
        reloaded[mode] = reload('smb3',mode,state,OUT=link,GAMES=GAMES,CARTS=CARTS,rom=rom)
    with patch.object(retail,'OUT',link):
        retail.long_run()
        retail.reset_exit(direct_gpio=True)
    trial = dict(game='smb3',rom_crc32='5a04eed7',scene='1-1 NMI 1440',saved_bytes=len(state),
                 saved_sha256=digest(state),firmware=fw,reloaded=reloaded,trace=trace,
                 cold_load=True,continued=True,compared_pixels=61440,cpu_fetches=64)
    result=dict(baseline=1160,archives={},timing=timing,
                     programmer=info,receiver_sha256=report['sink'],links=report['links'],
                     scope=report['scope'],replay=results,
                     safety=report['safety'],release_timer_reset=True,gameplay_roundtrips=[trial])
    if proof_run is None:
        result.update(edition=1300,comparison=1299,same_cases_as_1299=True)
    return blob,result


def package():
    export(*validate(),ROOT,LINK)


def export(blob,report,root,link):
    edition=report['edition']
    prior = read(REPO/'analysis/nes-cart1160.json')
    archives(report,root.parent/'nes-cart1160',link,prior,{'nes-m4b.bi3':blob},f'nes-slots{edition}')
    handoff = root/'handoff'
    handoff.mkdir(exist_ok=True)
    for mode,entry in report['archives'].items():
        old = prior['archives'][mode]['files']
        files = entry['files']
        assert files.keys()==old.keys()
        assert {n for n in files if files[n]!=old[n]}=={'nes-m4b.bi3','firmware.stm'}
        assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in files)
        assert entry['files']['firmware.stm']==report['links'][mode]['sha256']
        path = handoff/entry['zip']
        shutil.copyfile(link/path.name,path)
        assert sha(path)==entry['sha256']
        entry['files_changed']={f:files[f] for f in ('nes-m4b.bi3','firmware.stm')}
        del entry['files']
    shutil.copyfile(REPO/f'docs/nes-slots{edition}.ko.md',handoff/'README-KO.txt')
    (REPO/f'analysis/nes-window{edition}.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    package()
