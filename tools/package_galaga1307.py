# SPDX-License-Identifier: MIT
"""Pack a foreground control and a joint-idle retry test from verified 1306 SD images."""
import shutil,json
from zipfile import ZipFile
from stage_nes_slots1307 import trial,root,link,base
from package_galaga1304 import read,REPO,digest,archives
from report_galaga1302 import physical
from pathlib import Path

def baseline(ed):
    r=physical(Path.home()/'Downloads',ed,'')
    d=r['detail']
    waits=d.get('switch',[])[1:]
    return dict(frames=r['frames'],fps=r['fps'],peak_ms=max(b['max_gap_ms'] for b in d['bins']),
        d0=d['transfers']['D0']['calls'],e0=d['transfers']['E0']['calls'],
        e0_per_display=round(d['transfers']['E0']['calls']/r['frames'],3),
        window15_20=d['bins'][3],window20_25=d['bins'][4],
        precise_peak_ms=max((v['gap_ms'] for v in waits),default=None),
        around55=sum(54<=v['gap_ms']<=56 for v in waits) if waits else None,
        above50=sum(v['gap_ms']>50 for v in waits) if waits else None)

def main():
    prior=read(REPO/'analysis/nes-window1306.json')
    folder=base.ROOT/'handoff'
    for item in prior['archives'].values():
        with ZipFile(folder/item['zip']) as z:
            item['files']=json.loads(z.read('manifest.json'))['files']
            assert item['files']['nes-nr0.bi3']==prior['board']
    report=dict(physical={ed:baseline(ed) for ed in [1305,1306]},
                model=read(root(1308)/trial(1308)/'command.json'),board=prior['board'],builds={})
    for ed in (1307,1308):
        src=root(ed)/trial(ed)
        checked=read(src/'checks.json')
        assert checked['edition']==ed and checked['stage']==prior['stage'] and checked['spi']==prior['spi']
        for key in ('pixels','switch'):
            assert read(src/f'{key}.json')==prior[key]
        for name in ('exit','resume','turbo','load'):
            assert 'PASS' in (root(ed)/f'menu-{name}.log').read_text(errors='ignore')
        archives(checked,folder,link(ed),prior,{},'nes-slots1307')
        dst=root(ed)/'handoff'
        dst.mkdir(exist_ok=True)
        for mode,item in checked['archives'].items():
            files=item.pop('files')
            before=prior['archives'][mode]['files']
            assert files.keys()==before.keys() and {k for k in files if files[k]!=before[k]}=={'firmware.stm'}
            assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in files)
            shutil.copyfile(link(ed)/item['zip'],dst/item['zip'])
            assert digest((dst/item['zip']).read_bytes())==item['sha256']
            print(ed,mode,item,flush=True)
        shutil.copyfile(REPO/'docs/nes-slots1307.ko.md',dst/'README-KO.txt')
        report['builds'][ed]=dict(archives=checked['archives'],arm=checked['arm'],
            gameplay=checked['gameplay_roundtrips'],matches_1306=['stage','spi','pixels','switch'],
            menu=['exit','resume','turbo','load'])
    (REPO/'analysis/nes-window1307.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
if __name__=='__main__':main()
