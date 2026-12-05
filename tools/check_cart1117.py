"""Linked loaders, header rejection, battery state, cold reload and menu checks."""
from prepare_cart1117 import *
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify
from audit_cart1104 import audit

def check(mode):
    menu_ids(mode,OUT,0xa1)
    for k,(name,_) in GAMES.items():
        d=rom(k).read_bytes()
        m=Machine(OUT/mode/'link/src',drive(d))
        m.u.mem_map(0xe000e000,4096)
        m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
        assert m.call('nes_menu_select_rom',0x0807fc00)==1
        b=CARTS[name][0]
        assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==b
        assert m.u.mem_read(m.sym['nes_cart_battery'],1)[0]==d[6]&2
        assert classify(m,d[:16],len(d))==b
        for i in range(4,16):
            for mask in (1,2,4,8,16,32,64,128):
                h=bytearray(d[:16]);h[i]^=mask
                allowed=(i==6 and mask in (1,2) or i==8 and mask==1) if k!='moon' else i==15 and mask==1
                assert (classify(m,bytes(h),len(d))==b)==allowed,(k,i,mask,h)
        for delta in (-1,1):assert not classify(m,d[:16],len(d)+delta)
        h=bytearray(d[:16])
        h[7]|=8
        h[10]=0x70 if h[6]&2 else 7
        h[11]=6
        assert classify(m,bytes(h),len(d))==b
        for i in (8,10,11):
            bad=h.copy()
            bad[i]^=16
            assert not classify(m,bytes(bad),len(d))
        print('PASS header',mode,k,flush=True)
if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS,state_size=17168)
    for name in CARTS:
        menu(OUT,{name:CARTS[name]},settle=False)
        for kind in ('resume','load','exit','turbo'):
            (OUT/(name+'-'+kind+'.log')).write_bytes((OUT/('menu-'+kind+'.log')).read_bytes())
    for folder in ('nes3','test','nes2'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=37)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)
