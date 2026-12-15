# SPDX-License-Identifier: MIT
"""Test the installed receiver with the direct program in the auxiliary test bank."""
from pathlib import Path
import sys
from pack_nes_column854 import decode
import replay_nes_segments1244 as split
import pace_nes_restart1244 as pace


def check(out, mesen, arm, bus, board, mode):
    data=bytes.fromhex((board/"sink-program.hex").read_text())
    assert len(data)==0x1c00 and mode in ("warm","damaged","cold")
    body=decode(data[0xe6:0x13a3],0,0x1ab4,2,short_pairs=True)

    class Board(split.prev.Recovery):
        @staticmethod
        def link(base,code):
            rom=split.prev.Recovery.link(base,code)
            assert base>=0x9c00
            rom[:0x1c00]=data
            if mode!="cold":
                at=rom.index(bytes.fromhex("4c0080db"),base-0x8000)
                rom[at+2]=0x9b
            return rom

    original=split.prev.prepare
    def prepare(wd,*args):
        original(wd,*args)
        if mode=="cold":return
        f=wd/"test.lua"
        s=split.prev.once(f.read_text(),"end,cb.exec,0x8000,0x8000)","end,cb.exec,0x9b00,0x9b00)")
        # Seed before direct playback. Do not touch WRAM at the abort.
        (wd/"prior.bin").write_bytes(body if mode=="warm" else body[:-1]+bytes([body[-1]^1]))
        f.write_text(s+"""
local prevFile=assert(io.open(BASE.."prior.bin","rb"))
local prior=prevFile:read("*a");prevFile:close()
for i=1,#prior do emu.write(0x1fff+i,prior:byte(i),emu.memType.snesWorkRam) end
local audit=assert(io.open(BASE.."passes.log","w"))
for _,a in ipairs({0x9b00,0x8028,0x8000,0x7e2000}) do
 emu.addMemoryCallback(function()
  audit:write(string.format("%x %d\\n",a,emu.getState().masterClock));audit:flush()
 end,emu.callbackType.exec,a,a)
end
""")
    split.prev.prepare=prepare
    split.Fast=Board
    pace.check(out,mesen,arm,bus)


if __name__=="__main__":
    check(*map(Path,sys.argv[1:6]),sys.argv[6])
