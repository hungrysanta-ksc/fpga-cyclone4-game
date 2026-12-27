# SPDX-License-Identifier: MIT
"""Replay the first MMC3 logo using the same pattern fetches for both collectors."""
import shutil
import struct
from unittest.mock import patch

from play_cart1424 import OUT as OLD, rom, CARTS as CRC, REPO
from play_cart1102 import capture
from test_cart1102 import seed, run
from test_cart1137 import display
from compare_cart120 import render
from plan_cart1106 import fields
import loader_cart1102
import probe_surom1085 as ref

OUT = OLD.parent/'nes-window1425'
ORIGINAL = OLD.parent/'nes-window1361/trial01/m36'
CARTS = {'m36': (0x7c, 19, 18, 1)}
SOURCE = 'tests/nes-functional/play1102.lua'
RESET = """local out=assert(io.open(@OUT@,"wb"))
local ctrl,mask,frame,ppu,mmc,maxline=0,0,0,0,0,0
local function reg(a,v)
 if (a&7)==0 then ctrl=v elseif (a&7)==1 then mask=v end
 local y=emu.getState()['ppu.scanline']
 if y>7 and y<232 then ppu=ppu+1;maxline=math.max(maxline,y) end
end
emu.addMemoryCallback(reg,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v) mmc=mmc+1 end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 out:write(string.pack('<I2BBI2I2B',frame,ctrl,mask,ppu,mmc,maxline))
 for i=0,255 do out:write(string.char(emu.read(i,emu.memType.nesSpriteRam))) end
 ppu,mmc,maxline=0,0,0
 if frame==390 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""


def demand(key):
    """Estimate fragment counts from OAM, then check a real PPU field separately."""
    from bubble_cart1424 import owners
    data = (OUT/'startup'/(key+'.bin')).read_bytes()
    assert len(data) == 390 * 265
    seen = {}
    for i, (field, ctrl, mask, ppu, mmc, y, oam) in enumerate(
            struct.iter_unpack('<HBBHHB256s', data), start=1):
        assert field == i
        if 8 <= field <= 362:
            assert ctrl & 32 and mask & 24 == 24
            if oam not in seen:
                seen[oam] = [len(owners(oam, primary)) for primary in (False, True)]
            assert seen[oam] == [136, 73]
    return dict(first=8, last=362, samples=355, by_rank=136, by_owner=73)


# First active MMC3 splits observed in the two no-input sequences.
SPLIT = {'astro': 366, 'dx': 620}


def transition():
    for game, frame in SPLIT.items():
        for step in (0,1):
            folder = OUT/'startup'/('following' if step else '')
            with patch.object(ref, 'ROOT', folder):
                key = game+'split'
                capture(key, frame+step, OUT=folder, rom=lambda _:rom(game), disable_db=True)
                assert int((folder/(key+'.trace')).read_bytes().split(b' ', 1)[0]) == frame+step


def reference():
    root = OUT/'startup'
    script = root/'tests/nes-functional/reset.lua'
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(RESET)
    with patch.object(ref, 'ROOT', root):
        for game in ('astro', 'dx'):
            data = ref.run_script(game, rom(game), 'reset', root, disable_db=True)
            (root/(game+'.bin')).write_bytes(data)
            print(game, demand(game))
    lua = (REPO/SOURCE).read_text()
    start = lua.index(' local dq=')
    lua = lua[:start]+' emu.setInput({},0)\n'+lua[lua.index('end,emu.eventType.inputPolled)'):]
    for n, folder in enumerate([root, root/'following']):
        f = folder/SOURCE
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(lua)
        with patch.object(ref, 'ROOT', folder):
            for game in ('astro', 'dx'):
                capture(game, 180+n, OUT=folder, rom=rom, disable_db=True)
                assert int((folder/(game+'.trace')).read_bytes().split(b' ', 1)[0]) == 180+n


def playing():
    """Use the 1424 input sequence. Check the initial state before comparing pixels."""
    folder = OUT/'playing'
    script = folder/SOURCE
    script.parent.mkdir(exist_ok=True, parents=True)
    lua = (REPO/SOURCE).read_text()
    controls = ('start=frame>=90 and frame<560 and frame%109<5,a=frame>600 and frame%37<6,'
                'right=frame>=650 and frame%160<62,b=frame>650 and frame%13<4')
    script.write_text(lua[:lua.index(' local dq=')]+' emu.setInput({'+controls+'},0)\n'
                      +lua[lua.index('end,emu.eventType.inputPolled)'):])
    with patch.object(ref, 'ROOT', folder):
        for game in SPLIT:
            for n in (1200, 1201):
                key = game+str(n)
                capture(key,n,OUT=folder,rom=lambda _:rom(game),disable_db=True)
                state = (folder/(key+'.trace')).read_bytes().split(b'\x89PNG')[0]
                assert int(state.split()[0]) == n
                if n == 1200:
                    assert state == (OLD/'sim01'/(key+'.trace')).read_bytes()[:-4]


def redisplay(key, trial):
    """Only the collector differs. Replay the exact CPU/PPU bus trace."""
    prior = OUT/'intro/primary'
    folder = OUT/'intro'/trial
    folder.mkdir(exist_ok=True,parents=True)
    board = OUT/'astro'/trial/'m36'
    if not (folder/'m36').exists():
        shutil.copytree(board,folder/'m36')
    for file in board.rglob('*'):
        if file.is_file() and file.name not in ('nes_native_raster181.sv','nes_native_planes165.sv','nes_native_compact181.sv'):
            assert file.read_bytes()==(prior/'m36'/file.relative_to(board)).read_bytes()
    game = 'astro' if key.startswith('astro') else 'dx'
    (folder/'following').mkdir(exist_ok=True)
    if key.endswith('1200'):
        source = OUT/'playing'/(game+'1201.png')
    else:
        source = prior/'following'/(key+'.png')
    shutil.copyfile(source,folder/'following'/(key+'.png'))
    shutil.copyfile(prior/(key+'-pins.txt'),folder/(key+'-pins.txt'))
    display(key,OUT=folder,GAMES={key:('m36',CRC[game])},edition=1425)
    log = (folder/f'replay-1425-{key}-vsim.log').read_text(errors='replace')
    cap = next(line for line in log.splitlines() if 'CAPTURE pins' in line)
    print(cap,flush=True)
    assert 'valid=1 errors=0000000 patcherr=00' in cap


def compare_rank(root, key):
    tb = (loader_cart1102.TESTS/'replay1106.sv').read_text()
    tb = tb.replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb = tb.replace('%d %h %h %h %h','%d %b %h %h %h')
    # Strip only the 6-bit owner extension. Keep flip, priority and palette.
    tb = tb.replace('logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb = tb.replace('.obj_attribute(obj_attribute)', ".obj_attribute({obj_attribute[7:5],3'b0,obj_attribute[1:0]})")
    files = 'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    log = loader_cart1102.run('rank-'+key, ORIGINAL, 'replay1106', tb, files,
                              OUT=root, pins=root/(key+'-pins.txt'))
    print(next(line for line in log.splitlines() if 'CAPTURE pins' in line), flush=True)


def replay(key, trial, *, gameplay=False, split=False):
    root = OUT/'intro'/trial
    board = OUT/'astro'/trial/'m36'
    assert board.is_dir()
    root.mkdir(parents=True, exist_ok=True)
    if not (root/'m36').exists():
        shutil.copytree(board, root/'m36')
    game = key
    if split:
        key += "split"
    if gameplay:
        key += '1200'
        data = (OLD/'sim01'/(key+'.trace')).read_bytes()
    else:
        data = (OUT/'startup'/(key+'.trace')).read_bytes()
        (root/'following').mkdir(exist_ok=True)
        shutil.copyfile(OUT/'startup/following'/(key+'.png'), root/'following'/(key+'.png'))
    (root/(key+'.trace')).write_bytes(data)
    state = seed(key, OUT=root)
    state[20] &= ~8

    def adapt(tb):
        cfg = ".wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0),"
        for start in ('nes_probe core(', 'nes_rom_early service('):
            assert tb.count(start) == 1
            tb = tb.replace(start, start+cfg)
        return tb.replace('%d %h %h %h %h','%d %b %h %h %h')

    games = {key: ('m36', CRC[game])}
    if not (root/(key+'-pins.txt')).exists():
        run(key, OUT=root, GAMES=games, CARTS=CARTS, seed=lambda _:state, rom=lambda _:rom(game),
            adapt=adapt, record_trace=True, buttons=0, pins_only=not gameplay)
    if not gameplay and not split:
        compare_rank(root, key)
    display(key, OUT=root, GAMES=games, edition=1425)
    log = (root/f'replay-1425-{key}-vsim.log').read_text(errors='replace')
    print(next(line for line in log.splitlines() if 'CAPTURE pins' in line), flush=True)


def report(key, trial, arm):
    root = OUT/'intro'/trial
    old = (OUT/'intro/primary'/f'rank-{key}-vsim.log').read_text(errors='replace')
    failure = next(line for line in old.splitlines() if 'CAPTURE pins' in line)
    assert 'valid=0 errors=0002000' in failure and 'objects=128' in failure
    result = render(root, key, 1425, arm, CARTS, ('m36', CRC[key]), rom(key).read_bytes()[16+524288:])
    result.update(original=failure, objects=len(fields(key, OUT=root, edition=1425)[2]))
    print(key, result, flush=True)
    return result


if __name__ == '__main__':
    reference()
    transition()
    playing()
