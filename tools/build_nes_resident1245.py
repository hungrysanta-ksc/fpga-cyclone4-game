# SPDX-License-Identifier: MIT
"""One board ROM for reset, the legacy receiver, menu, direct display and recovery."""
from pathlib import Path
import struct
import sys
from build_nes_warm1244 import stage as previous, build
from build_nes_restart1244 import replace
from replay_nes_recover1243 import Direct, Recovery
from receiver_nes1205 import image
from measure_nes_port1165 import Code


class Resident(Recovery):
    @staticmethod
    def handoff(c):
        Recovery.handoff(c)
        assert bytes(c.data[-4:])==bytes.fromhex("4c 00 80 db")
        c.data[-2]=0x9b

    @staticmethod
    def link(base,code):
        assert base==0xa000 and len(code)<=2048
        return code


def program():
    stream=object.__new__(Direct)
    code,entry=image(True,True,True,True,stream.service,recovery=Resident)
    for a,g in ((0x52,906),(0x54,905)):
        key=struct.pack("<BHBH",0xa9,g,0x8d,a)
        assert code.count(key)==1
        code=code.replace(key,struct.pack("<BHBH",0xa9,g-904,0x8d,a))
    return code,entry


def dispatch():
    # The loader has restored DBR=0 and the checked receiver. Only the first
    # standalone scroll packet and a live, non-cold bank pair select direct.
    c=Code(0x9b60)
    m=c.absolute
    c.emit(0xa5,2)
    c.branch(0xf0,"legacy")  # successful warm check, never re-enter direct
    m(0xad,0x6001)
    c.branch(0x30,"legacy")
    m(0xad,0x6000)
    c.branch(0xf0,"legacy")
    c.emit(0xc2,0x20)
    for a,value in ((0x6004,37),(0x400000,0x502),(0x400002,0),
                    (0x400004,2),(0x400006,0),(0x400008,2),
                    (0x40000a,0),(0x40000c,21),(0x40000e,0)):
        if a<65536:m(0xad,a)
        else:c.long(0xaf,a)
        m(0xc9,value)
        c.branch(0xd0,"narrow")
    c.emit(0xe2,0x20)
    c.long(0xaf,0x41040c)
    c.emit(0x29,0xcc,0xc9,0x40)
    c.branch(0xd0,"legacy")
    m(0xad,0x6001)
    c.branch(0x30,"legacy")
    m(0x4c,0xa000)
    c.label("narrow")
    c.emit(0xe2,0x20)
    c.label("legacy")
    c.long(0x5c,0x7e2000)
    return bytes(c.finish())


def pack(data):
    code,_=program()
    jump=dispatch()
    b=bytearray(data)
    assert len(b)==7168 and b[0xcd:0xd1]==bytes.fromhex("5c00207e")
    assert len(jump)<=159 and set(b[0x1b60:0x1bff])=={255}
    b[0xcd:0xd1]=bytes.fromhex("4c609bea")
    b[0x1b60:0x1b60+len(jump)]=jump
    b+=code.ljust(2048,b"\xff")
    return bytes(b)


def cart(data):
    assert len(data)==9216
    rom=bytearray([255])*32768
    rom[:0x1c00]=data[:0x1c00]
    rom[0x7fc0:]=data[0x13c0:0x1400]
    rom[0x13c0:0x1400]=bytes([255])*64
    rom[0x2000:0x2800]=data[0x1c00:]
    return rom


def contents(b):
    words=(b/"sink-program.hex").read_text().splitlines()
    assert len(words)==1024 and all(len(w)==18 for w in words)
    return b"".join(map(bytes,zip(*(bytes.fromhex(w)[::-1] for w in words))))


def stage(b):
    previous(b)
    f=b/"sink-program.hex"
    data=pack(bytes.fromhex(f.read_text()))
    rows=[data[i::1024][::-1].hex() for i in range(1024)]
    f.write_bytes(("\n".join(rows)+"\n").encode())
    assert contents(b)==data
    replace(b/"nes_sink_bus165.sv",[
        ("reg [7:0] program_rom[0:7167];","reg [71:0] program_rom[0:1023];"),
        ("reg [7:0] rom_data;reg [23:0] tag;", """reg [71:0] rom_row;reg [23:0] tag;
 // Eight 1024 x 9 ROMs. The ninth byte column holds $A400..$A7FF.
 wire [2:0] rom_col=tag[14] ? 3'd4 : tag[13] ? 3'd7 : tag[12:10];
 wire [7:0] rom_data=(tag[13] && tag[10] && !tag[14]) ?
                     rom_row[71:64] : rom_row[8*rom_col+:8];"""),
        ("||address[14:0]>=15'h7fc0;", "||address[14:11]==4'h4||address[14:0]>=15'h7fc0;"),
        ("rom_data<=program_rom[address_sync[12:0] & {1'b1,{2{!address_sync[14]}},10'h3ff}];",
         "rom_row<=program_rom[address_sync[9:0]];")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
