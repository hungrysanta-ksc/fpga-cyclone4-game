# SPDX-License-Identifier: MIT
"""Bind edge replay, timed ARM probes and menu checks to the 1309 ZIP pair."""
from zipfile import ZipFile
import json,sys,shutil
from stage_nes_slots1309 import ROOT,link,prior
from package_galaga1304 import REPO,read,digest,archives
from check_galaga1309 import compare

def package(trial):
    src=ROOT/trial
    compare(trial)
    before=read(REPO/'analysis/nes-window1307.json')
    controls=before['builds']['1308']
    folder=prior.root(1308)/'handoff'
    for item in controls['archives'].values():
        with ZipFile(folder/item['zip']) as z:
            item['files']=json.loads(z.read('manifest.json'))['files']
            assert item['files']['nes-nr0.bi3']==before['board']
    d=read(src/'checks.json')
    assert d['edition']==1309
    ref=read(REPO/'analysis/nes-window1306.json')
    assert d['stage']==ref['stage'] and d['spi']==ref['spi']
    for name in ('exit','resume','turbo','load'):
        assert 'PASS' in (ROOT/f'menu-{name}.log').read_text(errors='ignore')
    report=dict(board=before['board'],trial=trial,edition=1309,menu=['exit','resume','turbo','load'],
                gameplay=d['gameplay_roundtrips'],matches_1306=['stage','spi','pixels'],
                archives=d['archives'],pair_fields=['borrowed','first_ack_lag_us',
                'first_seal_to_second_seal_us','first_seal_to_second_ack_read_us'])
    for name in ('pixels','switch','edge','pair'):
        report[name]=read(src/(name+'.json'))
    assert len(report['edge'])==4 and len(report['pair'])==4
    for v in report['edge'].values():
        assert v['debug']==v['release'] and v['debug']['wire']<v['prior']['wire']
    for mode in ('debug','release'):
        a,b=[report['pair'][ed+mode] for ed in ('1308','1309')]
        assert len(a)==len(b)==24 and sum(a[k][3]>b[k][3] for k in a)==19
    archives(d,folder,link(trial),controls,{},'nes-slots1309')
    dst=ROOT/'handoff'
    dst.mkdir(exist_ok=True)
    for mode,item in d['archives'].items():
        files=item.pop('files')
        old=controls['archives'][mode]['files']
        assert files.keys()==old.keys() and {k for k in files if files[k]!=old[k]}=={'firmware.stm'}
        path=dst/item['zip']
        shutil.copyfile(link(trial)/path.name,path)
        assert digest(path.read_bytes())==item['sha256']
        with ZipFile(path) as z:
            assert z.testzip() is None
            assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in z.namelist())
            assert z.read('README-KO.txt')==(REPO/'docs/nes-slots1309.ko.md').read_bytes()
        print(mode,item,flush=True)
    shutil.copyfile(REPO/'docs/nes-slots1309.ko.md',dst/'README-KO.txt')
    (REPO/'analysis/nes-window1309.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())

if __name__=='__main__':package(sys.argv[1])
