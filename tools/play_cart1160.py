"""Capture paired NMI states using the live PRG window after MMC5 setup."""
from prepare_cart1160 import OUT, RAM, Path
from zlib import crc32
import play_cart1153 as base
import sys

def rom(tag):
    crc=0xbc1f179e if tag=='z2' else 0xf9970613
    return next(p for p in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(p.read_bytes())==crc)

def pulses(key):
    return {'start':(8,'frame>=90 and frame<760 and frame%123<6'),
            'a':(1,'frame>180 and frame%29<6'),
            'down':(32,'frame>1360 and frame%280<5')}

if __name__=='__main__':
    base.OUT=OUT
    base.rom=rom
    base.pulses=pulses
    for tag in sys.argv[1:] or RAM:
        base.capture(tag,nmi_offset=262144 if tag=='z2' else 1048576,interval=300,limit=1810)
