# SPDX-License-Identifier: MIT
"""Join test evidence only after both SD images and all five cold restores pass."""
from hashlib import sha256
import json
import re
from zipfile import ZipFile
from package_fps1408 import ARM, TREES, GAMES, OUT, REPO

SCENES = {
    'jump': ('third/jump440', 'boot3/jump'),
    'jp': ('replayjp2/cocoron', 'boot2/cocoron'),
    'jk': ('playall/dqk', 'boot/dqk'),
    'chaos': ('playall/chaos1860', 'boot/chaos'),
    'adv': ('playall/adv1860', 'boot/adv'),
}

def text(name):
    return (OUT/name).read_text(errors='replace')

def digest(data):
    return sha256(data).hexdigest()

def scene(game,info):
    key,boot = SCENES[game]
    chip,tree,words = GAMES[game]
    assert info['arm'][game]['id']==chip
    for case in (key,boot):
        used = (OUT/case).parent/tree
        source = OUT/TREES[tree]/tree
        for f in source.rglob('*'):
            if f.suffix.lower() in {'.sv','.v','.vhd','.svh','.vh'}:
                assert (used/f.relative_to(source)).read_bytes()==f.read_bytes(), (case,f.name)
    assert '# PASS reset vector and 256 ROM reads' in text(boot+'-vsim.log')
    log = text(key+'-vsim.log')
    assert f'# SAVE gameplay words={words}' in log
    assert '# PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in log and '# Errors: 0,' in log
    colors = re.findall(r'Game restored=(\d) visible pixels=61440 distinct_colors=(\d+)',log)
    assert [c[0] for c in colors]==['0','0','1'] and int(colors[1][1])>1 and colors[1][1]==colors[2][1]
    blob = (OUT/(key+'-gameplay.bin')).read_bytes()
    assert len(blob)==words*8
    saved = text({'jump':'gameplay2.log','jp':'gameplay2.log','jk':'gameplay3.log',
                  'chaos':'gameplay-chaos.log','adv':'gameplay-adv.log'}[game]).splitlines()
    for mode in ('debug','release'):
        assert f'PASS {mode} {game} {len(blob)}' in text('saves03.log').splitlines()
        assert f'PASS {mode} {game} {len(blob)}' in saved
        assert f'PASS {mode} {game}' in text('routes2.log').splitlines()
    return dict(reset_reads=256, cold_restore_fetches=64, pixels_compared=61440,
                restored_colors=int(colors[2][1]), checkpoint_bytes=len(blob),
                checkpoint_sha256=digest(blob), virtual_sd_roundtrip=['debug','release'])

def report():
    path=REPO/'analysis/nes-fps1408.json'
    info=json.loads(path.read_bytes())
    assert set(SCENES)==set(info['arm'])==set(GAMES)
    assert len(info['archives'])==2
    for name,expected in info['archives'].items():
        file=OUT/'handoff'/name
        assert digest(file.read_bytes())==expected
        with ZipFile(file) as z:
            meta=json.loads(z.read('manifest.json'))
            mode=meta['profile']
            assert meta['edition']==1408 and name==f'NES-1408-{mode.upper()}-SD-ROOT.zip'
            assert z.testzip() is None and len(z.namelist())==len(meta['files'])+2
            assert not any(f.lower().endswith(('.nes','.nsv','.srm')) for f in z.namelist())
            assert z.read('sd2snes/firmware.stm')==(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
            for n,h in meta['files'].items():
                assert digest(z.read('sd2snes/'+n))==h
            for tree,attrs in info['boards'].items():
                assert meta['files'][f'nes-{tree}.bi3']==attrs['image_sha256']
    checks={game:scene(game,info) for game in SCENES}
    routes=json.loads((OUT/'routes.json').read_bytes())
    for data in routes.values():
        assert data['changed']==0 and data['accepted']==114 and data['unsupported_headers']==3
    for tree in ('b153','fk','m5j','m5a'):
        assert f'PASS map:{tree}:unit' in (text('units.log')+text('units2.log')).splitlines()
    late=text('units2.log')
    assert all('PASS prior='+prior+' BG row=201000 delays=0..16 wrong-address STOP' in late for prior in ('0','1'))
    assert 'PASS admit:bnd:third' in text('admission.log')
    info['validation']=dict(routes=routes,scenes=checks,
        bandai=dict(bg_wait_max_clocks=15, rejected_late_clocks=16, wrong_address_rejected=True,
                    sampled_capture_and_retire=True, console_failure_reproduced=False),
        scope='Separate reset, seeded in-game RTL checkpoint and virtual FAT checks. No console timing or reference pixel equivalence claim.')
    path.write_text(json.dumps(info,indent=2)+'\n')
    print('PASS',list(checks))
if __name__=='__main__':report()
