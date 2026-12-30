# SPDX-License-Identifier: MIT
"""Restore Imur 2a and hold up through the first 40 NES frames."""
from unittest.mock import patch
import test_fps1432 as previous
import sys

OUT=previous.PRIOR.parent/'nes-window1434'
ROOT=OUT/'north'
COUNT=48 if "--long" in sys.argv else 40


def main():
    original=previous.games.run
    def north(*args,adapt,**kwargs):
        def change(tb):
            tb=adapt(tb)
            for a,b in [("nf1432<4 ? 8'h10 : 8'h80","8'h10"),("repeat(8000000)","repeat(32000000)")]:
                tb=previous.games.change(tb,a,b)
            return tb
        return original(*args,adapt=change,**kwargs)
    with patch.multiple(previous,ROOT=ROOT,COUNT=COUNT),patch.object(previous.games,'run',north):
        if '--resume' in sys.argv:
            # Retain only COMPLETE frames in a checkpoint from a long run.
            # No additional NES inputs. Keep the source and logs intact.
            data=OUT/'partial44'
            last=0
            with (data/'pins.txt').open('rb') as raw,(ROOT/'dqk-pins.txt').open('xb') as target:
                for line in raw:
                    target.write(line)
                    if line.split()[2]==b'0ea':
                        last+=1
                        if last==COUNT:break
            assert last==COUNT
            writes=(data/'writes.txt').read_bytes().splitlines(keepends=True)
            (ROOT/'dqk-writes.txt').write_bytes(b''.join(r for r in writes if int(r.split()[0])<COUNT))
        else:
            previous.capture()
        previous.replay()


if __name__=='__main__':
    main()
