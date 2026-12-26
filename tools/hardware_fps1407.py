# SPDX-License-Identifier: MIT
"""Freeze the KURO7 data independently of the compatibility builds."""
from hardware_fps1406 import ROOT,Path,analyze,summary,targets,sys,json

def capture(folder):
    r=analyze(folder,1407,('',' (1)',' (2)',' (3)'))
    runs=r['1407']['runs']
    assert len({v['raw_sha256']['frame'] for v in runs})==4
    r['focus']={'1406':json.loads((ROOT/'analysis/nes-hardware1406.json').read_bytes())['focus']['1406'],
                '1407':summary(folder,1407,runs)}
    r['targets']={key:targets(v,int(key)) for key,v in r['focus'].items()}
    return r

if __name__=='__main__':
    result=capture(Path(sys.argv[1]))
    print(result['targets'])
    (ROOT/'analysis/nes-hardware1407.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
