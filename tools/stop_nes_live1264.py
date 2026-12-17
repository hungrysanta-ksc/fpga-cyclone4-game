# SPDX-License-Identifier: MIT
"""Cancel at four points on the measured recovery schedule."""
import json,sys
from pathlib import Path
from stop_nes_tail1256 import inject

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:3])
    lead=int(sys.argv[3])
    src=root/f"1262-{lead}-0-12"
    result={n:inject(src,mesen,n) for n in (0,1,7,8)}
    (root/f"cuts-{lead}.json").write_text(json.dumps(result))
