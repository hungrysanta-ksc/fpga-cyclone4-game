from play_cart1143 import *
from check_cart1102 import linked,menu,menu_ids
from check_cart1142 import FOLDERS
from test_nes_compat1125 import check
from audit_cart1104 import audit
import subprocess,json
import check_cart_stage1057 as stage

def verify():
    stage.OUT=OUT
    stage.long_run()
    stage.reset_exit()
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0xab)
    linked(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)
    menu(OUT,['b16e'],settle=True)
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/nes_compat.py'),'--edition','1143'],check=True)
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=47)
        assert all(r['prior_id']==r['header_id'] for r in rows)
    check(1143)
if __name__=='__main__':verify()
