# SPDX-License-Identifier: MIT
"""Check the paired receiver and linked sender on STOP and final identity failure."""
import sys,json
from unittest.mock import patch
import run_nes_joint1276 as test
from check_nes_joint1276 import restart,check,linked,verify_sd,menu
from stage_nes_joint1278 import ROOT
from run_nes_joint1277 import profile77
from wire_nes_hybrid1275 import Wire

def identity(src,mode):
    layout=test.Machine(test.OLD/mode/'link/src',test.palette(),
                        buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    stream=test.defaultdict(list)
    for line in test.D1.read_text().splitlines():
        f,i,d=line.split()
        stream[int(f)].append(bytes.fromhex(d))
    m=Wire(src,mode,layout)
    m.start()
    for g in range(1,6):
        m.play(g,stream[g+904])
        if g==2:cold=m.trace[:]
    m.cut='identity'
    assert m.play(6,stream[910]) is None
    assert any(p[:2]==bytes([225,10]) for p in m.trace[len(cold):])
    m.start()
    for g in (1,2):assert not m.play(g,stream[g+904])
    assert m.trace==cold
    return len(cold)

def main(work,client,src=ROOT/'B01'):
    work.mkdir()
    result={'client':client.name}
    with patch.object(test,'BOARD',client):
        for mode in ('release','debug'):
            rows=[restart(work,mode,i,src,profile77,True) for i in (24,6)]
            print(mode,rows,flush=True)
            checks=check(src,mode,test.OUT/'game02')
            result[mode]=dict(restarts=rows,guards=sorted(checks['guards']),
                              bad_identity=identity(src,mode),firmware=linked(src,mode))
    logs=work.parent.parent/(work.parent.name+'-'+work.name)
    logs.mkdir()
    menu(logs,{client:0})
    for k in ('exit','resume','load','turbo'):
        assert 'PASS' in (logs/f'menu-{k}.log').read_text(errors='replace')
    result['menu']=['exit','resume','load','turbo']
    result['sd']=verify_sd(src)
    assert result['sd']['menu_released']
    (work/'guards.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':main(ROOT/sys.argv[1],ROOT/sys.argv[2])
