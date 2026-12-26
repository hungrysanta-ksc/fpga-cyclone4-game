# SPDX-License-Identifier: MIT
"""After preparing and linking debug, run the log, transport and menu checks before packaging."""
import sys
from check_logs1369 import test
from prepare_fps1369 import BASE,OUT
from check_fps1368 import checks
from session_fps1368 import exercise
from package_fps1368 import package

if __name__=='__main__':
    target=OUT/sys.argv[1]
    checks(target,1369,BASE)
    test(target)
    exercise(BASE,mid_poll=True)
    exercise(target,1369,BASE)
    exercise(target,1369,BASE,True)
    package(target,1369,OUT)
