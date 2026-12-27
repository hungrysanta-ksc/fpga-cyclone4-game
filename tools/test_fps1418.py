# SPDX-License-Identifier: MIT
from unittest.mock import patch
import test_fps1416 as v
from prepare_fps1418 import OUT,RTL,sys

if __name__=='__main__':
    if not (OUT/'reference').exists():
        (OUT/'reference').mkdir()
        (OUT/'reference/demo.trace').write_bytes((v.OUT/'reference/demo.trace').read_bytes())
    with patch.multiple(v,OUT=OUT,RTL=RTL,FINAL=RTL):
        for key in sys.argv[1:]:v.main(key)
