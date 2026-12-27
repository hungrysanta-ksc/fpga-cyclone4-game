# SPDX-License-Identifier: MIT
"""Reproduce the seven post-start reference points. Run serially for shared Lua."""
import subprocess
import sys
from pathlib import Path

DEFAULT = 'a=frame>240 and frame%23<4,start=frame>145 and frame<940 and frame%109<5'
SCENES = {
    'dds': (2400, DEFAULT),
    'dds2': (4200, DEFAULT+',up=frame>2400 and frame<2900 and frame%17<4'),
    'madara': (5400, 'a=frame>240 and frame%23<4,start=frame>145 and frame%109<5'),
    'metal': (5502, 'a=frame>240 and (frame<940 or frame>=1350) and frame%23<4,'
                    'start=frame>145 and frame<940 and frame%109<5,'
                    'down=frame>=960 and frame<1130 and frame%20<6,'
                    'right=frame>=1140 and frame<1320 and frame%20<6'),
    'ten': (5503, 'a=(frame>240 and frame<640 or frame>=1350) and frame%23<4 '
                  'or frame>=680 and frame<686 or frame>=810 and frame<815,'
                  'start=(frame>145 and frame<510 or frame>=1380) and frame%109<5,'
                  'down=(frame>=700 and frame<730 or frame>=960 and frame<1010) and frame%20<6,'
                  'right=frame>=1140 and frame<1240 and frame%20<6'),
    'ff': (3010, 'a=frame>=250 and frame<450 and frame%53<5 '
                 'or frame>=510 and frame%200>=70 and frame%200<78,'
                 'up=frame>=488 and frame<495,right=frame>=525 and frame<531,'
                 'start=frame>=140 and frame<235 and frame%45<4 or frame>=600 and frame%200<8'),
    'ast': (4552, 'a=frame>240 and (frame<1150 or frame>3510) and frame%23<4,'
                  'start=frame>145 and frame<940 and frame%109<5,'
                  'down=frame>=1240 and frame<1243,'
                  'right=frame>=1400 and frame<3370 and frame%150<4')
}

if __name__ == '__main__':
    script = Path(__file__).with_name('play_cart1413.py')
    for game in sys.argv[1:] or SCENES:
        stamp, keys = SCENES[game]
        subprocess.run([sys.executable, '-B', str(script), str(stamp), game,
                        '--script', keys], check=True)
