"""Check each mixed cartridge through the final ARM links and their FAT state files."""
import argparse
import json
import struct
import zlib
from pathlib import Path
from check_cart_state1059 import state
from check_ff3_sd1043 import Machine, fat16
from check_nes_retail_return1054 import run
from prepare_mixed_owner1068 import OUT
from probe_mixed1067 import CASES


def check(mode, mapper):
    board=0x87 if mapper==191 else 0x88
    size=(1890 if mapper==191 else 2146)*8
    name,crc=CASES[mapper]
    image=(Path.home()/"Downloads/test"/name).read_bytes()
    assert zlib.crc32(image)==crc
    src=OUT/mode/"link/src"
    fw=(src/"obj-nes-100/firmware.stm").read_bytes()
    count,crc_fw,inv=struct.unpack_from("<III",fw,8)
    assert fw[:4]==b"STM3" and count+512==len(fw)<=212992 and zlib.crc32(fw[512:])==crc_fw==inv^0xffffffff
    machine=Machine(src,fat16())
    addr=0x0807fc00
    h=image[:16]
    for header,expected in ((h,board),(h[:10]+bytes((0,h[11]))+h[12:],0),
                            (h[:11]+bytes((7,))+h[12:],0)):
        machine.u.mem_write(addr,header)
        assert machine.call("nes_image_id",addr,len(image))==expected
    proof=dict(flash_bytes=len(fw),header_cases=3,
               restored_bytes=state(board,crc,len(image)-16,size,root=OUT,mode=mode),
               battery_bytes=8192)
    if mode=="release":
        proof["launch"]=run(board,OUT,1,raw=image,image=f"/sd2snes/nes-{mapper}.bi3",expected_prg_bytes=524288)
    (OUT/f"{mode}-{mapper}.json").write_text(json.dumps(proof,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("debug","release"))
    parser.add_argument("mapper",type=int,choices=(191,192))
    args=parser.parse_args()
    check(args.mode,args.mapper)
