"""Match the tested cartridge images and gameplay states to both SD roots."""
import csv, json, zipfile
from play_cart1136 import ROOT, OUT, PRIOR, SU, CARTS, GAMES, ARGS, rom
from test_cart1136 import seed, scene
from check_cart1102 import reload, menu_ids
from check_cart1136 import FOLDERS, check_launch
import check_cart_stage1057 as stage
from package_cart1104 import passed, timing, programmer, digest, decode, archives
from package_cart1113 import compare_picture
from plan_cart1106 import fields, execute
from check_tenchi1071 import inspect_plans

def render(key):
    games=GAMES
    replay=passed('replay-1136-'+key,'PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1'),replay
    parts=fields(key,OUT=OUT,edition=1136)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    start=1800 if key=='dqk' else 784
    pattern=seed(key,OUT=OUT/'following')[start:start+8192]
    assert pattern==(OUT/(key+'-gameplay.bin')).read_bytes()[start:start+8192]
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
    return dict(reference_pixels=n,reference_differences=[[x,y,c.decode(),v] for x,y,c,v in diff],
                planner=plans,replay=replay)

def battery(key,mode,data,*,OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom):
    from check_cart1102 import boot,fat16
    import struct
    disk=fat16()
    name,crc=GAMES[key]
    def start():
        m=boot(OUT,mode,disk,rom(key).name)
        m.rom(crc)
        for sym,value in [('nes_board_id',bytes([CARTS[name][0]])),('nes_cart_battery',bytes([2])),
                          ('nes_cart_bytes',struct.pack('<I',rom(key).stat().st_size-16))]:
            m.u.mem_write(m.sym[sym],value)
        m.flags=0
        m.battery=bytearray(8192)
        return m
    # Both walkers put the 8 KiB PRG RAM last, after the CPU RAM.
    payload=data[-8192:]
    assert len(payload)==8192 and any(payload)
    m=start()
    m.battery[:]=payload
    assert m.call('nes_menu_state_io',0,0,live=True,instructions=120000000)==1 and m.writes
    m=start()
    assert m.call('nes_restore_boot_battery',instructions=180000000)==1
    assert not m.flags and not m.writes and m.battery==payload
    return digest(payload)

def verify():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    for key,n in [('hokuto',3150),('herc',4200),('dqk',4802)]:
        for i,base in enumerate([OUT,OUT/'following']):
            assert (base/(key+'.trace')).read_bytes().startswith(f'{n+i} '.encode())
    check_launch()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1135.json').read_bytes())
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
    for name,route in [('su',OUT/'fit-su'),('m5',SU/'route-m5'),('retail-m5',SU/'route-retail-m5')]:
        if name=='retail-m5':
            changed={p.name for p in (SU/name).rglob('*') if p.is_file() and
                     p.read_bytes()!=(OUT/'m5'/p.relative_to(SU/name)).read_bytes()}
            assert changed=={'fxpak_nes_screen137_top.sv','nes_display1010.sv','nes_screen_status151.sv'}
        source=(SU if name=='retail-m5' else OUT)/name
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        with (route/'sram.tsv').open() as trace:
            rows=list(csv.DictReader(trace,delimiter='\t'))
        corners=sorted({r['corner'] for r in rows})
        assert len(corners)==3
        for corner in corners:
            assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
        b['sram_corners']=corners
        filename='nes-su.bi3' if name=='su' else 'nes-m5.bi3'
        if name=='su':
            image,_=programmer(route,route,1136)
            images[filename]=image
        else:
            mode='release' if name=='retail-m5' else 'debug'
            old=prior['archives'][mode]
            with zipfile.ZipFile(PRIOR/old['zip']) as z:
                image=z.read('sd2snes/'+filename)
            assert digest(image)==old['files'][filename]
            b['reused_fit']=SU.name
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        if name=='retail-m5':continue
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    descriptions={'hokuto':'Town after name entry, 3150','herc':'Town command menu, 4200','dqk':'Chapter 1 castle, 4802'}
    for key,(name,crc) in GAMES.items():
        size=22280 if key=='dqk' else 21264
        spi=passed(key+'-checkpoint',f'PASS cart SPI {size//8} words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==size
        data=(OUT/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==size and data!=scene(key)
        trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert sum('visible pixels=61440' in l for l in trace)==3 and f'SAVE gameplay words={size//8}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=descriptions[key],spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            battery_bytes=8192,battery_reloaded={m:battery(key,m,data) for m in fw},
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    display={key:render(key) for key in GAMES}
    display['old_hokuto']=passed('old-hokuto','valid=0',OUT)
    assert display['old_hokuto'][-1].endswith('valid=0')
    assert 'patcherr=08' in (OUT/'old-hokuto-vsim.log').read_text(errors='replace')
    assert fields('cocoron',OUT=OUT,edition=1136)==fields('cocoron',OUT=OUT.with_name('nes-cart1134'),edition=1134)
    display['cocoron']=passed('replay-1136-cocoron','valid=1',OUT)
    display['dqj']=passed('replay-1136-dqj','valid=1',OUT)
    assert fields('dqj',OUT=OUT,edition=1136)==fields('dqj',OUT=OUT,edition='before')
    display['clip']=json.loads((OUT/'clip.json').read_bytes())
    assert len(display['clip'])==4
    mapping=json.loads((OUT/'mapping.json').read_bytes())
    for k in ('herc','dqj'):
        assert mapping[k]['regs']['0xa000']==[0,16] and mapping[k]['save_pages']==[0]
        assert max(mapping[k]['prg_pages'])==63
    for k,mode in [('dqk',3),('k12',1),('tenchi',3)]:
        assert mapping[k]['regs']['0x5100']==[mode]
        assert mapping[k]['regs']['0x5104']==[2] and mapping[k]['regs']['0x5204']==[0]
    assert mapping['dqk']['save_pages']==[0] and max(mapping['dqk']['prg_pages'])==127
    report=dict(mapping_5000_frames=mapping,edition=1136,release_timer_and_reset=True,herc_debug_cold_and_reentry=True,baseline=1135,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xaa) for m in fw},
        scope='Mesen gameplay NMI seeds, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1136')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm','nes-su.bi3'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1136.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
