# SPDX-License-Identifier: MIT
"""Transform only the second block. Check the prediction with actual RTL replies."""
import binascii,tempfile
from pathlib import Path
from arm_nes_stream1236 import ROOT as PRIOR, Stream, base, chain, old, monitor, o, r, v, scenario

ROOT=PRIOR.parent/"nes-window1238"
ELF=ROOT/"link01/candidate/image.elf"


def bind():
    o.ROOT=ROOT
    o.ELF=ELF
    o.bind()


def source(mode):
    return PRIOR/"loop"/("chain03" if mode=="retry" else "chain04")


def expanded(records):
    # Preserve generation and value of every group, including the two raw rows.
    assert records[21][:2]==b"\xe0\x05"
    early=[]
    for i,word in enumerate(records[22:29]):
        assert word[:2]==b"\xf9\x07"
        early.append(bytes([0xe1,168+i*8])+word[2:])
    return records[:21]+early+[records[21]]+records[29:]


def predict(mode,p):
    bind()
    run=source(mode)
    with tempfile.TemporaryDirectory() as d:
        data=chain.split(run,Path(d),p)
    words=data[1]
    buses,_=r.together(run,p,data[-1])
    for g,records in words.items():
        raw=[w for _,w in records]
        expected=expanded(raw)
        body=r.prev.old.blocks(expected)[1]
        bus=buses[g]
        a,b,tx,rx=bus[12]
        assert tx[0]==209 and rx[1:-2]==r.prev.old.blocks(raw)[1]
        assert len(body)==len(rx)-3
        bus[12]=a,b,tx,rx[:1]+body+binascii.crc_hqx(body,65535).to_bytes(2,"big")
        words[g]=[(t,w) for (t,_),w in zip(records,expected,strict=True)]
    video=old.produce(words)[0]
    timer,ticks=v.irq_profile()
    c=Stream(video,3*timer+24,3*max(ticks)+24)
    # Timing is the linked driver's decision. Retain the same 26 calls
    # only if the measured D0 samples really permit this schedule.
    out={}
    for g,bus in buses.items():
        c.origin=base.measurements(run,p)[g][1]
        c.predict=True
        c.passed=True
        assert c.frame(g,bus,*scenario(mode))
        out[g]=c.pins
    return out
