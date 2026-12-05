"""Match the tested cartridge images and gameplay states to both SD roots."""
import csv, json, zipfile
from play_cart1134 import ROOT, OUT, PRIOR, SU, CARTS, GAMES, ARGS, UX
from test_cart1134 import seed, scene
from check_cart1102 import reload, menu_ids
from check_cart1134 import FOLDERS, check_launch
import check_cart_stage1057 as stage
from package_cart1104 import passed, timing, programmer, digest, decode, archives
from package_cart1113 import compare_picture
from plan_cart1106 import fields, execute
from check_tenchi1071 import inspect_plans

def render(key):
    games=dict(GAMES,intro=GAMES['twin'])
    replay=passed('replay-1134-'+key,'PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1'),replay
    parts=fields(key,OUT=OUT,edition=1134)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=seed(key,OUT=OUT/'following')[784:8976]
    if key!='intro':
        assert pattern==(OUT/(key+'-gameplay.bin')).read_bytes()[784:8976]
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=games,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    n,diff=compare_picture(OUT,key)
    assert n==57344
    if key=='twin':
        # Native core vs reference only. The captured raw HUD row itself must
        # still reconstruct exactly in both ARM executables above.
        assert [(x,y) for x,y,_,_ in diff]==[(x,194) for x in (1,2,6,7,*range(16,24))]
        assert parts[4][194-8]>>49 & 1 and len(parts[7])==256
        assert bytes(parts[7])==pixels[(194-8)*256:(195-8)*256]
        changes={p.relative_to(OUT/'unh').as_posix() for p in (OUT/'unh').rglob('*')
                 if p.is_file() and p.read_bytes()!=(UX/'unh'/p.relative_to(OUT/'unh')).read_bytes()}
        assert changes=={'nes_native_raster181.sv','sink-program.hex'}
    else:
        assert not diff,(key,len(diff),diff[:8])
    return dict(reference_pixels=n,reference_differences=[[x,y,c.decode(),v] for x,y,c,v in diff],
                planner=plans,replay=replay)

def verify():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    for key,n in [('intro',300),('twin',1500),('cocoron',3900)]:
        for i,base in enumerate([OUT,OUT/'following']):
            assert (base/(key+'.trace')).read_bytes().startswith(f'{n+i} '.encode())
    check_launch()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1133.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==91 and sum(r['result']=='loader_pass' for r in audit)==81
    assert all(r['prior_id']==r['header_id'] for r in audit)
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    for name,route in [('unh',OUT/'fit-unh'),('su',SU/'route-su')]:
        for f in (OUT/name).rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(OUT/name)).read_bytes(),f
        b=boards[name]=timing(route)
        with (route/'sram.tsv').open() as trace:
            rows=list(csv.DictReader(trace,delimiter='\t'))
        corners=sorted({r['corner'] for r in rows})
        assert len(corners)==3
        for corner in corners:
            assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
        b['sram_corners']=corners
        filename=f'nes-{name}.bi3'
        if name=='unh':
            b['registers']=passed('registers-unh','PASS UxROM',OUT)
            b['loader']=passed('loader-unh','retained restart, STOP',OUT)
            assert len(b['loader'])==16
            image,_=programmer(route,route,1134)
            images[filename]=image
        else:
            with zipfile.ZipFile(PRIOR/prior['archives']['release']['zip']) as z:
                image=z.read('sd2snes/'+filename)
            assert all(digest(image)==a['files'][filename] for a in prior['archives'].values())
            b['reused_fit']=SU.name
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    descriptions={'twin':'First stage flight, 1500','cocoron':'Platforms after character creation, 3900'}
    for key,(name,crc) in GAMES.items():
        spi=passed(key+'-checkpoint','PASS cart SPI 2658 words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==21264
        data=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==21264 and data!=scene(key)
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert sum('visible pixels=61440' in l for l in trace)==3 and 'SAVE gameplay words=2658' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=descriptions[key],spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    display={key:render(key) for key in (*GAMES,'intro')}
    display['old_intro']=passed('old-intro','valid=0',OUT)
    assert display['old_intro'][-1].endswith('valid=0')
    assert 'patcherr=08' in (OUT/'old-intro-vsim.log').read_text(errors='replace')
    assert 'normal=224 blank=0 raw=0 clip=224 valid=1' in display['intro']['replay'][-1]
    display['ux_regression']={}
    for k in ('air','contra','duck'):
        lines=passed('replay-1134-'+k,'valid=1',OUT)
        assert fields(k,OUT=OUT,edition=1134)==fields(k,OUT=UX,edition=1129),k
        display['ux_regression'][k]=lines
    display['clip']=json.loads((OUT/'clip.json').read_bytes())
    assert len(display['clip'])==4
    report=dict(edition=1134,release_timer_and_reset=True,cocoron_debug_cold_and_reentry=True,baseline=1133,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xa9) for m in fw},
        scope='Mesen gameplay NMI seeds, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1134')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm','nes-unh.bi3'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1134.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
