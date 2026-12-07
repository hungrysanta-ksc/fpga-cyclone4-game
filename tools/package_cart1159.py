"""Gate both 1159 archives on actual saved gameplay, final ARM and unchanged SU."""
import json
from play_cart1159 import OUT,PRIOR,ROOT,CARTS,GAMES,ARGS
from check_cart1102 import reload,menu_ids
from check_cart1159 import FOLDERS
from compare_cart120 import index,render
from test_cart1102 import seed
from package_cart1104 import passed,digest,archives
from verify_cart1151 import regression
import check_cart_stage1057 as stage

MODES=('debug','release')

def battery_regression():
    from play_cart1136 import rom as original
    from check_cart_state1059 import state
    from zlib import crc32
    raw=original('hokuto').read_bytes()
    assert raw[6]&2
    return {m:state(0x8f,crc32(raw),len(raw)-16,21264,root=OUT,mode=m,has_battery=True) for m in MODES}

def main():
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    assert 'PASS volatile SUROM variants' in (OUT/'variants.log').read_text()
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    prior=json.loads((ROOT/'analysis/nes-cart1158.json').read_bytes())
    su=json.loads((ROOT/'analysis/nes-cart1136.json').read_bytes())['boards']['su']
    for mode in MODES:
        assert prior['archives'][mode]['files']['nes-su.bi3']==su['board_sha256']
    original=OUT.with_name('nes-cart1136')/'su'
    for p in original.rglob('*'):
        if p.is_file():assert p.read_bytes()==(OUT/'su'/p.relative_to(original)).read_bytes()
    audit=[]
    for source in FOLDERS:
        name='audit.json' if source=='test' else 'audit-'+source+'.json'
        audit.extend(dict(r,source=source) for r in json.loads((OUT/name).read_bytes()))
    assert len(audit)==116 and sum(r['result']=='loader_pass' for r in audit)==111
    menus={k:next(l for l in (OUT/f'su-menu-{k}.log').read_text(errors='replace').splitlines() if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    live=passed('jesus90','PASS SAVE STOP cold LOAD',OUT)
    saved=(OUT/'jesus90-gameplay.bin').read_bytes()
    assert len(saved)==21264
    trial=dict(game='jesus',scene='Command selection, frame 5400',continued=True,cold_load=True,saved_bytes=len(saved),saved_sha256=digest(saved),
        compared_pixels=61440,cpu_fetches=64,trace=live,board_sha256=su['board_sha256'],
        firmware={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in MODES},
        reloaded={m:reload('jesus',m,saved,**ARGS) for m in MODES})
    assert [r['crc32'] for r in audit if r['header_id']!=r['prior_id']]==['7b93a2a4']
    ref=index(OUT,'jesus')
    assert not ref['unmatched_frame_indices']
    pictures={}
    for i in (1,12,90):
        k=f'jesus{i}'
        pattern=seed(k,OUT=OUT/'following')[784:8976]
        if i==90:assert pattern==saved[784:8976]
        pictures[k]=render(OUT,k,1159,OUT,CARTS,GAMES['jesus'],pattern)
        assert pictures[k]['status']=='match',pictures[k]
    sizing={}
    for tag,ram in [('z2',16384),('gaiden',8192)]:
        d=json.loads((OUT/(tag+'.json')).read_bytes())
        assert d['registers_and_chr_kib_pages']['2007']==list(range(256))
        sizing[tag]=dict(survey=d,prototype=passed(tag+'-wide','PASS wide SPI',OUT),battery=ram)
    out=dict(edition=1159,baseline=1158,archives={},boards={'su':su},reuse=1136,inventory=audit,menu={'su':menus},
        arm=json.loads((OUT/'arm.json').read_bytes()),menu_board_ids={m:menu_ids(m,OUT,0xb8) for m in MODES},
        release_timer_and_reset=True,gameplay_roundtrips=[trial],display=pictures,reference=ref,
        spi=passed('checkpoint','PASS cart SPI',OUT),legacy_matches=regression(OUT),battery_regression=battery_regression(),mmc5_sizing=sizing,
        scope='Unmodified 1136 SU board. Mesen reference, selected NMI RTL replays and final ARM. Large MMC5 SPI boundary prototype is not shipped.')
    archives(out,PRIOR,OUT,prior,{},'nes-cart1159')
    for mode,item in out['archives'].items():
        before=prior['archives'][mode]['files']
        assert before.keys()==item['files'].keys()
        assert [n for n in before if item['files'][n]!=before[n]]==['firmware.stm']
        assert not any('restore' in n.lower() or n.lower().endswith(('.nes','.sav','.nsv')) for n in before)
    (ROOT/'analysis/nes-cart1159.json').write_bytes((json.dumps(out,indent=2)+'\n').encode())
if __name__=='__main__':main()
