# SPDX-License-Identifier: MIT
"""Sequential jobs for one licensed simulation seat."""
import sys, traceback


def run(case):
    fields = case.split(':')
    if fields[0]=='limit':
        from slots_cart1426 import limit
        return limit(fields[1])
    if fields[0]=='wait':
        from wait_cart1426 import test_delay
        return test_delay()
    if fields[0]=='load':
        from slots_cart1426 import traffic
        return traffic(fields[1])
    if fields[0] == 'slot':
        from slots_cart1426 import replay
        return replay(fields[1])
    if fields[0]=='regress':
        import shutil
        from test_cart1115 import display
        from board_cart1426 import OUT
        from play_cart1424 import OUT as OLD, CARTS
        key=fields[1]+'1200'
        folder=OUT/'sai/fixed'
        shutil.copyfile(OLD/'sim01'/(key+'-pins.txt'),folder/(key+'-pins.txt'))
        return display(key,OUT=folder,GAMES={key:('jh',CARTS[fields[1]])},edition=1426)
    if fields[0]=='sai':
        from saiscene_cart1426 import replay
        from board_cart1426 import OUT, TRIALS
        return replay(fields[1],fields[2],OUT/TRIALS['jh'][1]/'jh') if len(fields)>2 else replay(fields[1])
    raise ValueError(case)


if __name__ == '__main__':
    failed = []
    cases = sys.argv[1:]
    for name in cases:
        print('BEGIN', name, flush=True)
        try:
            run(name)
            print('PASS', name, flush=True)
        except Exception:
            traceback.print_exc()
            failed.append(name)
    if failed:
        raise SystemExit(str(failed))
