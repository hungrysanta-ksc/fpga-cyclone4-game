# SPDX-License-Identifier: MIT
"""Sequential jobs for one licensed simulation seat."""
import sys, traceback


def run(case):
    fields = case.split(':')
    if fields[0] == 'display':
        from intro_cart1425 import redisplay
        return redisplay(fields[1], fields[2])
    if fields[0] == 'boot':
        from astro_cart1425 import replay
        return replay(fields[1], fields[2], int(fields[3]))
    if fields[0] in ('intro', 'split', 'play'):
        from intro_cart1425 import replay
        return replay(fields[1], fields[2], gameplay=fields[0] == 'play', split=fields[0] == 'split')
    if fields[0] == 'alien':
        from alien_cart1425 import capture, replay, OUT
        key = 'alien'+fields[1]
        if not (OUT/(key+'-pins.txt')).exists():
            capture(int(fields[1]))
        return replay(key)
    if fields[0] == 'alien-retry':
        from alien_cart1425 import retry
        return retry()
    if fields[0] == 'sai-pins':
        from saiscene_cart1425 import check
        return check()
    if fields[0] == 'jh':
        from saitest_cart1425 import replay
        return replay(fields[1])
    raise ValueError(case)


if __name__ == '__main__':
    failed = []
    cases = sys.argv[1:]
    if 'alien:1200' in cases and 'alien:947' not in cases:
        cases.insert(cases.index('alien:1200'), 'alien:947')
    # A 1200-NMI gameplay checkpoint alone missed both title failures.
    # Include the preceding no-input MMC3 split before testing the slot.
    for case in list(cases):
        if case.startswith('play:'):
            before = case.replace('play:', 'split:', 1)
            if before not in cases:
                cases.insert(cases.index(case), before)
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
