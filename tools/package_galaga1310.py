# SPDX-License-Identifier: MIT
"""Bind edge replay, timed ARM probes and menu checks to the 1310 ZIP pair."""
from zipfile import ZipFile
import json,sys,shutil
from stage_nes_slots1310 import ROOT,link,prev
from package_galaga1304 import REPO,read,digest,archives
from check_galaga1310 import compare

def package(trial):
    src=ROOT/trial
    compare(trial)
    before=read(REPO/'analysis/nes-window1309.json')
    controls=before
    folder=prev.ROOT/'handoff'
    for item in controls['archives'].values():
        with ZipFile(folder/item['zip']) as z:
            item['files']=json.loads(z.read('manifest.json'))['files']
            assert item['files']['nes-nr0.bi3']==before['board']
    d=read(src/'checks.json')
    assert d['edition']==1310
    ref=read(REPO/'analysis/nes-window1306.json')
    assert d['stage']==ref['stage'] and d['spi']==ref['spi']
    for name in ('exit','resume','turbo','load'):
        assert 'PASS' in (ROOT/f'menu-{name}.log').read_text(errors='ignore')
    report=dict(board=before['board'],trial=trial,edition=1310,menu=['exit','resume','turbo','load'],
                gameplay=d['gameplay_roundtrips'],matches_1306=['stage','spi','pixels'],
                archives=d['archives'],baseline=1309)
    for name in ('pixels','switch','edge','input','consumer'):
        report[name]=read(src/(name+'.json'))
    assert len(report['edge'])==4 and len(report['input'])==8 and len(report['consumer'])==18
    for k,v in report['edge'].items():
        assert v['debug']==v['release'] and v['debug']['wire']<before['edge'][k]['debug']['wire']
    for phase in (0,1):
        for mode in ('debug','release'):
            old,new=[report['input'][f'{phase}-{k}-{mode}'] for k in ('old','new')]
            assert len(new)==len(old)==15
            assert new['16667-0']['commit']<old['16667-0']['commit']
            assert max(v['seal_to_ack4']-old[k]['seal_to_ack4'] for k,v in new.items())<=5
        for delay in range(0,16001,2000):
            pair=report['consumer'][f'{phase}-{delay}']
            assert pair['debug']==pair['release'] and pair['gain']>-1364
            assert pair['debug'][1]['clocks']['section2']<pair['old'][1]['clocks']['section2']
            if delay in (2000,4000):assert pair['gain']>350000
    report['scope']={
        'input':'Controlled microseconds, 5.25 MHz transaction model. Capture 3419-3426, synthetic compressed blocks. Times relative to prior ACK except seal_to_* relative to preceding SEAL wire completion.',
        'consumer':'SNES master clocks. Mesen, first three screens, fixed tile bytes. Delay before second BEGIN in us. Not combined with the input model or measured physical FPS.'}
    archives(d,folder,link(trial),controls,{},'nes-slots1310')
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
            assert z.read('README-KO.txt')==(REPO/'docs/nes-slots1310.ko.md').read_bytes()
        print(mode,item,flush=True)
    shutil.copyfile(REPO/'docs/nes-slots1310.ko.md',dst/'README-KO.txt')
    (REPO/'analysis/nes-window1310.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())

if __name__=='__main__':package(sys.argv[1])
