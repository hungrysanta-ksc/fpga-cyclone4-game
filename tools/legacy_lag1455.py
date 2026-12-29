# SPDX-License-Identifier: MIT
"""Use the original generation 4 pin capture and current handler on a new receiver directory."""
from unittest.mock import patch
import sys
from prepare_cart1455 import OUT
import replay_cart1446 as bench
import lagfight1454_receiver as receiver


def run(root):
    old=receiver.ROOT
    source=bench.frame
    def saved(name):
        with patch.object(bench,'OUT',old):
            return source(name)
    with patch.object(bench,'frame',saved),patch.object(receiver,'ROOT',OUT/'legacy'):
        receiver.run(root,sys.argv[2] if len(sys.argv)>2 else root)


if __name__=='__main__':run(sys.argv[1])
