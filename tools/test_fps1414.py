# SPDX-License-Identifier: MIT
"""Run under the project's Questa Starter wrapper."""
import sys,traceback
from prepare_fps1414 import RTL
import test_boards1344 as games

def check(case):
    if case=='spi':
        import spi_fps1414
        spi_fps1414.run(RTL.name)
    elif case=='cold':games.play(RTL,'contra',True)
    elif case=='scene':games.play(RTL,'contra')
    elif case=='checkpoint':games.checkpoint(RTL,'contra')
    elif case=='steady':
        import lease_fps1414
        lease_fps1414.run_steady()
    elif case=='lease':
        import lease_fps1414
        lease_fps1414.run()
    else:raise ValueError(case)

if __name__=='__main__':
    failed=[]
    for case in sys.argv[1:] or ['spi','cold','scene','checkpoint','lease','steady']:
        print('BEGIN',case,flush=True)
        try:
            check(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            failed.append(case)
    if failed:raise SystemExit(str(failed))
