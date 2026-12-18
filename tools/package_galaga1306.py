# SPDX-License-Identifier: MIT
"""Reuse 1305's unchanged NROM RTL evidence. Exercise the new links before packing."""
import json,shutil,sys
from unittest.mock import patch
from zipfile import ZipFile
from stage_nes_slots1306 import link,ROOT
import package_galaga1304 as a
from report_galaga1302 import physical
from pathlib import Path

def checks(trial):
    # 1305 selects the expected NROM SPI rates in the prior checker.
    with patch.object(a,'link',lambda _:link(trial)):
        result=a.checks(1305)
    result['edition']=1306
    shutil.copytree(a.work/'nr0',ROOT/'nr0',dirs_exist_ok=True)
    a.menu(ROOT,a.CARTS,settle=True,client_root=ROOT.parent)
    for k in ('exit','resume','load','turbo'):
        assert 'PASS' in (ROOT/f'menu-{k}.log').read_text(errors='replace')
    (ROOT/trial/'checks.json').write_text(json.dumps(result,indent=2))

def package(trial):
    report=a.read(ROOT/trial/'checks.json')
    for key in ('pixels','switch','wait'):
        report[key]=a.read(ROOT/trial/f'{key}.json')
    assert all(v['count']==898 for v in report['pixels'].values())
    prior=a.read(a.REPO/'analysis/nes-window1304.json')
    prev=prior['builds']['1305']
    source=ROOT.with_name('nes-window1305')/'handoff'
    for mode,item in prev['archives'].items():
        with ZipFile(source/item['zip']) as z:
            item['files']=json.loads(z.read('manifest.json'))['files']
            assert item['files']['nes-nr0.bi3']==prior['board']
    report['board']=prior['board']
    report['baseline']=physical(Path.home()/'Downloads',1305,'')
    report['baseline'].pop('wire_ms_per_display_at_2625000',None)
    a.archives(report,source,link(trial),prev,{},'nes-slots1306')
    dst=ROOT/'handoff'
    dst.mkdir(exist_ok=True)
    for mode,item in report['archives'].items():
        files=item.pop('files')
        before=prev['archives'][mode]['files']
        assert files.keys()==before.keys() and {k for k in files if before[k]!=files[k]}=={'firmware.stm'}
        assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in files)
        shutil.copyfile(link(trial)/item['zip'],dst/item['zip'])
        assert a.digest((dst/item['zip']).read_bytes())==item['sha256']
        print(mode,item)
    shutil.copyfile(a.REPO/'docs/nes-slots1306.ko.md',dst/'README-KO.txt')
    (a.REPO/'analysis/nes-window1306.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':
    {'checks':checks,'package':package}[sys.argv[1]](sys.argv[2])
