"""Require the screen comparisons and post-start checkpoint evidence before creating both SD roots."""
from play_cart1146 import *
from check_cart1146 import ARGS,FOLDERS
from verify_cart1146 import index,SAMPLES,SAVE,picture
from test_cart1146 import scene,pad
from check_cart1102 import reload,menu_ids
from package_cart1104 import passed,timing,programmer,digest,decode,archives
import check_cart_stage1057 as stage
import json

def verify():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    assert 'PASS MMC1 and Color Dreams' in (OUT/'variants.log').read_text()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1145.json').read_bytes())
    arm=json.loads((OUT/'arm.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    audit=[]
    for source in FOLDERS:
        file='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/file).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==101
    for board,crc in GAMES.values():
        assert any(r['crc32']==f'{crc:08x}' and r.get('board')==board and r['result']=='loader_pass' for r in audit)
    boards,images,trials,menu={},{},[],{}
    for name in CARTS:
        route=OUT/('addr-ser32' if name=='ser32' else 'fit-cd11')
        source=OUT/name
        for f in source.rglob('*'):
            if f.is_file():assert f.read_bytes()==(route/'inputs'/f.relative_to(source)).read_bytes(),f
        b=boards[name]=timing(route)
        filename='nes-'+name+'.bi3'
        assert len((route/'sram.tsv').read_bytes().splitlines())==1
        image,_=programmer(route,route,1146)
        images[filename]=image
        assert decode(image)==(route/'board.rbf').read_bytes()
        b.update(route=route.name,rbf_sha256=digest(decode(image)),board_sha256=digest(image))
        b['registers']=passed('registers-'+name,'PASS MMC1' if name=='ser32' else 'PASS Color Dreams',OUT)
        size=(1<<CARTS[name][1])+(1<<CARTS[name][2])
        b['loader']=passed('loader-'+name,f'PASS {name} {size:08x}',OUT)
        menu[name]={k:next(l for l in (OUT/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines()
                           if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    backdrop={}
    import re
    for label in ('prior-yoshi35','replay-1146-yoshi35','lastpixel-yoshi35'):
        log=(OUT/(label+'-vsim.log')).read_text(errors='replace')
        assert '# Errors: 0,' in log
        backdrop[label]=next(l for l in log.splitlines() if l.startswith('# CAPTURE '))
    assert 'valid=0 errors=0000000 patcherr=08' in backdrop['prior-yoshi35']
    assert 'PATCH y=222 mask=00' in log and 'valid=1 errors=0000000 patcherr=00' in backdrop['lastpixel-yoshi35']
    def raw(label):return int(re.search(r'raw=(\d+)',backdrop[label])[1])
    assert raw('replay-1146-yoshi35')+1==raw('lastpixel-yoshi35')
    negative=picture('yoshi35',blank_chr=True)
    assert negative['status']=='output_diff' and negative['reference_diff']==0
    assert all(p['reconstructed_mismatches']>0 for p in negative['plans'].values())
    screens={key:index(OUT,key) for key in GAMES}
    display={}
    for key,(name,crc) in GAMES.items():
        profile=screens[key]
        assert profile['paired']==(120 if key=='yoshi' else 118) and not profile['unmatched_frame_indices']
        for i in SAMPLES[key]:
            k=key+str(i)
            result=picture(k)
            assert result['status']=='match',(k,result)
            frame,buttons,pins=(OUT/(k+'-pad.txt')).read_text().split()
            assert int(frame)==i*60 and int(buttons)==pad(key,int(frame)) and pins==result['pin_sha256']
            display[k]=dict(result,buttons=int(buttons),frame=int(frame))
        sample=key+str(SAVE[key])
        size=21264
        spi=passed(sample+'-checkpoint',f'PASS cart SPI {size//8} words each way',OUT)
        assert arm[key]['menu']['menu_released'] and arm[key]['debug']==arm[key]['release']==size
        data=(OUT/(sample+'-gameplay.bin')).read_bytes()
        assert len(data)==size and data!=scene(sample)
        trace=passed(sample,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
        assert sum('visible pixels=61440' in l for l in trace)==3 and f'SAVE gameplay words={size//8}' in trace
        trials.append(dict(game=key,rom_crc32=f'{crc:08x}',scene=f'after Start, puzzle or side-scrolling stage, NMI {60*SAVE[key]}',spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=boards[name]['board_sha256'],
            battery_bytes=0,
            reloaded={m:reload(key,m,data,**ARGS) for m in fw}))
    report=dict(edition=1146,release_timer_and_reset=True,baseline=1145,archives={},arm=arm,boards=boards,menu=menu,inventory=audit,
        screen120=screens,backdrop=backdrop,blank_chr_control=negative,display=display,gameplay_roundtrips=trials,menu_board_ids={m:menu_ids(m,OUT,0xb0) for m in fw},
        scope='120s Mesen reference, sampled RTL and linked ARM checks with paired NMI pictures, native RTL SAVE/STOP/cold LOAD. Separate ARM FAT, raster and SNES menu tests. Inventory checks linked loaders only.')
    archives(report,PRIOR,OUT,prior,images,'nes-cart1146')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)|{'nes-ser32.bi3','nes-cd11.bi3'}==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
        assert all('nes-'+r['board']+'.bi3' in item['files'] for r in audit if r['result']=='loader_pass')
    (ROOT/'analysis/nes-cart1146.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':verify()
