# SPDX-License-Identifier: MIT
"""Private gameplay fixtures. Cartridge selection never uses these test checksums."""
from pathlib import Path
from zlib import crc32
import sys
from unittest.mock import patch
from prepare_boards1331 import OUT,REPO
import play_cart1139 as ref

CAP=OUT/'captures'
CARTS=ref.CARTS
GAMES=dict(ref.GAMES,usa=('tf',0x5df3b524),flash=('tf',0xfa4e78d1),
           basket=('tf',0xa4da1390),avengers=('tf',0x85cf16e0))


def rom(game):
    return next(p for folder in ('test','nes2','nes4','nes5')
                for p in (Path.home()/'Downloads'/folder).glob('*.nes')
                if crc32(p.read_bytes())==GAMES[game][1])


def start(game):
    work=CAP/'start'
    f=work/'tests/nes-functional/play1102.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[:lua.index(' local dq=')]+""" emu.setInput({},0)
"""+lua[lua.index('end,emu.eventType.inputPolled)'):]
    # Only the first active NMI is required. A game may skip the next NMI.
    lua=lua.replace('local function snap(a)','local pending=false\nlocal function snap(a)')
    lua=lua.replace(' if frame<@FRAME@',' if pending or frame<@FRAME@')
    lua=lua.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"out:write(png,'END_FIRST_NMI');pending=frame")
    f.write_text(lua.replace(' frame=frame+1',' if pending and frame==pending+1 then out:write(emu.takeScreenshot());out:close();emu.stop(0);return end\n frame=frame+1'))
    with patch.object(ref.ref,'ROOT',work):
        data=ref.ref.run_script(game+'-raw',rom(game),'play1102',work,disable_db=True,
                                FRAME=1,SU='false',HKROM='false',BLANK_NMI='false')
    first,second=data.split(b'END_FIRST_NMI')
    snapshot=work/(game+'.trace')
    if snapshot.exists():assert snapshot.read_bytes()==first
    snapshot.write_bytes(first)
    (work/'following').mkdir(exist_ok=True)
    (work/'following'/(game+'.png')).write_bytes(second)
    print(game,first.splitlines()[0],flush=True)


if __name__=='__main__':
    if '--extra' in sys.argv:
        sys.argv.remove('--extra')
        CAP=CAP/'extra'
    CAP.mkdir(exist_ok=True)
    with patch.object(ref,'OUT',CAP),patch.object(ref,'rom',rom):
        for task in sys.argv[1:]:
            if task=='start':
                for game in GAMES:start(game)
                continue
            game,n=task.split('=')
            # Avoid sending another Start after entering the Flash playfield.
            original=ref.ref.run_script
            def execute(*args,**kwargs):
                if game=='flash':
                    f=CAP/'tests/nes-functional/play1102.lua'
                    f.write_text(f.read_text().replace('frame<1200','frame<1060'))
                return original(*args,**kwargs)
            with patch.object(ref.ref,'run_script',execute):
                ref.play(game,int(n))
