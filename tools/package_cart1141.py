"""Match the tested cartridge images and gameplay states to both SD roots."""
import csv, json
from play_cart1141 import ROOT, OUT, PRIOR, CARTS, GAMES, ARGS, rom
from test_cart1141 import scene
from check_cart1102 import reload, menu_ids
from check_cart1141 import FOLDERS
import check_cart_stage1057 as stage
from package_cart1104 import passed, timing, programmer, digest, decode, archives
from package_cart1113 import compare_picture
from plan_cart1106 import fields, execute
from check_tenchi1071 import inspect_plans

def render(key):
    from prepare_cart1141 import TF
    base,edition=(TF,1133) if key=='bubble' else (OUT,1141)
    replay=passed(f'replay-{edition}-'+key,'PASS replay normal=',base)
    assert replay[-1].endswith('valid=1'),replay
    parts=fields(key,OUT=base,edition=edition)
    samples=(s.split() for s in (base/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    origin=key if key in GAMES else 'don'
    games={key:GAMES[origin]}
    size=1<<CARTS[games[key][0]][1]
    pattern=rom(origin).read_bytes()[16+size:]
    assert len(pattern)==1<<CARTS[games[key][0]][2]
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=games,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    n,diff=compare_picture(base,key)
    assert n==57344
    if key!='don2':
        assert not diff,(key,len(diff),diff[:8])
        return dict(reference_pixels=n,reference_differences=0,planner=plans,replay=replay)
    from PIL import Image
    assert Image.open(OUT/'don2-buffer.png').tobytes()==Image.open(OUT/'following/don2.png').convert('RGB').tobytes()
    assert '62 193 8002 40' in (OUT/'don2-writes.txt').read_text().splitlines()
    rows=json.loads((OUT/'don2-dot.json').read_bytes())
    assert [r[0] for r in rows]==list(range(1000,1121)) and rows[50]==[1050,193,0,7]
    phases=dict(start=min(r[1] for r in rows),end=max(r[1] for r in rows),
                green=sum(r[2]==7 for r in rows),black=sum(r[3]==7 for r in rows),frames=len(rows))
    assert phases['green'] and phases['black']
    # Retain a nonzero reference discrepancy. Neither ARM reconstruction nor
    # continued vs cold LOAD comparisons permit any differing pixel.
    lines=(OUT/'don2-pins.txt').read_text().splitlines()
    banks={int(x,16):(int(word,16)>>237)&0x3fffff for _,word,y,x,_ in map(str.split,lines) if int(y,16)==62}
    assert [banks[192],banks[193]]==[0x21a21b,0x22021b]
    assert pattern[0x1a21b]==0 and pattern[0x2021b]==127
    assert diff==[(x,62,b'2a','0x0') for x in range(201,208)],(len(diff),diff[:8])
    return dict(reference_pixels=n,reference_differences=len(diff),planner=plans,replay=replay,
                split_line=62,split_dot=193,reference_window=phases,
                differences=[[x,y,v.decode(),rgb] for x,y,v,rgb in diff])

def verify():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    assert 'PASS 8 Taito' in (OUT/'variants.log').read_text()
    controls={}
    for key,n in [('don',935),('don2',1050)]:
        controls[key]=json.loads((OUT/(key+'-compare.json')).read_bytes())
        assert not controls[key]['33' if key=='don' else '48']
        assert controls[key]['48' if key=='don' else '33']
        import struct
        writes=list(struct.iter_unpack('<HHB',(OUT/(key+'-writes.bin')).read_bytes()))
        assert any(a in (0x8002,0x8003) and v&64 for _,a,v in writes)
        assert not any(a in (0xc002,0xc003) for _,a,v in writes)
        controls[key]['e000_writes']=sum(a==0xe000 for _,a,v in writes)
        assert bool(controls[key]['e000_writes'])==(key=='don2')
        pair=(OUT/(key+'-raw.trace')).read_bytes().split(b'END_FIRST_NMI')
        assert len(pair)==2
        for i,base in enumerate([OUT,OUT/'following']):
            assert pair[i].startswith(f'{n+i} '.encode())
            assert pair[i]==(base/(key+'.trace')).read_bytes()
            assert pair[i].endswith((base/(key+'.png')).read_bytes())
    for key,n in [('entry',630),('over',3330),('endgame',7110)]:
        captured,writes=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'WRITES',1)
        assert writes==(OUT/(key+'-ppu.txt')).read_bytes()
        pair=captured.split(b'END_FIRST_NMI')
        assert len(pair)==2
        for i,base in enumerate((OUT,OUT/'following')):
            assert pair[i].startswith(f'{n+i} '.encode())
            assert pair[i]==(base/(key+'.trace')).read_bytes()
            assert pair[i].endswith((base/(key+'.png')).read_bytes())
        assert any(x.startswith('220 ') and x.endswith('2001 0a') for x in (OUT/(key+'-ppu.txt')).read_text().splitlines())
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1140.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==93
    assert {r['crc32'] for r in audit if r['prior_id']!=r['header_id']}==set()
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    from prepare_cart1141 import TF
    for name,route in [('t48',TF/'fit-t48'),('t48x',OUT/'fit-t48x')]:
        source=OUT/name
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        filename='nes-'+name+'.bi3'
        if name=='t48':
            import zipfile
            with zipfile.ZipFile(PRIOR/prior['archives']['release']['zip']) as old:
                image=old.read('sd2snes/'+filename)
            assert all(q['files'][filename]==digest(image) for q in prior['archives'].values())
        else:
            with (route/'sram.tsv').open() as trace:
                assert not list(csv.DictReader(trace,delimiter='\t'))
            image,_=programmer(route,route,1141)
            images[filename]=image
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        b['registers']=passed('registers-'+name,'PASS Taito 4 modes',TF if name=='t48' else OUT)
        b['loader']=passed('loader-'+name,f'PASS {name} {(1<<CARTS[name][1])+(1<<CARTS[name][2]):08x}',TF if name=='t48' else OUT)
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    descriptions={'don':'Round 1, frame 935','don2':'Stage 1, frame 1050','bubble':'1133 Round 1 RTL trace reused with the original T48 image'}
    for key,(name,crc) in GAMES.items():
        base=TF if name=='t48' else OUT
        size=21264
        spi=passed(key+'-checkpoint',f'PASS cart SPI {size//8} words each way',base)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==size
        data=(base/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==size and (key=='bubble' or data!=scene(key))
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',base)
        assert sum('visible pixels=61440' in l for l in trace)==3 and f'SAVE gameplay words={size//8}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=descriptions[key],spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            battery_bytes=0,
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    display={key:render(key) for key in [*GAMES,'entry','over','endgame']}
    for key in ('entry','over','endgame'):
        display[key]['before']=passed('before-'+key,'valid=0',OUT)
        display[key]['writes']=(OUT/(key+'-ppu.txt')).read_text().splitlines()
        assert display[key]['replay'][-1].endswith('raw=1 clip=0 valid=1')
    for case in ('bgchange','objchange'):passed(case+'-entry','valid=0',OUT)
    edges={k+suffix:passed('edge-nes-cart'+k+suffix,'PASS PPUDATA deadline matrix',OUT)
           for k in ('1140','1141') for suffix in ('','-phase2')}
    for suffix in ('','-phase2'):
        for edition in ('1140','1141'):
            name='edge-nes-cart'+edition+suffix+'-vsim.log'
            lines=(OUT/name).read_text(errors='replace').splitlines()
            event=next(v for v in lines if v.startswith('# DATA_EDGE change=-1 contender=-1 kind=7 '))
            if edition=='1140':
                assert event.endswith('wait=0 fault=1 same=1')
            else:
                assert event.endswith('wait=3 fault=0 same=0')
                assert edges[edition+suffix][-1].endswith('context_hits=0 fast=2 held=20 rejected=2 stops=1')
            edges[edition+suffix].append(event[2:])
    from edge_cart1141 import hardware
    report=dict(edition=1141,hardware1140=hardware(),edge=edges,mapper_controls=controls,release_timer_and_reset=True,baseline=1140,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xaa) for m in fw},
        scope='Same-boot Mesen gameplay NMI and following picture, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1141')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm','nes-t48x.bi3'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1141.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
