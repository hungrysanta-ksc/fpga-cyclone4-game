# SPDX-License-Identifier: MIT
"""Reconstruct the palace fixture locally from the 1b slot. No ROM data in git."""
import struct
import sys
from pathlib import Path
from zlib import crc32
from test_fps1438 import SAVE,rom,run,change
from test_boards1338 import replay
from test_fps1439 import PALACE as root, SCENE as key
from prepare_fps1439 import BASE
import probe_surom1085 as ref
import seed_cool_cart1413 as seed


def snapshot():
    save=SAVE.read_bytes()
    assert len(save)==78644 and int.from_bytes(save[8:12],'little')==crc32(rom('ten').read_bytes())
    assert save[44:46]==bytes.fromhex('bfc2')
    assert rom('ten').read_bytes()[16+0xfc2bd:16+0xfc2c0]==bytes.fromhex('4cb3c2')
    ref.ROOT=root
    scripts=root/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    t=Path('tools')
    init=(t/'survey_slot_cart1426.lua').read_text()
    init=init.replace('11024','68368').replace('8976','66320').replace('13072','70416').replace('{m.nesInternalRam','{m.nesChrRam,784,65536},{m.nesInternalRam')
    init=init.replace(' local regs=', ''' for i=0,3 do put(0x6000+i,bits(35,i*8,255)) end
 local regs=''').replace('2*bits(33,39,255),2*bits(33,47,255)','2*bits(33,39,255)+bits(35,48,1),2*bits(33,47,255)+bits(35,49,1)').replace('bits(34,24,63),bits(34,30,63)','bits(34,24,63)+64*bits(34,58,3),bits(34,30,63)+64*bits(34,60,3)')
    init=init.replace('assert(elapsed<=24)', 'assert(elapsed<=1200)').replace('preroll==30','preroll==25')
    # The saved PC is on the last operand of JMP $C2B3.
    init=init.replace("return bits(1,16,255)","return 0x4c")
    src=Path('tests/nes-functional/play1102.lua').read_text()
    src=src[:src.index(' local dq=')]+''' emu.setInput({a=frame>=@DELAY@ and (frame-@DELAY@)%@PERIOD@<5},0)
'''+src[src.index('end,emu.eventType.inputPolled)'):]
    init=init.replace(' put(0xa000,', ''' for i,v in ipairs(regs) do profile[i]=v end
 sel=mode+bits(33,7,7)
 mir=1-bits(33,12,1);ram=128*bits(33,31,1)+64*bits(33,35,1);latch=bits(33,15,255);irq=bits(33,13,1)
 put(0xa000,''')
    src=src.replace('local function dump', 'local profile=regs\n'+init+'\nlocal function dump').replace('frame=frame+1','if not restored then return end;frame=frame+1').replace('if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end','')
    (scripts/'snap.lua').write_text(src)

    ref.run_script(key,rom('ten'),'snap',root,disable_db=True,HEX=save[36:].hex(),
                   FRAME=3360,DELAY=300,PERIOD=90,HKROM="false",SU="false",BLANK_NMI="false")


def adapt(tb):
    tb=seed.adapt(tb)
    return change(tb,"pr,ppu_valid,","pr,(init_done && pa[21:16]==6'h20),")


def baseline():
    seed.ROOT=root
    d=root/'ref'/key
    d.mkdir(exist_ok=True,parents=True)
    # Same outer mapper registers as the slot, no intervening outer writes.
    outer=SAVE.read_bytes()[36+35*8:36+35*8+4]
    assert outer==bytes([0,64,0,128])
    (d/'events').write_bytes(b''.join(struct.pack('<HHB',0,0x6000+i,v) for i,v in enumerate(outer)))
    state=seed.seed(key,OUT=root)
    run(key,OUT=root,GAMES={key:('cool',0)},CARTS={'cool':(0xbf,20,16,1)},
        seed=lambda _:state,rom=lambda _:rom('ten'),buttons=0,adapt=adapt,record_trace=True,pins_only=True)
    replay(key,root/'cool',root)


if __name__=='__main__':
    if sys.argv[1]=='mesen':
        snapshot()
    else:
        import shutil
        assert sys.argv[1]=='baseline'
        shutil.copytree(BASE/'cool',root/'cool',dirs_exist_ok=True)
        baseline()
