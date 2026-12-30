# SPDX-License-Identifier: MIT
"""Verify L+R, B and STOP when the active receiver carries a raw line."""
from unittest.mock import patch
import json
import sys
import hdma1456_menu as menu
from receiver1458_test import client,dump,rx
from receiver1458_menu import inventory
import scenes1458cpu as scene


def lua(path,test):
    gen,stop=test
    data=menu.source(path,gen,stop)
    assert data.count('shadow()==18')==3 and data.count('v==18 then')==1
    return data.replace('v==18 then','v==30 then').replace('shadow()==18','shadow()==30').replace('gen==7 and stage==4 and armed==7','gen==3 and stage==4 and armed==3')


def verify(path,variant,program,feed,output,digest,test,wanted):
    gen,stop=test
    events=[row.split(',') for row in (path/'events.csv').read_text().splitlines()]
    def values(key):
        return [int(v) for _,k,v in events if k==key]
    n=gen if stop else 3
    assert values('request')==([1] if stop else [1,5])
    assert values('stopped' if stop else 'resumed')==[n]
    acks=[bytes.fromhex(value) for _,k,value in events if k=='ack']
    assert sum(a[0]==1 for a in acks)==n and all(a[0] in (0,1) for a in acks)
    if not stop:
        assert len(acks)==len(feed.splitlines())
        assert (path/'resume.rgb').read_bytes()[7*768:231*768]==wanted[gen-1]
    for i in range(n):
        assert (path/f'{i+1}.rgb').read_bytes()[7*768:231*768]==wanted[i]
        assert (path/f'{i+1}.vram').read_bytes()==(path/f'{i+1}.wram').read_bytes()==output[i][0]
    return dict(program=client.digest(program),feed=client.digest(feed),
        scene=digest,stop=stop,menu_requests=values('request'),acks=len(acks),
        enables=values('enable'),enable_lines=values('line'),bank=gen-1)


def run(edition,label):
    arm=client.PROBES/f'nes-window{edition}/candidate'
    feed,output,digest,wanted=scene.inputs(arm,'castle','a')
    records={}
    for sha,row in inventory().items():
        name=row['representative']
        dest=client.OUT/name/label
        program=dump(dest,client.program(name,row['mode'],raw=True))
        assert client.digest(client.read(dest))==sha
        cases=[]
        with patch.object(rx,'lua',lua),patch.object(rx.c,'PROGRAM',program),patch.object(rx,'verify',verify):
            for gen,stop in ((1,False),(2,False),(2,True)):
                case='stop' if stop else 'bank'+str(gen-1)
                cases.append(rx.invoke(dest/case,case,feed,output,digest,(gen,stop),wanted))
        records[name]=cases
        print('PASS',name,flush=True)
        (client.OUT/(label+'.json')).write_text(json.dumps(records,indent=2))


if __name__=='__main__':
    run(int(sys.argv[1]),sys.argv[2])
