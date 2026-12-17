# SPDX-License-Identifier: MIT
"""Run linked recovery, hold the SEAL and require a fresh validated grant."""
from pathlib import Path
import sys,json,zlib
import test_nes_runtime1246 as lab
from test_nes_runtime1246 import Live,emit,MENU

def trial(elf,out,feedback=None,mode=""):
    arm=Live(elf)
    if feedback:arm.feedback=iter(bytes.fromhex(line) for line in feedback.read_text().splitlines())
    calls=0
    saved=lab.response
    def status(flags,*args):
        nonlocal calls
        if args and args[0]==97:
            calls+=1
            if calls==2:
                rx=saved(10,*args)
                if mode=="crc":return rx[:-1]+bytes([rx[-1]^1])
                if mode=="stop":return saved(16)
                if mode=="stale":return saved(10,97,arm.acks[47])
                return rx
        return saved(flags,*args)
    lab.response=status
    try:
        assert arm.boot()
        assert arm.play(905) and arm.i==48
        ok=arm.play(906)
        assert calls==2,(calls,arm.i)
        if mode:
            assert not ok and arm.i==97
            return
        assert ok and arm.i==98
        if feedback:assert next(arm.feedback,None) is None
        packet=arm.writes[-1]
        assert packet==(lab.P/"nes-window1247/cpu07/stop-6/queue.bin").read_bytes()[8:45],packet.hex()
        out.mkdir()
        emit(out,arm)
        assert arm.exit()==65536 and arm.cart==MENU
        stats=dict(packets=arm.i,d2=arm.token,menu=arm.mail,menu_crc=hex(zlib.crc32(arm.cart)),scroll=packet.hex())
        print(stats)
        (out/"result.json").write_text(json.dumps(stats,indent=2))
    finally:lab.response=saved

if __name__=="__main__":
    trial(*map(Path,sys.argv[1:]))
    if len(sys.argv)>3:
        for mode in ("crc","stop","stale"):
            trial(Path(sys.argv[1]),None,mode=mode)
            print("blocked",mode)
