# SPDX-License-Identifier: MIT
"""Use the supplied save read-only and test the SRAM journal on an in-memory disk."""
from play_fps1470 import OUT, BASE, CRC, slot, rom
from targets_cart1457 import route
from check_surom1085 import state
import check_save1469 as journal
from unittest.mock import patch
import json,sys


def check(trial):
    assert trial=='trial'
    raw=rom(CRC).read_bytes()
    game=slot()
    battery=bool(raw[6]&2)
    for mode in ('debug','release'):
        root=OUT/trial
        assert route(root/mode/'link/src',raw)==(162,'v47')==route(BASE/'trial'/mode/'link/src',raw)
        assert state(162,CRC,len(raw)-16,2658*8,root=root,mode=mode,has_battery=battery,
                     gameplay=game,header_battery=battery,check_lengths=True)==game
        print('PASS slot',mode,len(game),flush=True)
        with patch.object(journal,'OUT',OUT):
            result=journal.check(mode)
        result['renamed_sram']['1470']=result['renamed_sram'].pop('1469')
        result['tmnt_slot_bytes']=len(game)
        (root/(mode+'-save.json')).write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    check(sys.argv[1])
