# SPDX-License-Identifier: MIT
"""Observe every committed prefix read, preserving the unfiltered slot trace."""
import sys
from pathlib import Path
import test_nes_slot1219 as prev
from test_nes_direct1215 import simulate,P
from test_nes_refs1219 import guards


def connect(wd,sources):
    prev.OBSERVE=prev.OBSERVE.replace('ref_live &&','ref_live && ref_word[30] &&').replace(
        'ref_word!==expect1210[seen19-1]', 'ref_word[29:0]!==expect1210[seen19-1][29:0]').replace(
        'WORD1219 %0d %0d %08x",f,seen19-1,ref_word','WORD1220 %0d %0d %08x %0d",f,seen19-1,ref_word[29:0],ticks-origin')
    prev.connect(wd,sources)
    side=wd/"side1210_check.svh"
    side.write_text(side.read_text().replace("frame.cart.issue","frame.cart.needed"))


if __name__=="__main__":
    out,questa,board=map(Path,sys.argv[1:])
    if not board.exists():
        from build_nes_local1220 import select
        select(board)
    prev.test.prev.pace.pins.board=board
    prev.test.CPU=P/"nes-window1218/cpu03"
    prev.test.prev.pace.pins.cache=prev.test.ROOT/"receiver.txt"
    simulate(out,questa,board,False,connect)
    guards(out/"guards",questa,board)
