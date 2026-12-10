"""Exercise final ARM builds and L+R menu, and recheck the installed ROM collection."""
from prepare_cart1128 import *
from check_cart1102 import linked,menu,menu_ids
from audit_cart1104 import audit

if __name__=='__main__':
    for mode in ('debug','release'):menu_ids(mode,OUT,0xa8)
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=44)
        assert all(r['prior_id']==r['header_id'] for r in rows)
