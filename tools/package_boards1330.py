# SPDX-License-Identifier: MIT
"""Package a firmware-only correction while preserving each profile's FPGA files."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile
from prepare_boards1330 import BASE,CORE,OUT,PRIOR,REPO,NAME,TREE
from play_boards1329 import GAMES,CARTS,SCENES,rom
from package_boards1329 import picture,stage,run,IMAGE
from package_boards1311 import package_pair,sha
from check_boards1321 import frame
from package_boards1321 import display,BOSS


def regression(arm):
    prior=json.loads((REPO/'analysis/nes-boards1329.json').read_bytes())
    report={}
    for key in ['title',*SCENES]:
        expected=prior['title'] if key=='title' else prior['cases'][key]
        result=picture(arm,CORE,key)
        assert result==expected['picture'],key
        report[key]=result
    obj={key:frame(display,arm,key) for key in BOSS}
    assert all(v['sprite_only'] for v in obj.values())
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    (arm/'regression.json').write_text(json.dumps(dict(replay=report,sprite_only=obj,
                                               release_timer_and_reset=True),indent=2))


def package(arm):
    prior=json.loads((REPO/'analysis/nes-boards1329.json').read_bytes())
    target=set(prior['installed_images'])
    report=dict(edition=1330,baseline=1329,arm_trial=arm.name,cold_trial='arm01',
                installed_images=sorted(target),fit=prior['fit'],fit_reused_from=1329)
    for file,name in [('checks','arm'),('routes','file_choices'),('slot-checks','saves'),
                      ('regression','regression'),('cold','cold'),('generic','generic')]:
        report[name]=json.loads((arm/(file+'.json')).read_bytes())
    assert report['saves']==prior['saves']
    assert all(not p['changed'] for p in report['file_choices'].values())
    for f in (CORE/TREE).rglob('*'):
        if f.is_file():
            rel=f.relative_to(CORE/TREE)
            assert f.read_bytes()==(CORE/'fit/inputs'/rel).read_bytes()==(OUT/'arm01'/TREE/rel).read_bytes()
    report['menu']={k:next(line for line in (OUT/'arm01'/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    assert report['menu']==prior['menu']
    package_pair(arm,CORE,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=target,filename=NAME,expected_count=54,firmware_only=True)
    for mode,info in report['archives'].items():
        with ZipFile(OUT/'handoff'/info['zip']) as z, ZipFile(PRIOR/'handoff'/prior['archives'][mode]['zip']) as old:
            assert sha((OUT/'handoff'/info['zip']).read_bytes())==info['sha256']
            assert info['saved_bytes']==0 and z.testzip() is None
            assert set(z.namelist())==set(old.namelist())
            assert not any('RESTORE' in k.upper() for k in z.namelist())
            changed={k for k in z.namelist() if z.read(k)!=old.read(k)}
            assert changed=={'manifest.json','README-KO.txt','sd2snes/firmware.stm'}
            if mode=='release':files=set(json.loads(z.read('manifest.json'))['files'])
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        assert run(board,arm,1,installed=files,**args)['menu_released']
        assert run(board,arm,1,installed=files-{NAME},**args)['rejected_before_start']
    report['scope']='Cold reset to first full PPU raster, replayed through the fitted collector then the linked ARM planner. No physical ACK or FPS measurement. Gameplay uses 1329 pins. No new board build.'
    (REPO/'analysis/nes-boards1330.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    for task in sys.argv[2:] or ['regression','package']:
        {'regression':regression,'package':package}[task](OUT/sys.argv[1])
