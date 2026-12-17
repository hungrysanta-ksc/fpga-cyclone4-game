# SPDX-License-Identifier: MIT
"""Generate the independent D1 oracle from 1194, then drive the 1215 pin path."""
import sys
import struct
import binascii
import shutil
from pathlib import Path
from test_nes_sram1211 import simulate,TB,P
from test_nes_unified1214 import WIRE,read_blocks,sha,WIRE_HASH,replace
import test_nes_unified1214 as harness

ROOT=P/"nes-window1215"
ELF=ROOT/"link01/candidate/image.elf"


def decompress(b):
    start,n,crc=struct.unpack(">HHH",b[4:10])
    cells=[]
    i=10
    while i<len(b):
        tag=b[i]
        i+=1
        if tag>=128:
            distance=(1,2,4,33)[(tag>>5)&3]
            for _ in range(1+(tag&31)):
                cells.append(cells[-distance])
        else:
            for _ in range(tag+1):
                cells.append(int.from_bytes(b[i:i+2],"little"))
                i+=2
    assert i==len(b) and len(cells)==n
    assert binascii.crc_hqx(struct.pack("<"+"H"*n,*cells),65535)==crc
    return start,cells


def convert(blocks,cold):
    header=blocks[0][:12]
    gen=header[2:4]
    assert header[:2]==b"\xe0\0" and header[4:6]==b"\x22\x37"
    cells=[]
    j=0
    while True:
        b=blocks[j] if j else blocks[0][12:]
        if b[:2]!=b"\xff\xff":
            break
        at,words=decompress(b)
        assert at==len(cells) and gen==b[2:4]
        cells+=words
        j+=1
    assert b[:2]==b"\xe0\5" and len(cells)==33*(b[6]>>2)
    output=[]
    current=header
    def put(row):
        nonlocal current
        current+=row
        if len(current)>244 or int.from_bytes(row[:2],"big") in (0xe001,0xe002,0xe003,0xe004):
            assert len(current)<=256
            output.append(current)
            current=b""
    if cold:
        for start in range(0,len(cells),4):
            words=b"".join(c.to_bytes(2,"big") for c in cells[start:start+4])
            put(struct.pack(">H",4096+start)+gen+words.rjust(8,b"\0"))
    for block in blocks[j:]:
        i=0
        while i<len(block):
            kind=block[i]>>5
            width=4+(2,1,7,5,7,1,2,8)[kind]
            row=block[i:i+width]
            i+=width
            assert len(row)==width and row[2:4]==gen
            tag=int.from_bytes(row[:2],"big")
            if not cold and tag==0xe005:
                row=row[:4]+b"\x22\x38"+row[6:]
            if not cold and tag in (0xe001,0xe004):
                n=int.from_bytes(row[-4:-2],"big")-len(cells)
                row=row[:-4]+n.to_bytes(2,"big")+row[-2:]
            put(row)
    assert not current
    return output


def schedule(root):
    assert sha(WIRE)==WIRE_HASH
    path=root/"direct.hex"
    with path.open("w") as fp:
        for g,blocks in read_blocks(WIRE).items():
            for i,b in enumerate(convert(blocks,g<907)):
                print(g,i,b.hex(),file=fp)
    harness.WIRE=path
    harness.WIRE_HASH=sha(path)
    harness.CANDIDATE=ELF
    harness.schedule(root/"receiver.txt")


def connect(wd,sources):
    for unit in ("nes_native_spi165","nes_input_times1035"):
        name=unit+".sv"
        shutil.copy(board/name,wd)
        sources.append(name)
    shutil.copy(TB/"host1214.svh",wd)
    shutil.copy(cache,wd/"host.txt")
    replace(wd/"sram1211_input.svh",[
        (".host_ready(1'b1)",".host_ready(host_ready)"),
        (" reg dst_clk=0;",' reg dst_clk=0;\n ' + chr(96) + 'include "host1214.svh"'),
        ("if(host_valid)begin","if(host_valid && host_ready)begin")])
    replace(wd/"driver.sv",[
        ("wire query,release_request;","wire query,release_request,warm_map;"),
        (".cancel(1'b0)",".warm_map(warm_map),.cancel(1'b0)"),
        (".ack_valid(1'b1),.ack_accept(1'b1)",".ack_valid(ack_in),.ack_accept(source_yes)"),
        (".ack_generation(query_generation)",".ack_generation(source_g)"),
        ("wait(popped==pushed);","wait(host_done && popped==pushed);"),
        ("origin=ticks;seal_at", '$display("BEGIN1214 %0d %0d",f,ticks);origin=ticks;seal_at'),
        ("origin,ticks=0,seal_at","origin,seal_at"),
        ("module geometry230_tb;","module geometry230_tb;\n integer ticks=0;"),
        ("if(export_error)$fatal", """if(query && query_kind==0 && f>=907)$fatal(1,"duplicate map %d",f);
   if(export_error)$fatal""")])


if __name__=="__main__":
    if len(sys.argv)==1:
        schedule(ROOT)
    else:
        out,questa,board=map(Path,sys.argv[1:])
        cache=out.parent/"receiver.txt"
        simulate(out,questa,board,False,connect)
