"""Replay the physical files at the checkpoint walker after the loader STOP test."""
from pathlib import Path
import struct
import zlib
from prepare_cart1087 import CARTS, ROOT

def save_file(m,slot=1):
    suffix = "Fire Emble" if m==10 else "Magic Kid "
    return Path.home()/"Downloads"/f"{CARTS[m][3]:08x}-60000-{slot}a-{suffix}.nsv"


def verified(m,slot):
    data=save_file(m,slot).read_bytes()
    h=struct.unpack_from("<9I",data)
    assert h[:7]==(0x5353454e,1,CARTS[m][3],0x60000,slot,21264 if slot else 8192,1)
    assert h[7:]==(zlib.crc32(data[36:]),zlib.crc32(data[:32])) and len(data)==36+h[5]
    return data


def physical_slot(m,path,tmp,tb,original,raw):
    assert path==save_file(m) and zlib.crc32(raw)==CARTS[m][3]
    data=verified(m,1)
    (tmp/"physical.hex").write_text("".join(f"{v:016x}\n" for v, in struct.iter_unpack("<Q",data[36:])))
    monitor=original[original.index(" reg [5:0] reference_pixels"):original.index(" function automatic byte file_byte")]
    monitor=monitor.replace('for(int frame=0;frame<2;frame++)','for(int frame=0;frame<1;frame++)')
    monitor=monitor.replace('FF3 restored=%d visible pixels=122880','restored=%d visible pixels=61440')
    return tb[:tb.index(' initial begin\n  fd=')]+monitor+(ROOT/"tests/nes-functional/cart_slot1087.svh").read_text()+"\nendmodule"


if __name__=="__main__":
    from test_cart_resume1059 import run
    for m in CARTS:
        run(m,user_slot=save_file(m))
