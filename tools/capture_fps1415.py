# SPDX-License-Identifier: MIT
"""Private NMI inputs from the unassisted US demo, then actual AXD pin capture."""
from pathlib import Path
from unittest.mock import patch
import sys, shutil
from zlib import crc32
import probe_surom1085 as ref
from prepare_fps1414 import OUT as LAST, REPO, TREE, RTL
from test_cart1102 import run,seed
from play_boards1344 import chip
import test_cart1134 as pins

OUT=LAST.parent/'nes-window1415'
CAP=OUT/'capture'
ROM=Path.home()/'Downloads/frame/Contra (U) [!].nes'

def collect():
    folder=CAP/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    s=(REPO/'tests/nes-functional/play1102.lua').read_text()
    s=s[:s.index(' bank=v')]+""" regs[1]=v;mir=(v>>4)&1
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
"""+s[s.index('local function dump'):]
    s=s[:s.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_NMI_1415')
end
local last=-1
emu.addEventCallback(function()
 frame=frame+1
 if frame==30 then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function(addr)
   if ((frame>=900 and frame<1500 and frame%30<6) or (frame>=3480 and frame<=3540)) and frame~=last then
    snap(addr);last=frame
   end
  end,emu.callbackType.exec,a,a)
 end
 if frame>=3550 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    s=s.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;local s=emu.getState()')
    (folder/'demo.lua').write_text(s)
    assert crc32(ROM.read_bytes())==0xc50a8304
    with patch.object(ref,'ROOT',CAP):
        data=ref.run_script('demo',ROM,'demo',CAP,disable_db=True,FRAME=30,SU='false',BLANK_NMI='false')
    frames=[]
    for part in data.split(b'END_NMI_1415')[:-1]:
        k=int(part.split(b' ',1)[0])
        (CAP/f'u{k}.trace').write_bytes(part)
        frames.append(k)
    print(len(frames),frames[:6],frames[-50:])

def state(k):
    data=seed(k,OUT=CAP)
    assert data[41]&32 and data[40]&16
    bank=int((CAP/(k+'.trace')).read_bytes().split(b'\n',1)[0].split()[14])
    assert 0<=bank<8
    data[264:280]=bank.to_bytes(16,'little')
    data[20]&=~8
    return data

def primary(key):
    from prepare_fps1415 import BOARD
    from test_cart1134 import spi
    games={key:(TREE,0xc50a8304)}
    def adapt(tb):
        if key=='u1204':
            tb=tb.replace('int frame=0;frame<2;', 'int frame=0;frame<1;').replace('visible pixels=122880','visible pixels=61440')
        return tb.replace('nes_rom_early service(',"nes_rom_early service(.ax_small(1'b0),").replace(
            'nes_probe core(',"nes_probe core(.ax_small(1'b0),.ux_config(4'd9),").replace(
            '%d %h %h %h %h','%d %b %h %h %h')
    if not (BOARD/(key+'-pins.txt')).exists():
        run(key,OUT=BOARD,GAMES=games,CARTS={TREE:chip('contra')},seed=state,rom=lambda _:ROM,
            buttons=0,adapt=adapt,record_trace=True,pins_only=key!='u1204')
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
    tb=tb.replace('logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
    tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run('replay-1415-'+key,BOARD/TREE,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=BOARD,pins=BOARD/(key+'-pins.txt'))
    print('PASS primary',key,flush=True)

def scene(key):
    if not (OUT/TREE).exists():shutil.copytree(RTL/TREE,OUT/TREE)
    def adapt(tb):
        return tb.replace('nes_rom_early service(',"nes_rom_early service(.ax_small(1'b0),").replace(
            'nes_probe core(',"nes_probe core(.ax_small(1'b0),.ux_config(4'd9),")
    run(key,OUT=OUT,GAMES={key:(TREE,0xc50a8304)},CARTS={TREE:chip('contra')},
        seed=state,rom=lambda _:ROM,buttons=0,adapt=adapt,record_trace=True,pins_only=True)
    with patch.object(pins,'OUT',OUT):
        pins.replay(key,OUT/TREE,'replay-1415-')
    print('PASS',key,flush=True)

if __name__=='__main__':
    if not sys.argv[1:]:collect()
    else:
        for k in sys.argv[1:]:
            if k.startswith('boot-'):
                import test_boards1344 as driver
                dest=OUT/k[5:]
                driver.boundary(dest)
                for tree in driver.CARTS: driver.boot(dest,tree)
                print('PASS AXD boot',flush=True)
            elif k=='checkpoint':
                from prepare_fps1415 import BOARD
                from test_boards1344 import spi
                spi.checkpoint(OUT=BOARD,CARTS={TREE:chip('contra')},cart_name=TREE,scene='u1204')
            elif k.startswith('primary-'):primary(k[8:])
            else:scene(k)
