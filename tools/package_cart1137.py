"""Match the tested cartridge images and gameplay states to both SD roots."""
import csv, json
from play_cart1137 import ROOT, OUT, PRIOR, CARTS, GAMES, ARGS, rom
from test_cart1137 import scene
from check_cart1102 import reload, menu_ids
from check_cart1137 import FOLDERS
import check_cart_stage1057 as stage
from package_cart1104 import passed, timing, programmer, digest, decode, archives
from package_cart1113 import compare_picture
from plan_cart1106 import fields, execute
from check_tenchi1071 import inspect_plans

def render(key):
    games={key:GAMES["gun"]}
    replay=passed('replay-1137-'+key,'PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1'),replay
    parts=fields(key,OUT=OUT,edition=1137)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    stats=sprites(key,parts)
    pattern=rom(key).read_bytes()[16+2**17:]
    assert len(pattern)==2**18
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=games,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    n,diff=compare_picture(OUT,key)
    assert n==57344
    assert not diff,(key,len(diff),diff[:8])
    return dict(sprites=stats,reference_pixels=n,reference_differences=[[x,y,c.decode(),v] for x,y,c,v in diff],
                planner=plans,replay=replay)


def sprites(key,parts):
    # Rebuild each scanline directly from pattern fetches. The owner
    # list must already be in primary order before compacting.
    from collections import defaultdict
    seen=defaultdict(list)
    transient={}
    fragments=0
    for line in (OUT/f'replay-1137-{key}-vsim.log').read_text(errors='replace').splitlines():
        if not line.startswith('# SPR '):continue
        v=int(line.split()[2],16)
        y=(v>>25)&255
        attr=(v>>41)&255
        owner=((v>>50)&7)*8+((attr>>2)&7)
        fine=(v>>13)&7
        tag=((v>>63)<<13)|(v&8191)
        x=(v>>33)&255
        rank=len(seen[y])
        assert rank<8 and (not rank or owner>seen[y][-1][0])
        seen[y].append((owner,x,attr&0xe3,tag,fine))
        k=(x,attr&0xe3,tag,y-(7-fine if attr&128 else fine))
        fragments+=transient.get(rank)!=k
        transient[rank]=k
    # Decode the old PPU output independently. Compare the original rank
    # sequence, including ties in X, not just the final visible RGB.
    original=defaultdict(list)
    for line in (OUT/'before'/f'{key}-pins.txt').open():
        _,bits,scan,dot,_=line.split()
        v=int(bits,16)
        y=int(scan,16)-7
        if ((v>>291)&24)!=24 or not 0<=y<224:continue
        pa=(v>>237)&0x3fffff
        assert (int(dot,16)-258)//8==len(original[y])
        original[y].append(((v>>275)&255,(v>>283)&0xe3,(pa>>4)&16383,pa&7))
    assert original=={y:[x[1:] for x in rows] for y,rows in seen.items()}
    restored=defaultdict(list)
    for v in parts[2]:
        top=(v>>13)&511
        if top>=256:top-=512
        attr=(v>>30)&255
        owner=((v>>46)&7)*8+((attr>>2)&7)
        for fine in range(8):
            if (v>>(38+fine))&1:
                y=top+(7-fine if attr&128 else fine)
                restored[y].append((owner,(v>>22)&255,attr&0xe3,((v>>49)<<13)|(v&8191),fine))
    assert seen and {y:sorted(v) for y,v in restored.items()}==seen
    old=(OUT/f'before/replay-1137-{key}-vsim.log').read_text(errors='replace')
    old=next(l for l in old.splitlines() if l.startswith('# CAPTURE '))
    if key!='shop':
        assert fragments>128 and 'valid=0 errors=0002000' in old and 'objects=128' in old
    else:assert 'valid=1' in old and f'objects={fragments} ' in old
    return dict(previous=old,rank_fragments=fragments,objects=len(parts[2]),
                fetched_rows=sum(map(len,seen.values())),peak=max(map(len,seen.values())))

def guards(mode,parts):
    from copy import deepcopy
    bad=deepcopy(parts)
    obj=next(v for v in parts[2] if not v&(1<<37) and (v>>13)&511<210)
    bad[2]=[obj,obj]
    opt=dict(CARTS=CARTS,GAMES=GAMES)
    assert execute(OUT,mode,'gun',bad,**opt)['error']==10
    bad[2]=[(obj&~((7<<46)|(7<<32)))|((i>>3)<<46)|((i&7)<<32) for i in range(9)]
    assert execute(OUT,mode,'gun',bad,**opt)['error']==10
    return ['same_owner_overlap','ninth_sprite']

def legacy():
    from prepare_cart1115 import OUT as base,CARTS as boards,GAMES as games,rom as path
    results={}
    for key,(board,_) in games.items():
        parts=fields(key,OUT=base,edition=1115)
        assert not any((v>>32)&7 for v in parts[2])
        samples=(s.split() for s in (base/(key+'-pins.txt')).read_bytes().splitlines())
        pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        pattern=path(key).read_bytes()[16+2**boards[board][1]:]
        for root in (PRIOR,OUT):
            for mode in ('debug','release'):
                hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
                r=execute(root,mode,key,parts,CARTS=boards,GAMES=games,inspect_frame=hook)
                assert r['valid'] and not r['reconstructed_mismatches'] and results.setdefault(key,r)==r
    return results

def verify():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    for key,n in [('area',1200),('gun',1500),('shop',900)]:
        for i,base in enumerate([OUT,OUT/'following']):
            assert (base/(key+'.trace')).read_bytes().startswith(f'{n+i} '.encode())
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1136.json').read_bytes())
    original=json.loads((ROOT/'analysis/nes-cart1115.json').read_bytes())['boards']['m4sv']
    for profile in prior['archives'].values():
        assert profile['files']['nes-m4sv.bi3']==original['board_sha256']
    assert (OUT/'paired/sink-program.hex').read_bytes()==(OUT/'m4sv/sink-program.hex').read_bytes()
    for key in ('area','shop'):
        passed(key,'PASS pin capture',OUT)
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==114 and sum(r['result']=='loader_pass' for r in audit)==86
    assert all(r['prior_id']==r['header_id'] for r in audit)
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    for name,route in [('m4sv',OUT/'fit-c-m4sv')]:
        source=OUT/'paired'
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        with (route/'sram.tsv').open() as trace:
            rows=list(csv.DictReader(trace,delimiter='\t'))
        assert not rows and "assign RAM_ADDR=0;assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;" in (source/'fxpak_nes_screen137_top.sv').read_text()
        b['external_sram']='unused'
        filename='nes-m4sv.bi3'
        image,_=programmer(route,route,1137)
        images[filename]=image
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    descriptions={'gun':'AREA-1 active flight, frame 1500'}
    for key,(name,crc) in GAMES.items():
        size=21264
        spi=passed(key+'-checkpoint',f'PASS cart SPI {size//8} words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==size
        data=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==size and data!=scene(key)
        assert data==(OUT/'before'/(key+'-gameplay.bin')).read_bytes()
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert sum('visible pixels=61440' in l for l in trace)==3 and f'SAVE gameplay words={size//8}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=descriptions[key],spi=spi,
            continued=True,cold_load=True,identical_previous_save=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            battery_bytes=0,
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    display={key:render(key) for key in ('shop','area','gun')}
    guards_run={mode:guards(mode,fields('gun',OUT=OUT,edition=1137)) for mode in fw}
    report=dict(previous_m4sv=original['board_sha256'],legacy=legacy(),guards=guards_run,edition=1137,release_timer_and_reset=True,baseline=1136,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xaa) for m in fw},
        scope='Mesen gameplay NMI seeds, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1137')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm','nes-m4sv.bi3'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1137.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
