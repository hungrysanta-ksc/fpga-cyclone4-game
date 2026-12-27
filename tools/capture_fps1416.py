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

OUT=LAST.parent/'nes-window1416'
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
    s=s[:s.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_NMI_1416')
end
local last=-1
emu.addEventCallback(function()
 frame=frame+1
 if frame==30 then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function(addr)
   if ((frame>=635 and frame<=675) or (frame>=2300 and frame<=2340) or (frame>=2940 and frame<=3000) or (frame>=2700 and frame<=3610 and frame%30<6)) and frame~=last then
    snap(addr);last=frame
   end
  end,emu.callbackType.exec,a,a)
 end
 if frame>=3612 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    s=s.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;local s=emu.getState()')
    (folder/'demo.lua').write_text(s)
    assert crc32(ROM.read_bytes())==0xc50a8304
    with patch.object(ref,'ROOT',CAP):
        data=ref.run_script('demo',ROM,'demo',CAP,disable_db=True,FRAME=30,SU='false',BLANK_NMI='false')
    frames=[]
    for part in data.split(b'END_NMI_1416')[:-1]:
        k=int(part.split(b' ',1)[0])
        (CAP/f'u{k}.trace').write_bytes(part)
        frames.append(k)
    print(len(frames),frames[:6],frames[-50:])

def state(k):
    data=seed(k,OUT=CAP)
    bank=int((CAP/(k+'.trace')).read_bytes().split(b'\n',1)[0].split()[14])
    assert 0<=bank<8
    data[264:280]=bank.to_bytes(16,'little')
    data[20]&=~8
    return data


if __name__=='__main__':
    import trace_fps1414 as tr
    tr.OUT=OUT
    print(tr.summary(tr.capture()))
    collect()
