# SPDX-License-Identifier: MIT
"""Negative tests on the selected ELF. Keep stale ACKs and bad reads terminal."""
import json
from test_nes_runtime1246 import Live,P


def check(work):
    result={}
    for fault in ("status","crc","rom","short","abort","ack","sram"):
        a=Live(work/"link11/candidate/image.elf",fault)
        if fault=="crc":a.spoil="crc"
        ok=a.boot()
        if fault=="status":assert not ok and len(a.spi)==1
        else:
            assert ok
            ok=a.play(905)
        if fault=="sram":
            assert ok and not a.exit()
        else:
            assert not ok
            assert not a.uc.mem_read(a.ctx+1392,4).strip(b"\0")
            before=len(a.spi)
            assert not a.invoke("nes_runtime165_step",a.ctx) and len(a.spi)==before
        if fault in ("status","rom","crc"):assert not a.writes
        if fault=="abort":assert len(a.writes)==3
        if fault=="short":assert len(a.writes)==2
        if fault=="ack":assert a.writes[-1][0]==3
        result[fault]=dict(E1=len(a.writes),D2=a.token)
    (work/"fault.json").write_text(json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    check(P/"nes-window1246")
