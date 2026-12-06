"""Match the tested cartridge images and gameplay states to both SD roots."""
import json
from prepare_cart1142 import ROOT, OUT, PRIOR, CARTS, GAMES, ARGS, rom
from test_cart1142 import scene
from check_cart1102 import reload, menu_ids
from check_cart1142 import FOLDERS
import check_cart_stage1057 as stage
from package_cart1104 import passed, timing, programmer, digest, decode, archives
from package_cart1113 import compare_picture
from plan_cart1106 import fields, execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed('replay-1142-'+key,'PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1'),replay
    parts=fields(key,OUT=OUT,edition=1142)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    size=1<<CARTS[GAMES[key][0]][1]
    pattern=rom(key).read_bytes()[16+size:]
    assert len(pattern)==size
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    n,diff=compare_picture(OUT,key)
    assert n==57344
    edges=[]
    if key=='z1':
        assert not diff,(key,len(diff),diff[:8])
    else:
        # Pin the unresolved differences at two mid-line scroll writes.
        # Do not hide substitutions elsewhere or relax the ARM check.
        edges=(OUT/'z3-edges.txt').read_text().splitlines()
        assert (OUT/'split/edges.trace').read_bytes()==(OUT/'z3-edges.txt').read_bytes()+(OUT/'following/z3.png').read_bytes()
        assert all(s in edges for s in ('159 204 2006 02','159 216 2006 80','222 162 2006 03','222 174 2006 80'))
        expected=[(233,159,b'21','0xfffeff'),(236,159,b'20','0x64b0ff')]
        expected.extend((x,159,b'0f','0xfffeff' if x==244 else '0x64b0ff') for x in range(240,248))
        expected.extend((x,222,b'13','0x0') for x in range(192,200))
        assert diff==expected,(key,len(diff),diff[:8])
    return dict(reference_pixels=n,reference_differences=len(diff),planner=plans,replay=replay,
                differences=[[x,y,v.decode(),rgb] for x,y,v,rgb in diff],writes=edges)

def verify():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    for key,n in [('z1',3150),('z3',3450)]:
        pair=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANDAI',1)[0].split(b'END_FIRST_NMI')
        assert len(pair)==2
        for i,base in enumerate([OUT,OUT/'following']):
            assert pair[i].startswith(f'{n+i} '.encode())
            assert pair[i]==(base/(key+'.trace')).read_bytes()
            assert pair[i].endswith((base/(key+'.png')).read_bytes())
        assert (OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANDAI',1)[1]==(OUT/(key+'-writes.bin')).read_bytes()
    assert 'PASS explicit Bandai' in (OUT/'variants.log').read_text()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1141.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==95
    assert {r['crc32'] for r in audit if r['prior_id']!=r['header_id'] and r['result']=='loader_pass'}=={f'{crc:08x}' for _,crc in GAMES.values()}
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    assert [r['crc32'] for r in audit if r['result']=='ambiguous_fcg']==['58b95757']
    for name,route in [('b159x',OUT/'fit-b159x'),('b16e',OUT/'ready-b16e')]:
        source=OUT/name
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        filename='nes-'+name+'.bi3'
        assert len((route/'sram.tsv').read_bytes().splitlines())==1
        image,_=programmer(route,route,1142)
        images[filename]=image
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        b['registers']=passed('registers-'+name,'PASS Bandai',OUT)
        b['loader']=passed('loader-'+name,f'PASS {name} {2**(CARTS[name][1]+1):08x}',OUT)
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    assert any('PASS reset guard' in x for x in boards['b16e']['loader'])
    descriptions={'z1':'Overworld after opening, NMI 3150','z3':'Party in play, NMI 3450'}
    for key,(name,crc) in GAMES.items():
        size=21264
        spi=passed(key+'-checkpoint',f'PASS cart SPI {size//8} words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==size
        data=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==size and data!=scene(key)
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert sum('visible pixels=61440' in l for l in trace)==3 and f'SAVE gameplay words={size//8}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=descriptions[key],spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            battery_bytes=128 if key=='z1' else 256,
            serial_writes=9729 if key=='z1' else 17848,
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    display={key:render(key) for key in GAMES}
    report=dict(edition=1142,release_timer_and_reset=True,baseline=1141,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xab) for m in fw},
        scope='Same-boot Mesen gameplay NMI and following picture, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1142')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)|{'nes-b159x.bi3','nes-b16e.bi3'}==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1142.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
