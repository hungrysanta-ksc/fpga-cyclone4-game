"""Only package both boards after the independent save, replay and display checks."""
import json
from verify_cart1160 import summary, OUT, PRIOR, RAM, Path
from scene_cart1160 import scene, rom
from package_cart1104 import archives, passed, programmer, decode, digest
from check_cart_state1059 import state
from compare_cart120 import render
from verify_cart1151 import regression
import check_cart_stage1057 as stage
from zlib import crc32

ROOT=Path(__file__).resolve().parents[1]

def proof(tag,firmware):
    key=tag+'30'
    ident,name=(185,'m5p') if tag=='z2' else (184,'m5g')
    crc=crc32(rom(tag).read_bytes())
    trace=passed(key,'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
    assert len([l for l in trace if 'visible pixels=61440' in l])==3
    passed('admit-'+tag,'PASS 1153 live capture and retirement',OUT)
    saved=(OUT/(key+'-gameplay.bin')).read_bytes()
    start=scene(tag,key)
    assert len(saved)==len(start) and saved!=start
    assert saved[97*8:225*8]!=bytes(1024)
    expected=(OUT/'following'/(key+'.trace')).read_bytes().split(b'\n',1)[1]
    ex_start=4384+RAM[tag]+12+262144
    ex_differences=sum(x!=y for x,y in zip(saved[97*8:225*8],expected[ex_start:ex_start+1024]))
    if tag=='gaiden':
        assert 'reg=5203 value=66' in (OUT/(key+'-vsim.log')).read_text(errors='replace')

    pattern=saved[1800:263944]
    following=(OUT/'following'/(key+'.trace')).read_bytes().split(b'\n',1)[1]
    offset=4384+RAM[tag]+12
    assert pattern==following[offset:offset+262144]
    picture=render(OUT,key,1160,OUT,{name:(ident,20,18,1)},(name,crc),pattern)
    (OUT/(tag+'-picture.json')).write_text(json.dumps(picture,indent=2))
    assert picture['status']=='match',picture
    loaded={}
    for mode in firmware:
        payload=state(ident,crc,1048576,len(saved),root=OUT,mode=mode,battery_bytes=RAM[tag],
                      has_battery=True,gameplay=saved)
        assert payload==saved
        loaded[mode]=digest(payload)
    return dict(game=tag,scene='NMI 1800, '+('board map' if tag=='z2' else 'dialogue'),rom_crc32=f'{crc:08x}',
                exram_changes_to_next_nmi=ex_differences,saved_bytes=len(saved),saved_sha256=digest(saved),trace=trace,continued=True,cold_load=True,
                compared_pixels=61440,cpu_fetches=64,firmware=firmware,reloaded=loaded,display=picture)

def main():
    result=summary()
    assert result.pop('gameplay_roundtrip')
    result.pop('sd_archives')
    prior=json.loads((ROOT/'analysis/nes-cart1159.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in ('debug','release')}
    result.update(archives={},gameplay_roundtrips=[],baseline=1159)
    images={}
    for tag,name in [('gaiden','m5g'),('z2','m5p')]:
        entry=result['boards'][tag]
        assert 'quartus' in entry and 'failure' not in entry
        trial=proof(tag,fw)
        fit=OUT/entry['fit']
        image,info=programmer(fit,fit,1160)
        assert info['rbf_sha256']==entry['quartus']['rbf_sha256']
        assert decode(image)==(fit/'board.rbf').read_bytes()
        images['nes-'+name+'.bi3']=image
        trial['board_sha256']=digest(image)
        result['gameplay_roundtrips'].append(trial)
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    result['release_timer_and_reset']=True
    result['legacy_matches']=regression(OUT)
    archives(result,PRIOR,OUT,prior,images,'nes-cart1160')
    for mode,pack in result['archives'].items():
        before=prior['archives'][mode]['files']
        assert pack['files'].keys()==before.keys()|images.keys()
        assert [k for k in before if pack['files'][k]!=before[k]]==['firmware.stm']
        assert not any('restore' in k.lower() or k.lower().endswith(('.nes','.sav','.nsv')) for k in pack['files'])
    (ROOT/'analysis/nes-cart1160.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())

if __name__=='__main__':main()
