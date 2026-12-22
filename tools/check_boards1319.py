"""Check the linked launch protocol, menu and 1317/1319 slot interchange."""
import json
import sys
from zlib import crc32
from prepare_boards1319 import OUT,PRIOR,TREE,PROBES
from play_boards1319 import GAMES,CARTS,rom
from check_boards1312 import select,debug_first_data
from check_boards1317 import check as retained,routes as compare_routes
from check_surom1085 import run,state,debug_crc,Machine,classify,fat16
from check_cart1102 import menu

IMAGE='/sd2snes/nes-'+TREE+'.bi3'
BASE=PRIOR/'trial01'


def routes(arm,mode,installed):
    names={'/sd2snes/nes-'+n+'.bi3':IMAGE for n in CARTS}
    return compare_routes(arm,mode,installed,baseline=BASE,replacements=names)


def check(arm,edition=1319):
    retained(arm,edition)
    report=json.loads((arm/'checks.json').read_bytes())
    for mode in ('debug','release'):
        pair=[Machine(p/mode/'link/src',fat16()) for p in (BASE,arm)]
        count=0
        for key in GAMES:
            raw=rom(key).read_bytes()
            for bit in range(32,128):
                h=bytearray(raw[:16])
                h[bit//8]^=1<<(bit%8)
                a,b=[classify(m,bytes(h),len(raw)) for m in pair]
                assert a==b,(mode,key,bit,a,b)
                count+=1
        report[mode]['mt_headers']=count
    for key,(name,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        board=CARTS[name][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            old='m4h' if edition in (1321,1322) else 'm4t' if edition==1320 and name!='m4sc' else name
            select(BASE,mode,raw,board,'/sd2snes/nes-'+old+'.bi3')
            select(arm,mode,raw,board,IMAGE)
        args=dict(raw=raw,image=IMAGE,mt_v1=edition==1319)
        d=run(board,arm,1,**args,slot_replies=[bytes([board,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(board,arm,1,**args,wrong_mt_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,board)==1
        d['debug_first_data']=debug_first_data(arm,raw,board,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))


def saves(arm,key,data):
    assert len(data)==21264
    name,crc=GAMES[key]
    raw=rom(key).read_bytes()
    for mode in ('debug','release'):
        for src,dst in ((BASE,arm),(arm,BASE)):
            assert state(CARTS[name][0],crc,len(raw)-16,len(data),root=src,
                         restore_root=dst,mode=mode,has_battery=bool(raw[6]&2),gameplay=data)==data


if __name__=='__main__':
    arm,core=[OUT/k for k in sys.argv[1:3]]
    for task in sys.argv[3:]:
        if task=='check':check(arm)
        elif task=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(task)
