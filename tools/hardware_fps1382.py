# SPDX-License-Identifier: MIT
"""Compare 1382 to the retained 1380 hardware baseline and to 1381."""
from hardware_fps1380 import analyze, ROOT, Path, sys, json

if __name__=='__main__':
    result=analyze(Path(sys.argv[1]),1382)
    old=json.loads((ROOT/'analysis/nes-hardware1380.json').read_bytes())
    result['hardware1380']=old['hardware1380']
    result['vs1380']={k:round(v-old['hardware1380']['average'][k],5)
                      for k,v in result['hardware1382']['average'].items()}
    print('vs1380',result['vs1380'],'vs1381',result['delta'])
    (ROOT/'analysis/nes-hardware1382.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
