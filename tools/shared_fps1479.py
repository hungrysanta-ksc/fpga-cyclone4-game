# SPDX-License-Identifier: MIT
"""Reapply the four common 1478 regression fixtures without changing the originals."""
import sys
from unittest.mock import patch
import shared_fps1478 as prior
from arm_fps1479 import OUT

if __name__=='__main__':
    with patch.multiple(prior,OUT=OUT,TRIAL='final'):
        for mode in sys.argv[1:] or ['release','debug']:
            prior.route_test(mode)
            prior.full_map(mode)
            prior.transition(mode)
            prior.swap(mode)
