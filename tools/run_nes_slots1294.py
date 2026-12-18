# SPDX-License-Identifier: MIT
"""Drive the 1293 links with recorded saturated M4B slots. No free ROM reads."""
import sys
from unittest.mock import patch
from board_nes_slots1294 import ROOT, STRIDE
from run_nes_joint1293 import ROOT as PREV
from run_nes_joint1281 import main as run
from run_nes_joint1276 import PERIOD
from run_nes_joint1282 import Trace
import run_nes_joint1281 as runtime
import test_nes_service509_schedule as schedule


def slots(label):
    path = ROOT/label/'smb3-vsim.log'
    marks, pairs = [], []
    req = None
    for row in path.read_text(errors='replace').splitlines():
        fields = row.split()
        if row.startswith('# MARK1294 '):
            marks.append(int(fields[2]))
            if len(marks)==2:
                break
        if not marks:
            continue
        if row.startswith('# G1294 '):
            assert req is None
            req, line, dot = map(int,fields[2:])
            visible = line<240 and dot<256 and dot%8 in (1,2)
            assert 242<=line<260 or (visible and not label.endswith('stock'))
        if row.startswith('# R1294 '):
            t = int(fields[2])
            assert req is not None and 1<=t-req<=7
            pairs.append((req-marks[0],t-marks[0],line))
            req = None
    assert req is None and len(marks)==2 and marks[1]-marks[0] in (PERIOD-4,PERIOD), marks
    assert pairs and pairs[-1][1]<marks[1]-marks[0]
    return pairs


def main(label, mode, scene):
    pairs=slots(label.replace('-warm','-wide'))

    class Measured(schedule.Calendar):
        def __init__(self, folder):
            # Match the input capture period. Pad any odd-frame skipped dot
            # at the end of the frame, never inserting an extra ROM slot.
            self.period=PERIOD
            self.pairs=[(g,r) for g,r,_ in pairs]
            self.starts=[g for g,r in self.pairs]

    src=PREV/'credit/front/row/literal/paced/merge/B03'
    cold=Measured(None)
    cold.pairs=[(g,r) for g,r,line in pairs if line>=240]
    cold.starts=[g for g,r in cold.pairs]
    original=runtime.test.Bus.exchange
    def exchange(self,tx,t):
        if not hasattr(self,'after_retire'):
            self.after_retire=self.calendar
            if label.endswith('-warm'):
                self.calendar=cold
        result=original(self,tx,t)
        if self.rearmed:
            self.calendar=self.after_retire
        return result

    check = runtime.CHECK.replace('pb(0)==9 or','pb(0)==2 or pb(0)==9 or')
    with patch.object(runtime,'CHECK',check), patch.object(runtime,'ROOT',ROOT), patch.object(runtime,'Trace',Trace), \
         patch.object(runtime.test.Bus,'exchange',exchange), \
         patch.object(schedule,'Calendar',Measured):
        if mode=='guards':
            import check_nes_joint1276 as checks
            import check_nes_joint1278 as safety
            with patch.object(checks,'Timed',runtime.ClockedGuard):
                return safety.main(ROOT/scene,STRIDE,src)
        if mode=='stop':
            from stop_nes_joint1290 import main as stop
            return stop(root=ROOT,board=STRIDE,arm=PREV/'credit',after_map=scene=='progress')
        run(label,mode,scene+'dwt',src,STRIDE)


if __name__=='__main__':
    main(*sys.argv[1:])
