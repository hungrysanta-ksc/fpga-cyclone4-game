"""Compare an inconsistent legacy header with controlled CNROM variants."""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct,sys
from zlib import crc32
import probe_surom1085 as ref
from play_cart1102 import capture
from prepare_cart1129 import OUT as PRIOR,ROOT
OUT=PRIOR.with_name("nes-cart1130")
BOARD=OUT.with_name('nes-cart1127')
CARTS={'m3':(0x81,15,14,1)}
GAMES={'city':('m3',0xd6aa21b6)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def play(kind,frame):
    data=bytearray(rom('city').read_bytes())
    assert data[:16]==b'NES\x1a\x02\x02'+bytes(10)
    if kind in ('horizontal','vertical'):
        data[6:9]=bytes((48+int(kind=='vertical'),8,32))
    path=OUT/kind if kind!='db' else OUT
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace(
        'frame>=90 and (frame<740','frame>=90 and (frame<110').replace(
        'local shots={}', 'local shots={}\nlocal banks={}').replace(
        ' bank=v',""" local bus=emu.read(a,m.nesMemory)
 bank=v & bus & 1
 banks[#banks+1]=string.pack('<I2I2BB',frame,a,v,bus)""").replace(
        'png,table.concat(shots)',"png,table.concat(shots),'BANKTRACE',table.concat(banks)").replace(
        ' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@')
    prev=ref.ROOT
    try:
        with TemporaryDirectory() as folder:
            f=Path(folder)/'test.nes'
            f.write_bytes(data)
            for offset,d in enumerate((path,path/'following') if kind=='db' else (path,)):
                script=d/'tests/nes-functional/play1102.lua'
                script.parent.mkdir(parents=True,exist_ok=True)
                script.write_text(lua)
                ref.ROOT=d
                capture('city',frame+offset,OUT=d,rom=lambda key:f,disable_db=kind!='db')
                for png in d.glob('city-shot*.png'):
                    png.write_bytes(png.read_bytes().split(b'BANKTRACE')[0])
    finally:ref.ROOT=prev

if __name__=='__main__':
    for k in sys.argv[2:] or ['db','vertical','horizontal','original']:play(k,int(sys.argv[1]))
