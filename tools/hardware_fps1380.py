# SPDX-License-Identifier: MIT
"""Use archived 1379 measurements even when only the three new log sets are available."""
from hardware_fps1379 import ROOT,measure,compare,capture,Path,sys,json

def analyze(folder,edition=1380,suffixes=('',' (1)',' (2)')):
    previous=edition-1
    old=json.loads((ROOT/f'analysis/nes-hardware{previous}.json').read_bytes())
    baseline=old[f'hardware{previous}']
    assert json.loads((ROOT/f'analysis/nes-fps{edition}.json').read_bytes())[f'hardware{previous}']==baseline
    report=compare(baseline,measure(folder,edition,suffixes),edition)
    report[str(previous)]=old[str(previous)]
    report[str(edition)]=capture(folder,edition,suffixes)
    return report

if __name__=='__main__':
    report=analyze(Path(sys.argv[1]))
    print(report['delta'])
    (ROOT/'analysis/nes-hardware1380.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
