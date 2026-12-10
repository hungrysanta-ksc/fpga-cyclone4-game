"""Capture a running CNROM game and the next frame, recording the resolved bus value."""
from prepare_cart1127 import OUT, ROOT, rom, GAMES
from play_cart1102 import capture
import probe_surom1085 as ref
import sys

def play(key,frame=1350):
    previous=ref.ROOT
    try:
        for offset,path in enumerate((OUT,OUT/'following')):
            lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace(
                ' bank=v',' bank=v & emu.read(a,m.nesMemory)').replace(
                ' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@')
            f=path/'tests/nes-functional/play1102.lua'
            f.parent.mkdir(exist_ok=True,parents=True)
            f.write_text(lua)
            ref.ROOT=path
            capture(key,frame+offset,OUT=path,rom=rom)
    finally:ref.ROOT=previous

if __name__=='__main__':
    for key in sys.argv[1:] or GAMES:play(key)
