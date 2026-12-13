# SPDX-License-Identifier: MIT
"""Capture at map_word185/slot return, before sealing or committing either bank."""
import argparse
from pathlib import Path
import shutil
import tempfile
import os
import subprocess
from measure_nes_aperture1164 import ROOT,sha
from run_nes_geometry230 import ROM_SHA


def capture(out,rom):
    assert sha(rom)==ROM_SHA
    out.mkdir(parents=True)
    src=ROOT.parent/"probes/nes-delta231/test07"
    wires=ROOT.parent/"probes/nes-geometry230/rtl02"
    gcc=Path("C:/altera_standard/25.1std/questa_fse/gcc-7.4.0-mingw64vc16/bin/gcc.exe")
    with tempfile.TemporaryDirectory(prefix="slots1187-") as temp:
        wd=Path(temp)
        for ext in ("*.c","*.inc","*.h","palette.bin"):
            for f in src.glob(ext):shutil.copy(f,wd)
        p=wd/"host.c";s=p.read_text()
        at="static bool write_slot("
        s=s.replace(at,r'''static FILE *updates,*bindings;
static unsigned char visited[512], packet[259];
static unsigned entries,ordinal;
static FILE *wire;
static void flush1187(unsigned gen,unsigned final){
 unsigned payload=3*entries;
 memset(packet,0,17);
 packet[0]=0xe1;packet[1]=0x3a;packet[9]=gen;packet[10]=gen>>8;
 packet[11]=ordinal;packet[12]=ordinal>>8;packet[13]=payload;packet[16]=final;
 unsigned crc=65535;
 for(unsigned i=0;i<17+payload;i++){
  crc^=(unsigned)packet[i]<<8;
  for(unsigned j=0;j<8;j++)crc=((crc<<1)^((crc&32768)?0x1021:0))&65535;
 }
 packet[17+payload]=crc>>8;packet[18+payload]=crc;
 assert(fwrite(packet,1,19+payload,wire)==19+payload);
 ordinal=final?0:ordinal+entries;entries=0;
}
static void change1187(unsigned g,unsigned a,unsigned v){
 unsigned pos=17+3*entries;
 packet[pos]=a;packet[pos+1]=a>>8;packet[pos+2]=v;
 fprintf(updates,"%u %u %u\n",g,a,v);
 if(++entries==80)flush1187(g,0);
}
void issue1187(unsigned gen,unsigned at,unsigned value){
 const unsigned target=cache.target;
 for(unsigned lane=0;lane<2;lane++){
  unsigned addr=at+lane,byte=(value>>(8*lane))&255;
  visited[addr/8]|=1u<<(addr%8);
  if(banks[target].map[addr]!=byte)change1187(gen,addr,byte);
 }
}
'''+at)
        s=s.replace("calls++;","calls++;fprintf(bindings,\"%u %u %u %u %u\\n\",q->generation,q->kind,q->slot,q->tag,q->mask);",1)
        s=s.replace("assert(argc==6);","wire=fopen(\"wire.bin\",\"wb\");updates=fopen(\"changes.txt\",\"w\");bindings=fopen(\"bindings.txt\",\"w\");assert(updates && bindings);assert(argc==6);")
        # A word not covered by this frame inherits the actual last display.
        # It can differ from the alternating target and has no slot callback.
        s=s.replace("assert(nes_native_video231_plan", "memset(visited,0,sizeof visited);assert(nes_native_video231_plan")
        s=s.replace("assert(cache.prepared);verify_bank();", r'''assert(cache.prepared);
 for(unsigned addr=0;had && addr<4096;addr++){
  if(visited[addr/8]&(1u<<(addr%8)))continue;
  unsigned char v=banks[cache.active].map[addr];
  if(v!=banks[cache.target].map[addr])change1187(r.generation,addr,v);
 }
 flush1187(r.generation,1);verify_bank();''')
        p.write_text(s)
        p=wd/"nes_planner211.c";s=p.read_text()
        a=" if(p->map[at]!="
        assert s.count(a)==1
        p.write_text(s.replace(a," extern void issue1187(unsigned,unsigned,unsigned);issue1187(p->generation,at,word);\n"+a))
        env=dict(os.environ,PATH=str(gcc.parent)+os.pathsep+os.environ["PATH"])
        subprocess.run([gcc,"-O2","-std=c11",*[f.name for f in wd.glob("*.c")],"-o","host.exe"],cwd=wd,env=env,check=True)
        with (out/"planner.log").open("wb") as log:
            subprocess.run([wd/"host.exe",wires,rom.resolve(),"905","975",src],cwd=wd,env=env,stdout=log,check=True)
        for f in ("changes.txt","bindings.txt","wire.bin"):shutil.copy(wd/f,out/f)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("rom",type=Path)
    a=p.parse_args();capture(a.out,a.rom)
