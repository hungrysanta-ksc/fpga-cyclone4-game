# SPDX-License-Identifier: MIT
"""Boot from the packed ROM, run direct, then abandon and re-enter the original receiver."""
from pathlib import Path
import sys
import struct
import replay_nes_segments1244 as split
import pace_nes_restart1244 as pace
from build_nes_resident1245 import contents,cart,Resident,program

TB=split.prev.TB


class Boot(Resident):
    @staticmethod
    def link(base,code):
        assert base==0xa000
        rom=cart(Boot.data)
        # The common runner rebases generations 905/906 to 1/2 after linking.
        for a,g in ((0x52,906),(0x54,905)):
            init=struct.pack("<BHBH",0xa9,g-904,0x8d,a)
            assert rom.count(init)==1
            rom=rom.replace(init,struct.pack("<BHBH",0xa9,g,0x8d,a))
        assert rom[0x2000:0x2000+len(code)]==code
        return rom


def check(out,mesen,arm,bus,board,mode):
    Boot.data=contents(board)
    reference=cart(Boot.data)
    assert mode in ("warm","damaged")
    original=split.prev.prepare
    def prepare(wd,*args):
        original(wd,*args)
        assert (wd/"test.sfc").read_bytes()==reference
        legacy=wd/"legacy.lua"
        # Same receiver as MMC685. Measure the actual beam latch before
        # authorizing a complete map range instead of a fixed 1152-byte cut.
        from test_nes_complete685 import budget_lua685
        legacy.write_text(budget_lua685(legacy.read_text(),None).replace("emu.addMemoryCallback(","watch("))
        f=wd/"test.lua"
        once=split.prev.once
        s=once(f.read_text(),"end,cb.exec,0x8000,0x8000)","end,cb.exec,0x9b00,0x9b00)")
        s=once(s,"local function bind(kind,a,b,fn)",(TB/"resident1245.lua").read_text()+
               "\nlocal function bind(kind,a,b,fn)")
        s=once(s,"  if canceled then return end","  if not direct or canceled then return end")
        f.write_text("local DAMAGE="+str(mode=="damaged").lower()+"\n"+s)
    split.prev.prepare=prepare
    split.Fast=Boot
    if (arm/"image.elf").is_file():
        from arm_nes_resident1245 import execute
        pace.execute=execute
    pace.check(out,mesen,arm,bus)


def normal(stream):
    # The input schedule has an absolute SNES-clock origin. Move it by
    # sixteen whole video fields, including the eight short scanlines.
    Boot.data=contents(Path(sys.argv[sys.argv.index("--resident")+1]))
    stream.recovery=Boot
    original=stream.instrument
    def instrument(self,script):
        s="DMA_CLOCK_ORIGIN=5717856\n"+original(self,script)
        once=split.prev.once
        s=once(s,"local function bind(kind,a,b,fn)",(TB/"resident1245.lua").read_text()+
               "\nlocal function bind(kind,a,b,fn)")
        s=once(s,"  if done then return end","  if not direct or done then return end")
        s=once(s,"local function now()return emu.getState().masterClock end",
               "local function now()return emu.getState().masterClock-5717856 end")
        s=once(s,"side.started(math.max(now(),start))","side.started(math.max(now(),start)+5717856)")
        s=once(s,"if a==0x6000 then return 1 end",
            'if a==0x6000 then assert(now()>=string.unpack("<I4",front_due,5));return 1 end')
        return once(s,'local front=assert(q:read(45)):sub(9)',
            'local front_due=assert(q:read(45));local front=front_due:sub(9)')
    stream.instrument=instrument


if __name__=="__main__":
    check(*map(Path,sys.argv[1:6]),sys.argv[6])
