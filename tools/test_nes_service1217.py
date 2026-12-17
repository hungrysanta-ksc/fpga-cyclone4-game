# SPDX-License-Identifier: MIT
"""Replay linked section-5 enqueue and exact retired E0 on shared pins."""
import sys
import struct
import shutil
import binascii
from pathlib import Path
import test_nes_paced1216 as pace
from test_nes_direct1215 import P,TB,simulate,replace
from run_nes_input_arm1192 import REGS,SPI,crc

ROOT=P/"nes-window1217"
ELF=ROOT/"link02/candidate/image.elf"
CTX=0x20018000
DATA=CTX+256


class Output(pace.Receiver):
    def transfer(self,uc,addr,size,userdata):
        ctx,tx,rx,n=(uc.reg_read(r) for r in REGS)
        if ctx==0:
            uc.reg_write(REGS[0],int(not self.cancel))
            return
        p=bytes(uc.mem_read(tx,n))
        self.events.append((p,self.insns))
        if p[0]==0xe1:
            assert n==40 and p[1:-2]==self.packet
            assert int.from_bytes(p[-2:],"big")==binascii.crc_hqx(p[:-2],65535)
        else:
            assert p==b"\xe0"+bytes(19)
            uc.mem_write(rx,self.reply)
        uc.reg_write(REGS[0],1)


def packets(out):
    m=Output(ELF)
    m.cancel=False
    # Callback stubs stand for a ready shared bus and the external RUN guard.
    guard=SPI-16
    m.uc.mem_write(guard,b"\x01\x20\x70\x47")
    m.uc.mem_write(CTX,struct.pack("<IIIII",0,SPI|1,guard|1,CTX,4))
    m.uc.mem_write(CTX+35,b"\1")
    stats=[]
    with out.open("w") as f:
        for g in range(907,976):
            serial=g-905
            data=(P/f"nes-delta231/test07/frame{g-1}.metadata").read_bytes()[5152:5173]
            p=struct.pack("<BBHIHHHH",2,5,g-907,serial,serial,0,21,0)+data
            m.packet=p
            m.uc.mem_write(DATA,p)
            assert m.call("nes_window184_enqueue",[CTX,DATA,len(p)])
            tx,i=m.events[0]
            body=bytes([247,2])+struct.pack(">HH",g-906,g-906)+bytes([0,2])+p[2:10]+b"\x65\x9a"
            m.reply=b"\0"+body+bytes([crc(body,8)])
            before=m.insns
            assert m.call("nes_window184_drain",[CTX,DATA+128])
            e,j=m.events[0]
            assert bytes(m.uc.mem_read(DATA+128,12))==body[6:]
            stats.append((i,before-i,j,m.insns-j))
            print((tx+m.reply).hex(" "),file=f)
    return stats


def connect(wd,sources):
    pace.pins.connect(wd,sources)
    for unit in ("nes_sink_spi165","nes_e0_store1194"):
        name=unit+".sv"
        shutil.copy(pace.pins.board/name,wd)
        sources.append(name)
    shutil.copy(TB/"service1217.svh",wd)
    shutil.copy(ROOT/"output.txt",wd)
    replace(wd/"host1214.svh",[
      (" initial begin",' `include "service1217.svh"\n initial begin'),
      ("jobs=$fopen",'side_fd=$fopen("output.txt","r");jobs=$fopen'),
      ("#(wait14*7.67045);","""if(j14==0 && g14>=907 && side_g!=g14)begin
           side_g=g14;side_step=0;
         end
         if(j14==0 && g14>=907 && side_step<2)begin
           fork
             begin #(wait14*7.67045);end
             side_io();
           join
           side_step++;
         end else #(wait14*7.67045);"""),
      ("if(op14==209)begin","""if(op14==209)begin
       if(j14==0 && g14>=907 && (side_g!=g14 || side_step!=2))$fatal(1,"no service window");""")])


if __name__=="__main__":
    if len(sys.argv)==1:
        pace.ELF=ELF
        assert pace.schedule(ROOT)==(4370,138)
        print(sorted(set(packets(ROOT/"output.txt"))))
    else:
        out,questa,pace.pins.board=map(Path,sys.argv[1:])
        pace.pins.cache=ROOT/"receiver.txt"
        simulate(out,questa,pace.pins.board,False,connect)
