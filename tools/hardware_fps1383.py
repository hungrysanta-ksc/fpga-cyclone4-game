# SPDX-License-Identifier: MIT
from hardware_fps1380 import ROOT, Path, analyze, sys, json

if __name__=='__main__':
    report=analyze(Path(sys.argv[1]),1383)
    print(report['delta'])
    (ROOT/'analysis/nes-hardware1383.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
