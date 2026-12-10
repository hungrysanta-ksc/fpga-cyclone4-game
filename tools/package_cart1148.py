"""Require the screen comparisons and post-start checkpoint evidence before creating both SD roots."""
from play_cart1148 import *
from check_cart1148 import ARGS,FOLDERS
from verify_cart1148 import index,SAMPLES,SAVE,picture
from test_cart1148 import scene,pad
from check_cart1102 import reload,menu_ids
from package_cart1104 import passed,timing,programmer,digest,decode,archives
import check_cart_stage1057 as stage
import json

def verify():
    verify_vrc(1148,PRIOR,ARGS,SAMPLES,SAVE,picture,scene,pad,
               routes={'v23s':'route-v23s','v23l':'carry-v23l'},variant='VRC4e',
               offsets=(0,4,8,12),control='crisis16',expected=105,end=0xb3,paired={'paro':119})

def verify_boards(edition,PRIOR,ARGS,SAMPLES,SAVE,picture,scene,pad,*,routes,variant,offsets,control,expected,end,paired,wiring=None,register_pages=None,mmc5_ram=False,reference=None,replace_images=(),banked_chr=False,mmc5_rom=False):
    OUT,CARTS,GAMES=ARGS['OUT'],ARGS['CARTS'],ARGS['GAMES']
    reference=reference or OUT
    assert set(routes)==set(CARTS)
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    assert f'PASS {variant}' in (OUT/'variants.log').read_text()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/f'analysis/nes-cart{edition-1}.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==expected
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    for name in CARTS:
        route=OUT/routes[name]
        source=OUT/name
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        filename='nes-'+name+'.bi3'
        if mmc5_ram:
            import csv
            with (route/'sram.tsv').open() as trace:
                rows=list(csv.DictReader(trace,delimiter='\t'))
            corners=sorted({r['corner'] for r in rows})
            assert len(corners)==3
            for corner in corners:
                assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                    ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
            b['sram_corners']=corners
        else:
            assert len((route/'sram.tsv').read_bytes().splitlines())==1
        image,_=programmer(route,route,edition)
        images[filename]=image
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        b['registers']=passed('registers-'+name,'PASS MMC5' if mmc5_ram or mmc5_rom else 'PASS VRC',OUT)
        if not (mmc5_ram or mmc5_rom):assert any('341 phases' in l for l in b['registers'])
        size=(1<<CARTS[name][1])+(0 if mmc5_ram else 1<<CARTS[name][2])
        b['loader']=passed('loader-'+name,f'PASS {name} {size:08x}',OUT)
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    negative=picture(control,blank_chr=True)
    assert negative['status']=='output_diff' and negative['reference_diff']==0
    assert all(p['reconstructed_mismatches']>0 for p in negative['plans'].values())
    screens={key:index(reference,key) for key in GAMES}
    display={}
    ports={}
    import struct
    from collections import Counter
    for game in GAMES:
        writes=Counter(a for _,a,_ in struct.iter_unpack('<HHB',(reference/(game+'.ports')).read_bytes()))
        regs={f'{a:04x}':n for a,n in sorted(writes.items()) if a>=0x8000}
        if mmc5_ram or mmc5_rom:
            assert {0x5100,0x5127 if banked_chr else 0x5104,0x5115} | ({0x5130} if mmc5_rom else {0x5117}) <= writes.keys()
            ports[game]=dict(registers={f'{a:04x}':n for a,n in writes.items() if a<0x5c00},
                             ram_writes=sum(n for a,n in writes.items() if a>=0x5c00))
            continue
        pages=register_pages or {bank:offsets for bank in range(11,15)}
        assert all(f'{bank:01x}00{off:x}' in regs for bank,lanes in pages.items() for off in lanes)
        assert all(f'f00{off:x}' in regs for off in offsets[:3])
        ports[game]=dict(registers=regs,ram_writes=sum(n for a,n in writes.items() if a<0x8000))

    for key,(name,crc) in GAMES.items():
        profile=screens[key]
        assert profile['paired']==paired.get(key,120) and not profile['unmatched_frame_indices']
        for i in SAMPLES[key]:
            k=key+str(i)
            result=picture(k)
            assert result['status']=='match',(k,result)
            source=OUT if i==SAVE[key] else reference
            frame,buttons,pins=(source/(k+'-pad.txt')).read_text().split()
            assert int(frame)==i*60 and int(buttons)==pad(key,int(frame)) and pins==result['pin_sha256']
            display[k]=dict(result,buttons=int(buttons),frame=int(frame))
        sample=key+str(SAVE[key])
        size=79624 if banked_chr else 22280 if mmc5_ram or mmc5_rom else 21264
        spi=passed(sample+'-checkpoint',f'PASS cart SPI {size//8} words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==size
        data=(OUT/(sample+'-gameplay.bin')).read_bytes()
        assert len(data)==size and data!=scene(sample)
        trace=passed(sample,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert sum('visible pixels=61440' in l for l in trace)==3 and f'SAVE gameplay words={size//8}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=f'after Start, stage gameplay, NMI {60*SAVE[key]}',spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            battery_bytes=8192 if (mmc5_ram or mmc5_rom) and not banked_chr else 0,
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
        if (mmc5_ram or mmc5_rom) and not banked_chr:
            from package_cart1136 import battery
            trials[-1]['sram']={m:battery(key,m,data,**ARGS) for m in fw}
    report=dict(edition=edition,release_timer_and_reset=True,baseline=edition-1,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        screen120=screens,ports=ports,blank_chr_control=negative,display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,end) for m in fw},
        scope='120s Mesen reference, sampled RTL and linked ARM checks with paired NMI pictures, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    if wiring:report["wiring"]=wiring()
    archives(report,PRIOR,OUT,prior,images,f'nes-cart{edition}')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)|set(images)==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm',*replace_images}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/f'analysis/nes-cart{edition}.json').write_text(json.dumps(report,indent=2)+'\n')

verify_vrc=verify_boards

if __name__=='__main__':verify()
