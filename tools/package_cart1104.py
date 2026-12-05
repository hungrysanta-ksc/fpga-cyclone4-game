"""Bind each route to the tested native scene and both final ARM executables."""
import json
from prepare_cart1104 import ROOT,PRIOR,OUT,CARTS
from play_cart1104 import GAMES,scene,ARGS
from check_cart1102 import reload,menu_ids
from package_nes_kirby1027 import programmer,timing,digest,decode
from package_surom1085 import archives

def passed(name,needle,OUT=OUT):
    log=(OUT/(name+'-vsim.log')).read_text(errors='replace')
    assert '# Errors: 0,' in log and '** Fatal' not in log and needle in log,name
    return [s[2:] for s in log.splitlines() if s.startswith(('# PASS ','# SCENE ','# Game restored=','# SAVE '))]

def package(*,edition=1104,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions=None,reference_dir=None,replace_boards=False,extra=None,remap=None,nominal=(),reuse_fit=None,fit_prefix='fit-',
            words=2658,register_pass='PASS MMC',collections=('test','nes2')):
    if descriptions is None:
        descriptions={'smb3':'World 1-1, first pipe, 1440','ikari':'Stage 1, 1500',
                      'simon':'Town, 1500','chip':'First stage, 2100'}
    assert set(descriptions)==set(GAMES)
    report_name=f'nes-cart{edition}'
    prior=json.loads((ROOT/f'analysis/nes-cart{edition-1}.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    audit=[]
    for source in collections:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    reference=json.loads(((reference_dir or OUT)/'reference.json').read_bytes())
    assert all(reference[r['crc32']]['frames']==1200 for r in audit
               if r['source']!='test' and r['result']=='unsupported')
    assert {r['crc32'] for r in audit if r['result']=='loader_pass' and (replace_boards or not r['prior_id'])} >= {
        f'{crc:08x}' for _,crc in GAMES.values()}
    assert all(not r['prior_id'] or (remap or {}).get(r['prior_id'],r['prior_id'])==r['header_id'] for r in audit)
    fw={k:digest((OUT/k/'link/src/obj-nes-100/firmware.stm').read_bytes()) for k in prior['archives']}
    boards,images,trials={},{},[]
    for key,(name,crc) in GAMES.items():
        board=OUT/name
        reuse=reuse_fit.get(name) if isinstance(reuse_fit,dict) else reuse_fit
        route=(reuse or OUT)/(('fit-' if reuse else fit_prefix)+name)
        for f in board.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(board)).read_bytes(),f
        filename='nes-'+name+'.bi3'
        if name not in boards:
            signoff=route/'nominal' if name in nominal else route
            if name in nominal:
                for item in ('board.rbf','board.fit.summary','board.fit.rpt','io.tsv','sram.tsv'):
                    assert (route/item).read_bytes()==(signoff/item).read_bytes()
            b=boards[name]=timing(signoff)
            if name in nominal:b['timing_report']='nominal/board.sta.summary'
            b['loader']=passed('loader-'+name,'retained restart, STOP',OUT)
            b['registers']=passed('registers-'+name,register_pass,OUT)
            if reuse:
                # A firmware-only change must ship the exact previously tested image.
                import zipfile
                with zipfile.ZipFile(PRIOR/prior['archives']['release']['zip']) as z:
                    image=z.read('sd2snes/'+filename)
                assert all(digest(image)==a['files'][filename] for a in prior['archives'].values())
                proof={'rbf_sha256':digest((route/'board.rbf').read_bytes())}
                b['reused_fit']=reuse.name
            else:
                image,proof=programmer(route,route,edition)
            assert decode(image)==(route/'board.rbf').read_bytes()
            b.update(route=route.name,rbf_sha256=proof['rbf_sha256'],board_sha256=digest(image))
            images[filename]=image
        spi=passed(key+'-checkpoint',f'PASS cart SPI {words} words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==words*8
        data=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==words*8 and data!=scene(key)
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert len([l for l in trace if 'visible pixels=61440' in l])==3
        assert f'SAVE gameplay words={words}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=descriptions[key],spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=digest(images[filename]),
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    menu={k:next(l for l in (OUT/f'menu-{k}.log').read_text(errors='replace').splitlines()
                 if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report=dict(edition=edition,baseline=edition-1,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        gameplay_roundtrips=trials,scope=f'{len(GAMES)} Mesen gameplay NMI seeds, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT and SNES menu tests. Inventory checks linked loaders, not gameplay.')
    report['reference_only']=reference
    if extra is not None:
        report['display']=extra
    end=max(v[0] for v in CARTS.values())+1
    if reuse_fit or replace_boards:
        end=max(end,max(prior['menu_board_ids']['release'])+1)
    report['menu_board_ids']={mode:menu_ids(mode,OUT,end) for mode in fw}
    archives(report,PRIOR,OUT,prior,images,report_name)
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)|set(images)==set(item['files'])
        changed={'firmware.stm'}
        if replace_boards:
            assert set(images)<=set(old)
            changed.update('nes-'+name+'.bi3' for name,b in boards.items() if 'reused_fit' not in b)
        assert {f for f in old if old[f]!=item['files'][f]}==changed
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis'/(report_name+'.json')).write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':package()
