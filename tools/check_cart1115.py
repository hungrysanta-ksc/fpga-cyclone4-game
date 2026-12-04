"""Exercise both ARM binaries with original and altered header controls."""
from prepare_cart1115 import OUT,PRIOR,CARTS,ARGS,rom,GAMES,Path
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify
from audit_cart1104 import audit

def headers(mode):
    menu_ids(mode,OUT,0x9d)
    m=Machine(OUT/mode/'link/src',fat16())
    for key,(name,_) in GAMES.items():
        raw=rom(key).read_bytes()
        b=CARTS[name][0]
        for fmt in (0,8):
            for flags in range(16):
                h=bytearray(raw[:16])
                h[6]=(h[6]&240)|flags
                h[7]=fmt
                h[10]=0x70 if fmt and flags&2 else 0
                assert (classify(m,bytes(h),len(raw))==b)==(flags<4),(key,h)
                if fmt:
                    h[10]=0x70 if not flags&2 else 7
                    assert classify(m,bytes(h),len(raw))!=b
        for delta in (-1,1):
            assert not classify(m,raw[:16],len(raw)+delta)
        print('PASS header',mode,key,flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):headers(mode)
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,{name:CARTS[name]},settle=name=='m4sv')
        for kind in ('resume','load','exit','turbo'):
            (OUT/(name+'-'+kind+'.log')).write_bytes((OUT/('menu-'+kind+'.log')).read_bytes())
    for folder in ('nes3','test','nes2'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=33)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)
