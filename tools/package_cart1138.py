"""Match the tested cartridge images and gameplay states to both SD roots."""
import csv, json
from play_cart1138 import ROOT, OUT, PRIOR, CARTS, GAMES, ARGS, rom
from test_cart1138 import scene
from check_cart1102 import reload, menu_ids
from check_cart1138 import FOLDERS
import check_cart_stage1057 as stage
from package_cart1104 import passed, timing, programmer, digest, decode, archives
from package_cart1113 import compare_picture
from plan_cart1106 import fields, execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed('replay-1138-'+key,'PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1'),replay
    parts=fields(key,OUT=OUT,edition=1138)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    stats=sprites(key,parts)
    pattern=rom(key).read_bytes()[16+2**18:]
    assert len(pattern)==2**18
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    n,diff=compare_picture(OUT,key)
    assert n==57344
    edge=None
    if key=='wood':
        writes=[list(map(int,l.split())) for l in (OUT/'wood-mask.trace').read_text().splitlines()]
        assert [f for f,y,x,v in writes]==list(range(1800,1891))
        assert {y for f,y,x,v in writes}=={215,216} and all(not v for f,y,x,v in writes)
        assert all(a[1]!=b[1] for a,b in zip(writes,writes[1:]))
        off=next((int(y,16),int(x,16)) for _,bits,y,x,c in
                 (l.split() for l in (OUT/'wood-pins.txt').read_bytes().splitlines())
                 if not int(bits[-201:-193],2)&24)
        edge=dict(reference_disable_writes=writes,rtl_disable=off)
        assert off[0] in (215,216) and 200<=off[1]<=225
        # Keep every discrepancy in the report. Only the observed bottom
        # border may be green instead of blank on this reference frame.
        if diff:
            assert diff==[(x,215,b'19','0x0') for x in range(213,256)],diff[:8]
            assert off[0]==216
    else:
        assert not diff,(key,len(diff),diff[:8])
    from PIL import Image
    def picture(path):
        with Image.open(path/(key+'.png')) as im:
            return im.convert('RGB').crop((0,8,256,232)).tobytes()
    before,after=picture(OUT),picture(OUT/'following')
    changed=sum(before[i:i+3]!=after[i:i+3] for i in range(0,len(before),3))
    return dict(sprites=stats,bottom_edge=edge,changed_reference_pixels=changed,reference_pixels=n,reference_differences=[[x,y,c.decode(),v] for x,y,c,v in diff],
                planner=plans,replay=replay)


def sprites(key,parts,*,root=OUT,edition=1138):
    # Rebuild each scanline directly from pattern fetches. The owner
    # list must already be in primary order before compacting.
    from collections import defaultdict
    seen=defaultdict(list)
    transient={}
    fragments=0
    for line in (root/f'replay-{edition}-{key}-vsim.log').read_text(errors='replace').splitlines():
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
    return dict(rank_fragments=fragments,objects=len(parts[2]),fetched_rows=sum(map(len,seen.values())),peak=max(map(len,seen.values())))

def battery(key,mode,data):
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
    for key,n in [('dec',1800),('wood',1800)]:
        pair=(OUT/(key+'-raw.trace')).read_bytes().split(b'END_FIRST_NMI')
        assert len(pair)==2
        for i,base in enumerate([OUT,OUT/'following']):
            assert pair[i].startswith(f'{n+i} '.encode())
            assert pair[i]==(base/(key+'.trace')).read_bytes()
            assert pair[i].endswith((base/(key+'.png')).read_bytes())
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1137.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==89
    assert {r['crc32'] for r in audit if r['prior_id']!=r['header_id']}=={f'{crc:08x}' for _,crc in GAMES.values()}
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    for name,route in [('m4lv',OUT/'fit-m4lv')]:
        source=OUT/'m4lv'
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        with (route/'sram.tsv').open() as trace:
            rows=list(csv.DictReader(trace,delimiter='\t'))
        assert not rows and "assign RAM_ADDR=0;assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;" in (source/'fxpak_nes_screen137_top.sv').read_text()
        b['external_sram']='unused'
        filename='nes-m4lv.bi3'
        image,_=programmer(route,route,1138)
        images[filename]=image
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    b['registers']=passed('registers-m4lv','PASS MMC3 PRG mask',OUT)
    b['loader']=passed('loader-m4lv','PASS m4lv 00080000',OUT)
    descriptions={'dec':'Motorcycle, stage 1, frame 1800','wood':'Round 1, active puzzle, frame 1800'}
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
            battery_bytes=8192 if key=='wood' else 0,
            battery_reloaded={m:battery(key,m,data) for m in fw} if key=='wood' else {},
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    display={key:render(key) for key in GAMES}
    report=dict(edition=1138,release_timer_and_reset=True,baseline=1137,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xaa) for m in fw},
        scope='Same-boot Mesen NMI 1800 and reference 1801, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1138')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)|{'nes-m4lv.bi3'}==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1138.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
