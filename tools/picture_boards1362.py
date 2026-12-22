# SPDX-License-Identifier: MIT
"""Compare final display plans, including the translated water rows, and consumer ACKs."""
import json
from play_boards1362 import *
from compare_cart120 import render,compare_picture
from consumer_galaga1310 import run
from plan_cart1106 import fields
from wire_galaga1304 import Machine,palette,blocks

WATER=['tmnt450','tmnt480','tmnt540']
OTHER=['tmnt300',*WATER,'tmnt600','tmnt720']
KEYS=[*four.SCENES,*OTHER,'tiny221']

def source(root,k):
    if k in ('tiny221','gradius17','tmnt50'):
        return root,1362 if k=='tiny221' else 1349
    return root,1362

def screen(arm,root,k):
    ref=FOUR.parent
    game=SCENES.get(k,'tmnt')
    cfg=GAMES[game]
    name,crc=cfg
    path=CAP if game=='tiny2' else ref
    (root/'following').mkdir(exist_ok=True)
    shutil.copyfile(path/'following'/(k+'.png'),root/'following'/(k+'.png'))
    raw=rom(game).read_bytes()
    src,edition=source(root,k)
    pic=render(src,k,edition,arm,CARTS,cfg,raw[16+(1<<CARTS[name][1]):])
    print(k,pic['status'],pic.get('reference_diff'),flush=True)
    assert pic['status'] in ('match','reference_diff')
    if game=='tiny2':
        before=json.loads((REPO/'analysis/nes-cart1150.json').read_bytes())['display'][k]
    else:
        before=json.loads((REPO/'analysis/nes-boards1350.json').read_bytes())['pictures'][k]
        assert fields(k,OUT=root,edition=edition)==fields(k,OUT=ref,edition=1350)
        assert compare_picture(root,k)==compare_picture(ref,k)
    assert pic['pin_sha256']==before['pin_sha256']
    assert pic['reference_diff']==before['reference_diff']
    assert pic['plans']['debug']==pic['plans']['release']
    assert all(v['reconstructed_pixels']==57344 and not v['reconstructed_mismatches'] for v in pic['plans'].values())
    return pic

def ack(arm,root,game,keys):
    samples=[fields(k,OUT=root,edition=source(root,k)[1]) for k in keys]
    board=CARTS[GAMES[game][0]][0]
    report={}
    for mode in ('debug','release'):
        for tag,fw,tree in [('prior',BASE,SEVEN if game=='tiny2' else FOUR),('merged',arm,root/TREE)]:
            layout=Machine(fw/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            stream=[blocks(p,generation=g,wide=False) for g,p in enumerate(samples,1)]
            label=mode+'-'+tag
            folder=root/'cpu'/keys[0]/label
            tests=run(fw,mode,stream,layout,folder,board=board,sink=tree/'sink-program.hex')
            assert all(t['packets'] and 'seal' in t['clocks'] for t in tests)
            final=[list(map(int,s.split()[1:])) for s in (folder/'events').read_text().splitlines() if s.startswith('final ')]
            assert [r[2] for r in final]==[1,2,3] and all(225<=r[1]<=261 for r in final)
            report[label]=dict(final=final,packets=[t['packets'] for t in tests])
        print(keys[0],mode,report[mode+'-merged']['final'],flush=True)
        assert report[mode+'-prior']==report[mode+'-merged']
    return report

if __name__=='__main__':
    arm,root=[OUT/k for k in sys.argv[1:3]]
    for key in sys.argv[3:] or KEYS:
        pic=screen(arm,root,key)
        record=dict(picture=pic)
        if key in SAMPLES.values():
            record['ack']=ack(arm,root,SCENES[key],[key]*3)
        if key==WATER[0]:record['ack']=ack(arm,root,'tmnt',WATER)
        (arm/(key+'-picture.json')).write_text(json.dumps(record,indent=2))
