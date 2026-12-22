"""Run real linked selectors, BEGIN, STOP, mixed CHR state and menu tests."""
import json
import sys
from pathlib import Path
from zlib import crc32
from prepare_boards1317 import OUT,PRIOR,TREE,PROBES
from prepare_cart1117 import GAMES,CARTS,rom
from check_boards1312 import select,debug_first_data,check as retained
from check_boards1311 import selectors
from check_surom1085 import run,state,debug_crc,Machine,classify,fat16,drive
from check_cart1102 import menu

IMAGE='/sd2snes/nes-'+TREE+'.bi3'
BASE=PRIOR/'trial01'


def routes(arm,mode,installed,*,baseline=BASE,replacements=None):
    """Exercise the linked SD file chooser, including entries past the longer names."""
    def choose(root,raw):
        m=Machine(root/mode/'link/src',drive(raw))
        m.u.mem_map(0xe000e000,4096)
        ptr=m.sym['file_lfn']
        m.u.mem_write(ptr,b'0:/test.nes\0')
        fn,=[k for k in m.sym if k.startswith('nes_menu_select_rom')]
        assert m.call(fn,ptr)==1
        name=bytes(m.u.mem_read(m.sym['nes_board_file'],32)).split(b'\0')[0].decode()
        return m.u.mem_read(m.sym['nes_board_id'],1)[0],name
    classifier=Machine(baseline/mode/'link/src',fat16())
    accepted=changed=rejected=0
    used=set()
    for folder in ('test','nes2','nes3','nes4','nes5','nes6','fixed1'):
        for path in (Path.home()/'Downloads'/folder).glob('*.nes'):
            raw=path.read_bytes()
            if len(raw)<16:continue
            board=classify(classifier,raw[:16],len(raw))
            if not board:
                rejected+=1
                continue
            old,prior=choose(baseline,raw)
            new,current=choose(arm,raw)
            assert old==new==board
            if replacements is None:
                assert current==(IMAGE if board in (0x9f,0xa0) else prior)
            else:
                assert current==replacements.get(prior,prior)
            assert current.startswith('/sd2snes/') and current.rsplit('/',1)[1] in installed
            accepted+=1
            changed+=prior!=current
            used.add(current)
    return dict(accepted=accepted,unsupported_headers=rejected,changed=changed,images=len(used))


def headers(arm,mode):
    pair=[Machine(p/mode/'link/src',fat16()) for p in (BASE,arm)]
    count=0
    for key,(name,_) in GAMES.items():
        raw=rom(key).read_bytes()
        for i in range(4,16):
            for j in range(8):
                h=bytearray(raw[:16])
                h[i]^=1<<j
                a,b=[classify(m,bytes(h),len(raw)) for m in pair]
                assert a==b,(mode,key,i,j,a,b)
                count+=1
        h=bytearray(raw[:16])
        h[7]|=8
        h[10]=0x70 if h[6]&2 else 7
        h[11]=6
        for i in (None,8,10,11):
            test=h.copy()
            if i:test[i]^=16
            expected=0 if i else CARTS[name][0]
            assert all(classify(m,bytes(test),len(raw))==expected for m in pair)
            count+=1
    return count


def check(arm,edition=1317):
    retained(arm,edition)
    report=json.loads((arm/'checks.json').read_bytes())
    for mode in ('debug','release'):
        assert selectors(arm,mode,BASE)['ids']==report[mode]['ids']
        report[mode]['mx_headers']=headers(arm,mode)
    for key,(name,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        board=CARTS[name][0]
        assert crc32(raw)==crc
        for mode in ('debug','release'):
            select(BASE,mode,raw,board,'/sd2snes/nes-'+name+'.bi3')
            select(arm,mode,raw,board,IMAGE)
        args=dict(raw=raw,image=IMAGE,mx_v1=True)
        d=run(board,arm,1,**args,slot_replies=[bytes([board,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            d[stage]=run(board,arm,1,**args,wrong_mx_id=stage)
        assert d['bound']['held_reset'] and d['initial']['rejected_before_start']
        assert debug_crc(raw,arm,board)==1
        d['debug_first_data']=debug_first_data(arm,raw,board,IMAGE)
        report[key]=d
        print('PASS',key,flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))


def saves(arm,key,data):
    assert len(data)==17168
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
        elif task=='menu':menu(core,[TREE],settle=False,client_root=PROBES)
        else:raise ValueError(task)
