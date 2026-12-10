"""Linked loaders, header rejection, battery state, cold reload and menu checks."""
from prepare_cart1123 import *
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify
from audit_cart1104 import audit

def check(mode):
    menu_ids(mode,OUT,0xa6)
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
        for i in (4,5,6,7,8,9,10,11):
            for mask in (1,2,4,8,16,32,64,128):
                h=bytearray(d[:16]);h[i]^=mask
                assert classify(m,bytes(h),len(d))!=b,(k,i,mask,h)
        for delta in (-1,1):assert not classify(m,d[:16],len(d)+delta)
        h=bytearray(d[:16]);h[7]=8;h[11]=7
        for sub in (0,1,2,3):
            h[8]=sub<<4
            assert classify(m,h,len(d))==(b if sub in (0,2) else 0)
        h[8]=32
        for idx,v in ((10,7),(11,0),(11,6),(11,8),(6,d[6]|2)):
            bad=h.copy();bad[idx]=v
            assert not classify(m,bad,len(d))
        print('PASS header',mode,k,flush=True)
if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,{name:CARTS[name]},settle=False)
        for kind in ('resume','load','exit','turbo'):
            (OUT/(name+'-'+kind+'.log')).write_bytes((OUT/('menu-'+kind+'.log')).read_bytes())
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=42)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)
