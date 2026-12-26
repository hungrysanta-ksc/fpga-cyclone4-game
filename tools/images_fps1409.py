# SPDX-License-Identifier: MIT
from board_fps1409 import OUT,TARGETS,sys
from package_boards1311 import image
from pathlib import Path
ARM=OUT/'arm01'
def trial(tree):
    return OUT/('fk02' if tree=='fk' else tree+'01')

if __name__=='__main__':
    for name in sys.argv[1:] or TARGETS:
        r=image(ARM,trial(name),tree=name,filename=f'nes-{name}.bi3',chr_sram=name!='m5a')
        print(name,r['image_bytes'],r['min_slack_ns'],flush=True)
