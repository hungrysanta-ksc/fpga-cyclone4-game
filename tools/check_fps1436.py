# SPDX-License-Identifier: MIT
"""Run the 1433 board, scroll and STOP regressions against the current pair."""
import json
import sys
from itertools import product
import check_fps1433 as profiles
import axis_fps1433 as axis
import abort_fps1435 as abort
import scroll_fps1433 as scroll
if '1444' in sys.argv:
    editions='1443_1444'
    from prepare_fps1444 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1443' in sys.argv:
    editions='1442_1443'
    from prepare_fps1443 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1442' in sys.argv:
    editions='1441_1442'
    from prepare_fps1442 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1441' in sys.argv:
    editions='1440_1441'
    from prepare_fps1441 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1440' in sys.argv:
    editions='1439_1440'
    from prepare_fps1440 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1439' in sys.argv:
    editions='1438_1439'
    from prepare_fps1439 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1438' in sys.argv:
    editions='1436_1438'
    from prepare_fps1438 import ARM, BASE, MODES, IDS, OUT, PRIOR
elif '1437' in sys.argv:
    editions='1436_1437'
    from prepare_fps1437 import ARM, BASE, MODES, IDS, OUT, PRIOR
else:
    editions='1435_1436'
    from prepare_fps1436 import ARM, BASE, MODES, IDS
    from rom_fps1436 import OUT, PRIOR
import replay_fps1432 as replay

replay.DIRECT_COLUMNS=IDS

profiles.ARM=axis.ARM=abort.ARM=ARM
profiles.OUT=axis.OUT=abort.OUT=scroll.OUT=OUT
profiles.BASE=scroll.BASE=BASE


if __name__=='__main__':
    if 'profiles' in sys.argv:
        profiles.main()
        path=OUT/f'checks-{ARM.name}.json'
        report=json.loads(path.read_bytes())
        report[f'restore_{editions}_both_ways']=report.pop('restore_1432_1433_both_ways')
        path.write_text(json.dumps(report,indent=2)+'\n')
    if 'axis' in sys.argv:
        abort.main()
        axis.main()
    if 'scroll' in sys.argv:
        for trial,mode in product((ARM.name,),MODES):
            result=scroll.run((trial,mode))
            prior=json.loads((PRIOR.parent/f'nes-window1434/scroll-prefix-{mode}.json').read_bytes())
            for k,r in result.items():
                assert r['image_sha256']==prior[k]['image_sha256']
                assert r['warm_B']<=prior[k]['warm_B']
