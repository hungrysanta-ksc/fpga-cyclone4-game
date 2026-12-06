from compare_cart120 import index,render
from play_cart1144 import *
import play_cart1143 as control
def old_test():
    # Select a return to a previous layout. Bind both the seed and successor.
    scan=index(OUT,'z3')
    assert 30 in scan['revisited']
    for folder in ('','following'):
        assert (OUT/folder/'z330.trace').read_bytes()==(PRIOR/folder/'f1800.trace').read_bytes()
    pattern=rom('z3').read_bytes()[16+262144:]
    def check(edition,link):
        return render(PRIOR,'f1800',edition,link,control.CARTS,control.GAMES['z3'],pattern)
    before=check(1143,control.PRIOR)
    rejected=check('fixed',control.PRIOR)
    now=check('fixed',OUT)
    assert before['status']=='capture_rejected' and 'errors=0000800' in before['capture']
    assert rejected['status']=='planner_rejected' and all(p['error']==5 for p in rejected['plans'].values())
    assert now['status'] in ('match','reference_diff')
    return dict(screen=scan,frame=1800,previous_capture=before,previous_arm=rejected,current=now)
def picture(key,*,blank_chr=False):
    game=key.rstrip('0123456789')
    entry=GAMES[game]
    pattern=rom(game).read_bytes()[16+(1<<CARTS[entry[0]][1]):]
    if blank_chr:pattern=bytes(len(pattern))
    return render(OUT,key,1144,OUT,CARTS,entry,pattern)
if __name__=='__main__':
    for key in sys.argv[1:]:
        a=old_test()['current'] if key=='z3' else picture(key)
        print(key,str(a)[:600],flush=True)
