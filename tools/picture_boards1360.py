# SPDX-License-Identifier: MIT
from replay_boards1360 import T,rom,OUT
from play_boards1359 import CARTS
from compare_cart120 import render,compare_picture
from plan_cart1106 import fields
import sys,json,shutil
def picture(root,fw,k):
    (root/'following').mkdir(exist_ok=True)
    target=T/(k[0]+str(1+int(k[1:] or '0'))+'.png')
    shutil.copyfile(target,root/'following'/(k+'.png'))
    cfg=('ex5s',0x7cc9c669)
    result=render(root,k,1359 if root.name=='base' else 1360,fw,{'ex5s':CARTS['m5g']},cfg,rom('castle').read_bytes()[16+262144:])
    if 'reference_diff' not in result:result['reference_diff']=len(compare_picture(root,k)[1])
    print(k,result['capture'],result['status'],result['reference_diff'],result.get('plans',{}).get('debug'),flush=True)
    folder=T/'before' if fw==OUT/'arm01' else fw
    folder.mkdir(exist_ok=True)
    (folder/(k+'-picture.json')).write_text(json.dumps(result,indent=2))

def consume(root,fw,parts):
    from consumer_galaga1310 import run
    from wire_galaga1304 import Machine,palette,blocks
    evidence={}
    for mode in ('debug','release'):
        layout=Machine(fw/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        stream=[blocks(data,wide=True,generation=g) for g,data in enumerate(parts,1)]
        dest=root/'cpu'/mode
        results=run(fw,mode,stream,layout,dest,board=0x9c,sink=root/'x5u/sink-program.hex')
        assert all(r['packets'] and 'seal' in r['clocks'] for r in results)
        events=[list(map(int,s.split()[1:])) for s in (dest/'events').read_text().splitlines() if s.startswith('final ')]
        assert [r[2] for r in events]==[1,2,3] and all(225<=r[1]<=261 for r in events)
        evidence[mode]=dict(final=events,packets=[r['packets'] for r in results])
    assert evidence['debug']==evidence['release']
    (root/'cpu.json').write_text(json.dumps(evidence,indent=2))
    print('PASS three ACKs',evidence)

if __name__=='__main__':
    root=T/sys.argv[1]
    fw=OUT/'arm01' if sys.argv[2]=='before' else T/sys.argv[2]
    for k in sys.argv[3:]:
        if k=='consumer':
            consume(root,fw,[fields(frame,OUT=root,edition=1360) for frame in ('a56','a59','a73')])
        else:picture(root,fw,k)
