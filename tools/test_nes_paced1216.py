# SPDX-License-Identifier: MIT
"""Charge the linked receiver's no-transfer calls only on empty first D0."""
from pathlib import Path
import sys
from test_nes_input1195 import Receiver,reset,read_blocks
import test_nes_direct1215 as pins

ROOT=pins.P/"nes-window1216"
ELF=ROOT/"link01/candidate/image.elf"


def cadence(first):
    cpu=Receiver(ELF)
    reset(cpu)
    cpu.blocks=[first,b""]
    cpu.prepared=False
    def call():
        assert cpu.poll()
        assert [e["op"] for e in cpu.events]==["D0"]
        return cpu.insns
    # A real first block followed by no data: receiving must not pause.
    assert cpu.poll() and cpu.index==1
    middle=call()
    assert middle==call()
    reset(cpu)
    cpu.index=0
    cpu.blocks=[b""]
    initial=call()
    gaps=[]
    for i in range(128):
        assert cpu.poll() and not cpu.events
        gaps.append(cpu.insns)
    assert call()==initial and 3*(sum(gaps)+initial)<16384
    return initial+sum(gaps),middle


def schedule(out):
    pins.ELF=ELF
    pins.schedule(out)
    first,middle=cadence(read_blocks(out/"direct.hex")[905][0])
    path=out/"receiver.txt"
    rows=path.read_text().splitlines()
    payload=False
    for i,line in enumerate(rows):
        if payload:
            payload=False
            continue
        g,j,op,n,arg,gap,repeat=map(int,line.split())
        payload=op==209
        if repeat:
            assert op==208
            rows[i]=line.rsplit(" ",1)[0]+" "+str(first if j==0 else middle)
    path.write_text("\n".join(rows)+"\n")
    return first,middle


if __name__=="__main__":
    if len(sys.argv)==1:
        print(schedule(ROOT))
    else:
        out,questa,pins.board=map(Path,sys.argv[1:])
        pins.cache=out.parent/"receiver.txt"
        pins.simulate(out,questa,pins.board,False,pins.connect)
