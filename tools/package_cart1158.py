"""ARM-only revision. Retain all installed FPGA images byte for byte."""
from verify_cart1158 import *
from test_cart1154 import SAMPLES
from compare_cart120 import render
from prepare_cart1158 import ROOT
from package_cart1104 import passed,digest,archives
from package_cart1136 import battery
from check_cart1102 import menu_ids
from verify_cart1151 import regression
from check_cart1158 import FOLDERS
from decode_cart1155 import decode
from package_cart1113 import compare_picture
import check_cart_stage1057 as stage

def capture(key):
    if key!='slot':
        following=(OUT/f'n{int(key[1:])+1}.trace').read_bytes()
        (OUT/'following').mkdir(exist_ok=True)
        (OUT/'following'/(key+'.png')).write_bytes(following[following.index(b'\x89PNG'):])
    log=(OUT/f'replay-1158-{key}-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log and 'valid=1 errors=0000000' in log
    data=fields(key,OUT=OUT,edition=1158)
    expected=pixels(OUT,key)
    pair=verify(data,expected)
    assert pair['new']['valid'] and not pair['new']['reconstructed_mismatches']
    if key!='slot':
        n,diff=compare_picture(OUT,key)
        pair.update(reference_pixels=n,reference_diff=len(diff),lines=sorted(set(y for _,y,*_ in diff)))
        assert n==57344 and not diff,(key,len(diff))
    return pair

def guards():
    b=fields('slot',OUT=OUT,edition=1158)
    cases={}
    for y in (8,3):
        t=b[1].copy()
        t[y]=t[y-1]
        r=verify([b[0],t,*b[2:]],pixels(OUT,'slot'))
        assert r['new']['valid'] and not r['new']['reconstructed_mismatches']
        if y==8:assert r['old']['groups']==r['new']['groups']==32
        else:assert r['old']['error']==5 and not r['old']['plans']
        cases[str(y)]=r
    # Never alias palette epochs to force the frame into 32 rows.
    b[5]*=2
    b[4]=[r|((y&1)<<44) if not r>>49 else r for y,r in enumerate(b[4])]
    negative=verify(b)
    assert all(v['error']==5 and not v['valid'] and not v['plans'] for v in negative.values())
    cases['separate_palettes']=negative
    return cases

def main():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    assert 'PASS MMC5-512x512 variants' in (OUT/'variants.log').read_text()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1157.json').read_bytes())
    for p in (PRIOR/'m5z').rglob('*'):
        if p.is_file():assert p.read_bytes()==(OUT/p.relative_to(PRIOR)).read_bytes()
    audit=[]
    for source in FOLDERS:
        name='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/name).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==110
    menus={k:next(l for l in (OUT/f'm5z-menu-{k}.log').read_text(errors='replace').splitlines() if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    live=passed('slot','PASS SAVE STOP cold LOAD',OUT)
    saved=(OUT/'slot-gameplay.bin').read_bytes()
    assert len(saved)==22280
    trial=dict(game='zrev',scene='1b-battle',continued=True,cold_load=True,saved_bytes=len(saved),saved_sha256=digest(saved),
        compared_pixels=61440,cpu_fetches=64,trace=live,board_sha256=prior['boards']['m5z']['board_sha256'],
        firmware={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in MODES},
        reloaded={m:reload('zrev',m,saved,**ARGS) for m in MODES},
        sram={m:battery('zrev',m,saved,**ARGS) for m in MODES})
    slots={m:real_slot(m) for m in MODES}
    assert len(set(slots.values()))==1
    runs={e:decode((SLOT.parent/f'nes-frame-debug{e}.bin').read_bytes()) for e in (1156,1157)}
    assert runs[1157]['frames']==2803 and runs[1157]['last_ack_ms']==120640
    ref={}
    for i in SAMPLES:
        k='zrev'+str(i)
        ref[k]=render(REF,k,1154,OUT,CARTS,GAMES['zrev'],rom('zrev').read_bytes()[524304:])
        assert ref[k]['status']=='match'
    out=dict(edition=1158,baseline=1157,archives={},boards=prior['boards'],inventory=audit,menu={'m5z':menus},
        arm=json.loads((OUT/'arm.json').read_bytes()),menu_board_ids={m:menu_ids(m,OUT,0xb8) for m in MODES},
        release_timer_and_reset=True,gameplay_roundtrips=[trial],physical_slot=slots,display=ref,
        legacy_matches=regression(OUT),profiles=runs,pressure=pressure(),boundary=guards(),
        battle={k:capture(k) for k in ('slot','n5940','n7200')},
        scope='1157 FPGA reused. Actual slot RTL reload and sampled mapper/CPU/PPU scenes from a Mesen replay. Repeated fine rows are directed inputs, not captured at failure.')
    archives(out,PRIOR,OUT,prior,{},'nes-cart1158')
    for mode,item in out['archives'].items():
        before=prior['archives'][mode]['files']
        assert before.keys()==item['files'].keys()
        assert [n for n in before if item['files'][n]!=before[n]]==['firmware.stm']
        assert not any('restore' in n.lower() or n.lower().endswith(('.nes','.sav','.nsv')) for n in before)
    (ROOT/'analysis/nes-cart1158.json').write_bytes((json.dumps(out,indent=2)+'\n').encode())
if __name__=='__main__':main()
