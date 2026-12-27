# SPDX-License-Identifier: MIT
"""Extend the 1423 ARM loaders by header geometry, including legacy NI tags."""
from play_cart1424 import OUT,edit
import sys,shutil,re

BASE=OUT.parent/'nes-window1423/lead'
GAMES={
 'alien':(0x9e,'mn4',2658),'astro':(0x7c,'m36',2658),'dx':(0x7c,'m36',2658),
 'bubble':(0xae,'cs1',2658),'dizzy':(0xa4,'axd',2658),'metroid':(0x8a,'tb',2658),
 'sai':(0xc2,'jh',2658),'sala':(0xc4,'v73',2658),'spartan':(0xc3,'jh',2658)
}

def compact(f):
    # Exact NES 2.0 layouts with submapper zero, in 128 KiB units. Keep
    # comparison in bytes (exponent-encoded sizes must never round down).
    a=f.read_text()
    def span(first,end):
        nonlocal a
        begin=a.index(first)
        a=a[:begin]+a[a.index(end,begin+1):]
    span(' if(c->format==NES_20 && !c->submapper && c->wiring>=2)', ' if(!c->submapper && !c->diskdude)')
    span('  if(c->format==NES_20 && c->wiring==3 && c->work_ram==0x70',' }\n /* Legacy NROM')
    span(' if(c->format==NES_20 && c->mapper==4 && !c->submapper && c->wiring==2 &&',' if(c->format==NES_20 && c->mapper==4 && c->submapper==1')
    span(' if(c->format==NES_20 && c->mapper==5 && !c->submapper && c->wiring==2 &&',' if(c->mapper==19 && !c->submapper && c->prg_size==c->chr_size')
    span('  if(c->mapper==5 && !c->submapper && c->wiring==2 && c->work_ram==0x70 &&','  if(c->submapper!=1 || c->work_ram)')
    start=a.index(' if(!c->submapper && !c->diskdude)')
    f.write_bytes((a[:start]+''' if(c->format==NES_20 && !c->submapper) {
  static const struct exact_cart {
   uint16_t mapper;
   uint8_t wiring,work,pattern,prg,chr,id;
  } layouts[]={
   {153,2,0x70,7,4,0,0xba},{176,2,0x80,7,4,2,0xbd},
   {5,2,0x77,7,8,0,0xbb},{5,3,0x70,0,8,4,0xbc},
   {19,3,0x70,12,4,0,0xbe},{192,3,0x70,6,4,2,0x88},
   {268,2,0x70,10,8,0,0xbf},{5,2,0x90,7,8,0,0xc1},
   {4,2,0x70,0,4,2,0x7c},{5,2,0x70,0,4,4,0xb7},
   {5,2,0x70,12,8,0,0xb8},{5,2,0x80,12,8,0,0xb9},
   {5,1,7,10,2,0,0xb6},{5,2,0x70,9,8,0,0x91},
   {5,2,0x70,0,4,8,0x90},{5,2,0x70,0,8,8,0x90},
   {5,2,0x77,0,8,2,0x8c},{4,2,0x70,7,4,0,0x7d},
   {5,2,0x70,7,8,0,0x84},{5,2,0x70,7,4,0,0xb5},
   {1,2,0x70,7,2,0,0x85}
  };
  for(unsigned i=0;i<sizeof layouts/sizeof layouts[0];i++){
   const struct exact_cart *l=&layouts[i];
   if(l->mapper==c->mapper && l->wiring==c->wiring && l->work==c->work_ram &&
      l->pattern==c->pattern_ram && (l->prg<<17)==c->prg_size && (l->chr<<17)==c->chr_size)
    return l->id;
  }
 }
'''+a[start:]).encode())

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1423',key+b'1424')
                assert d!=f.read_bytes(),name
                f.write_bytes(d)
        edit(s/'nes_cartridge_header.h',
             ('for(unsigned i=10;i<16;i++) if(h[i]', 'for(unsigned i=!memcmp(h+10,"NI 1.3",6)?16:10;i<16;i++) if(h[i]'),
             ('if(c->mapper==1 && c->wiring==2 && !c->chr_size)return 0x8a;', '''if(!c->diskdude){
    if(c->mapper==1 && c->wiring<=1 && !c->chr_size)return 0x8a;
    if(c->wiring==1 && c->mapper==73 && !c->chr_size)return 0xc4;
    if(!c->wiring && !c->work_ram && c->chr_size==131072){
     if(c->mapper==18)return 0xc2;
     if(c->mapper==65)return 0xc3;
    }
   }
   if(c->mapper==1 && c->wiring==2 && !c->chr_size)return 0x8a;'''),
             ('if(c->mapper==2 && c->wiring==3', '''if(c->mapper==71 && c->format==NES_INES && c->wiring==1 && !c->diskdude &&
    !c->work_ram && c->prg_size==262144 && !c->chr_size)return 0xa4;
 if(c->mapper==2 && c->wiring==3'''),
             ('c->prg_size==262144 && c->chr_size==262144 &&\n    (c->format==NES_INES ? c->work_ram<=1 : (c->work_ram==0 || c->work_ram==7)))return 0x9e;',
              '(c->prg_size==262144 || (c->prg_size==131072 && !c->diskdude)) && c->chr_size==c->prg_size &&\n    (c->format==NES_INES ? c->work_ram<=1 : (c->work_ram==0 || c->work_ram==7)))return 0x9e;'),
             ('if(c->format==NES_20 && c->mapper==4 && c->submapper==1', '''if(c->format==NES_20 && c->mapper==4 && !c->submapper && c->wiring==2 &&
    c->work_ram==0x70 && !c->pattern_ram && c->prg_size==524288 && c->chr_size==262144)return 0x7c;
 if(c->format==NES_20 && c->mapper==4 && c->submapper==1'''))
        edit(s/'nes_menu_diagnostic.c',(r'm5f\000";',r'm5f\000jh\000v73\000";'),
             ('path_offset[70]','path_offset[73]'),('150,154};','150,154,158,158,161};'),('index>=70','index>=73'))
        edit(s/'nes_mmc479.h',('return index<70;', 'return index<73;'),
             ('config[66]={','config[73]={\n  [0xc2-0x7c]=64,[0xc3-0x7c]=68,'),
             ('nes_board_id==0x9e ? 68u','nes_board_id==0x9e ? (nes_prg_bytes==131072 ? 76u : 68u)'))
        f=s/'nes_h1_stm32.c'
        flags=f.read_text().split("static const uint8_t flags[]={")[1].split("};")[0]
        values=flags.split(",")
        assert len(values)==70 and values[14]=='4'
        values[14]='6'
        edit(f,(flags,','.join(values+['1','1','5'])))
        edit(s/'nes_savefile.c',('nes_board_id==0x8a || nes_board_id==0x89','nes_board_id==0x8a || nes_board_id==0x89 || nes_board_id==0xc4'))
        edit(s/'nes_checkpoint_gpio.inc',('nes_board_id==0xad || nes_board_id==0xb0);','nes_board_id==0xad || nes_board_id==0xb0 || nes_board_id==0xc4);'))
        edit(s/'nes_native165_bulk.inc',('nes_board_id==0xad || nes_board_id==0xb0 ||','nes_board_id==0xad || nes_board_id==0xb0 || nes_board_id==0xc4 ||'))
        # One expected FPGA ID per profile. Match the previous ternary's precedence,
        # including the initial family IDs shared by multiple cartridges.
        f=s/'nes_run136.inc'
        a=f.read_text()
        lo=a.index(' static const unsigned char family[')
        hi=a.index(' if(!sd_query_id(io,&s,initial',lo)
        before=a[lo:hi]
        table={int(k,16):int(v,16) for k,v in re.findall(r'\[(0x\w+)\s*-\s*0x94\]=(0x\w+)',before)}
        assert table[0x9e]==0xe0 and table[0xae]==0xdf
        table.update({0x90:0xdc,0x83:0xd9,0xa1:0xd9,0x88:0xd5,0x7c:0xdd,0x8b:0xdd,
                      0x81:0xdf,0xaf:0xdf,0x82:0xd2,0xa4:0xd2,0x8e:0xce,0x84:0xcd,0xb5:0xcd,
                      0x7e:0xcc,0x7f:0xcc,0x80:0xcb,0x86:0xcb,0x85:0xc9,0x8f:0xc9,0x93:0xc8,
                      0x89:0xdd,0x96:0xdd,0xc2:0xe9,0xc3:0xe9})
        initial=','.join(hex(table.get(i,i)) for i in range(0x7c,0xc5))
        f.write_bytes((a[:lo]+f''' static const unsigned char family[]={{ {initial} }};
 unsigned index=nes_board_id-0x7cu;
 if(index>=sizeof family)return false;
 unsigned initial=family[index];
'''+a[hi:]).encode())
        shutil.copyfile(s/'nes_cartridge_header.h',root/mode/'expanded.h')
        compact(s/'nes_cartridge_header.h')
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
