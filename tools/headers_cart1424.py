# SPDX-License-Identifier: MIT
"""Differential test of native 1423, expanded 1424 and compact 1424 menu classifiers.

Requires the private generated link trees and MSVC's C11 compiler. No ROM data is
needed. The generated C, executable, raw output and summary stay outside Git.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

PROBES = Path(__file__).resolve().parents[2]/'probes'
ROOT = PROBES/'nes-window1424'
VC = Path('C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat')

# Evaluate the older parser first, allowing only the exact additional legacy
# signature and the seven new layout families. The trainer policy is taken
# from the old menu. None of the new boards accepts trainers.
ORACLE = r'''
unsigned expected(const uint8_t h[16], uint32_t size, unsigned *tag) {
 uint8_t clean[16];
 struct nes_cartridge c;
 *tag=0;
 if (!(h[7]&12) && !memcmp(h+10, "NI 1.3", 6)) {
   memcpy(clean,h,16); memset(clean+10,0,6); h=clean; *tag=1;
 }
 unsigned base=nes_image_id(h,size);
 if(base)return base;
 if(!nes_decode_cart(h,size,&c) || c.console || c.timing || c.console_detail ||
    c.device>1 || c.misc || c.tail_size || c.wiring>3 || c.submapper || c.diskdude)return 0;
 if(c.format==NES_20 && c.mapper==4 && c.wiring==2 && c.prg_size==524288 &&
    c.chr_size==262144 && c.work_ram==0x70 && !c.pattern_ram)return 0x7c;
 if(c.mapper==118 && c.wiring<2 && c.prg_size==131072 && c.chr_size==131072 &&
    !c.pattern_ram && (c.work_ram==0 || c.work_ram==(c.format==NES_20 ? 7 : 1)))return 0x9e;
 if(c.format!=NES_INES || c.work_ram>1)return 0;
 if(c.mapper==71 && c.wiring==1 && c.prg_size==262144 && !c.chr_size && !c.work_ram)return 0xa4;
 if(c.prg_size!=131072)return 0;
 if(!c.chr_size && c.mapper==1 && c.wiring<2)return 0x8a;
 if(!c.chr_size && c.mapper==73 && c.wiring==1)return 0xc4;
 if(c.chr_size==131072 && !c.wiring && !c.work_ram) {
   if(c.mapper==18)return 0xc2;
   if(c.mapper==65)return 0xc3;
 }
 return 0;
}
'''

DRIVER = r'''
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define COUNT(x) (sizeof(x)/sizeof((x)[0]))
#define EACH(i,x) for(unsigned i=0;i<COUNT(x);i++)
unsigned old_id(const uint8_t*,uint32_t);
unsigned expanded_id(const uint8_t*,uint32_t);
unsigned compact_id(const uint8_t*,uint32_t);
unsigned expected(const uint8_t*,uint32_t,unsigned*);
typedef struct {
 unsigned cases, prior, rejected, added, reassigned, lost, bad, compact_diff, ni;
} summary;
static summary s[4];
static unsigned added[2][256], errors;
static unsigned test(unsigned section,const uint8_t *h,uint32_t size) {
 unsigned a=old_id(h,size), b=expanded_id(h,size), c=compact_id(h,size), tag;
 unsigned allow=expected(h,size,&tag);
 summary *p=&s[section];
 p->cases++;
 if(a && a==c)p->prior++;
 if(!c && !a)p->rejected++;
 if(!a && c) {p->added++; added[tag][c]++; p->ni+=tag;}
 if(a && c && a!=c)p->reassigned++;
 if(a && !c)p->lost++;
 if(b!=c)p->compact_diff++;
 if(c!=allow || b!=c || (a && a!=c)){
  p->bad++;
  if(errors++<12){
   printf("MISMATCH %u %u %u %u %u ",size,a,b,c,allow);
   for(int k=0;k<16;k++)printf("%02x",h[k]);
   puts("");
  }
 }
 return c;
}
static uint32_t length(const uint8_t *h) {
 uint64_t n=16+((h[6]&4)?512:0);
 for(int i=0;i<2;i++){
  unsigned hi=(h[7]&12)==8 ? (h[9]>>(4*i))&15 : 0, lo=h[4+i];
  if(hi!=15)n+=((hi<<8)|lo)<<(14-i);
  else if((lo>>2)>31)return UINT32_MAX;
  else n+=((uint64_t)(1+2*(lo&3)))<<(lo>>2);
 }
 return n>UINT32_MAX?UINT32_MAX:(uint32_t)n;
}
static void format(uint8_t *h,unsigned m,unsigned w,unsigned p,unsigned c,unsigned sub,unsigned work,unsigned pat){
 memset(h,0,16); memcpy(h,"NES\032",4);
 h[4]=(uint8_t)p; h[5]=(uint8_t)c;
 h[6]=(uint8_t)((m<<4)|w); h[7]=(uint8_t)((m&240)|8);
 h[8]=(uint8_t)((sub<<4)|(m>>8)); h[10]=(uint8_t)work; h[11]=(uint8_t)pat;
}
int main(void) {
 static const unsigned mappers[]={@MAPPERS@};
 static const unsigned p[]={1,2,4,7,8,9,16,32,64,128};
 static const unsigned c[]={0,1,2,4,8,16,17,32,64,128};
 static const unsigned work[]={0,1,4,7,0x10,0x20,0x40,0x70,0x77,0x80,0x90,255};
 static const unsigned pat[]={0,5,6,7,8,9,10,12,255};
 static const unsigned legacy[]={0,1,2,4,255};
 static const unsigned table[][7]={@TABLE@};
 uint8_t h[16];
 EACH(im,mappers)for(unsigned sub=0;sub<16;sub++)for(unsigned w=0;w<=3;w++)
 EACH(ip,p)EACH(ic,c)EACH(iw,work)EACH(it,pat){
  format(h,mappers[im],w,p[ip],c[ic],sub,work[iw],pat[it]);
  test(0,h,length(h));
 }
 for(unsigned m=0;m<256;m++)for(unsigned w=0;w<8;w++)
 EACH(ip,p)EACH(ic,c)EACH(iw,legacy){
  format(h,m,w,p[ip],c[ic],0,0,0);
  h[7]&=240; h[8]=(uint8_t)legacy[iw];
  uint32_t size=length(h);
  test(1,h,size);
  memcpy(h+11,"NI2.1",5); test(1,h,size);
  memcpy(h+10,"NI 1.3",6); test(1,h,size);
  h[15]^=1;test(1,h,size);
  if(m<16 && !iw){memcpy(h+7,"DiskDude!",9);test(1,h,size);}
 }
 EACH(row,table){
  const unsigned *t=table[row];
  format(h,t[0],t[1],t[4]*8,t[5]*16,0,t[2],t[3]);
  uint32_t n=length(h);
  if(test(2,h,n)!=t[6])return 3;
  test(2,h,n-1);test(2,h,n+1);test(2,h,15);
  for(int j=0;j<16;j++){
   uint8_t tmp=h[j];
   for(unsigned v=0;v<256;v++)if(v!=tmp){
    h[j]=(uint8_t)v; test(2,h,n);
    if(length(h)!=n)test(2,h,length(h));
   }
   h[j]=tmp;
  }
  for(unsigned m=0;m<4096;m++){
   format(h,m,t[1],t[4]*8,t[5]*16,0,t[2],t[3]);
   test(2,h,n);
  }
  for(int i=0;i<2;i++){
   format(h,t[0],t[1],t[4]*8,t[5]*16,0,t[2],t[3]);
   h[9]=(uint8_t)(15<<(4*i));
   for(unsigned v=0;v<256;v++){
    h[4+i]=(uint8_t)v;
    test(3,h,n); test(3,h,length(h));
   }
  }
 }
 EACH(i,s)printf("GROUP %u %u %u %u %u %u %u %u %u %u\n",i,s[i].cases,s[i].prior,
   s[i].rejected,s[i].added,s[i].reassigned,s[i].lost,s[i].bad,s[i].compact_diff,s[i].ni);
 for(int j=0;j<2;j++)for(int i=0;i<256;i++)if(added[j][i])
   printf("ADD %d %02x %u\n",j,i,added[j][i]);
 return errors!=0;
}
'''


def wrapper(src):
    menu = (src/'nes_menu_diagnostic.c').read_text()
    return menu[menu.index('static unsigned read_cart_profile('):menu.index(
        '\n}',menu.index('unsigned nes_image_id('))+2]


def run(trial='arm06', out=ROOT/'differential'):
    out.mkdir(parents=True,exist_ok=False)
    trees = dict(old=PROBES/'nes-window1423/lead', expanded=ROOT/trial, compact=ROOT/trial)
    report = dict(trial=trial,sha256={},groups={},added={},ni13_added={})
    mappers = set()
    for label,root in trees.items():
        src = root/'debug/link/src'
        filename = '../../expanded.h' if label=='expanded' else 'nes_cartridge_header.h'
        header = (src/filename).read_bytes()
        release = root/'release/link/src'
        assert header==(release/filename).read_bytes() and wrapper(src)==wrapper(release)
        report['sha256'][label] = sha256(header).hexdigest()
        mappers.update(map(int,re.findall(rb'c->mapper==([0-9]+)',header)))
        unit = (f'#define nes_image_id {label}_id\n'+header.decode()+'\n'+wrapper(src)+'\n')
        (out/(label+'.c')).write_bytes((unit+(ORACLE if label=='old' else '')).encode())
    table = header.decode().split('layouts[]={',1)[1].split('};',1)[0]
    assert table.count('{')==21
    mappers.update(map(int,re.findall(r'\{(\d+),',table)))
    report.update(table_rows=21,grid_mappers=len(mappers))
    driver = DRIVER.replace('@MAPPERS@',','.join(map(str,sorted(mappers)))).replace('@TABLE@',table)
    (out/'driver.c').write_bytes(driver.encode())
    command = f'call "{VC}" >nul && cl /nologo /utf-8 /std:c11 /O2 /W3 driver.c old.c expanded.c compact.c /Fe:diff.exe'
    with (out/'build.log').open('wb') as log:
        subprocess.run(command,cwd=out,shell=True,stdout=log,stderr=subprocess.STDOUT,check=True)
    with (out/'comparison.log').open('wb') as log:
        subprocess.run(['diff.exe'],executable=str(out/'diff.exe'),cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    columns='cases prior_unchanged both_rejected additions reassigned lost unexpected compact_diff ni13'.split()
    for line in (out/'comparison.log').read_text().splitlines():
        kind,k,*values=line.split()
        if kind=='GROUP':
            group=('nes2_grid','ines_grid','exact_and_mutations','exponent')[int(k)]
            report['groups'][group]=dict(zip(columns,map(int,values),strict=True))
        elif kind=='ADD':
            report['ni13_added' if int(k) else 'added'][values[0]]=int(values[1])
    assert len(report['groups'])==4
    report['totals']={col:sum(g[col] for g in report['groups'].values()) for col in columns}
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':
    trial=sys.argv[1] if len(sys.argv)>1 else 'arm06'
    run(trial,ROOT/'differential'/(sys.argv[2] if len(sys.argv)>2 else trial))
