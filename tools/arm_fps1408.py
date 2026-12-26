# SPDX-License-Identifier: MIT
"""Extend 1407 by decoded cartridge geometry. No ROM-name or digest overrides."""
import sys,shutil
from play_fps1408 import OUT,OLD,edit

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(OLD/'lazy'/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1407',key+b'1408')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        edit(s/'nes_cartridge_header.h',(' /* Legacy NROM', ''' if(c->format==NES_20 && !c->submapper && c->wiring>=2){
  if(c->prg_size==524288 && c->wiring==2 && c->pattern_ram==7){
   if(c->mapper==153 && c->work_ram==0x70 && !c->chr_size)return 0xba;
   if(c->mapper==176 && c->work_ram==0x80 && c->chr_size==262144)return 0xbd;
  }
  if(c->mapper==5 && c->prg_size==1048576){
   if(c->wiring==2 && c->work_ram==0x77 && c->pattern_ram==7 && !c->chr_size)return 0xbb;
   if(c->wiring==3 && c->work_ram==0x70 && !c->pattern_ram && c->chr_size==524288)return 0xbc;
  }
 }
 /* Legacy NROM'''))
        edit(s/'nes_menu_diagnostic.c',(r'm5w\000";',r'm5w\000b153\000m5j\000m5a\000fk\000";'),('path_offset[62]','path_offset[66]'),('120,120};','120,120,124,129,133,137};'),('index>=62','index>=66'))
        edit(s/'nes_mmc479.h',('return index<62;','return index<66;'),('config[62]={','config[66]={\n  [0xbb-0x7c]=64,'))
        edit(s/'nes_h1_stm32.c',('4,5,0,4,4};','4,5,0,4,4,4,4,0,4};'))
        edit(s/'nes_savefile.c',('(nes_board_id==0x90 && (id.rom_bytes','(nes_board_id==0xbc && id.rom_bytes==0x180000u) || (nes_board_id==0x90 && (id.rom_bytes'),
             ('if(nes_board_id==0xb9)return','if(nes_board_id==0xbb)return 3809u*8;\n    if(nes_board_id==0xbd)return 3682u*8;\n    if(nes_board_id==0xb9)return'))
        edit(s/'nes_savefile.h',('nes_board_id==0xb9 ? 16384u','(nes_board_id==0xb9 || nes_board_id==0xbd) ? 16384u'))
        edit(s/'nes_checkpoint_gpio.inc',('((nes_board_id&0xfe)==0xb8 ||','(nes_board_id==0xbb || (nes_board_id&0xfe)==0xb8 ||'))
        edit(s/'nes_resident211.c',('nes_board_id==0x88 && page!=2','nes_board_id==0xbd ? page>=2 : nes_board_id==0x88 && page!=2'))
        # Remove redundant serial announcements in ROM loader. File paths and on-screen diagnostics are unchanged.
        import re
        f=s/'memory.c'
        data=f.read_bytes()
        for msg in (b'Combo Header Check...',b'Combo Transition...',b'Setting menu features...',b'Setting cmd=0x55...',b'BSX Flash cart image',b'BSX load /sd2snes/bsxbios.bin',b'BSX load /sd2snes/bsxpage.bin',b'check MSU...',b'resetting SNES'):
            data,n=re.subn(rb'^ +printf\("'+re.escape(msg)+rb'(?:\\n)?"\);[ \t]*\r?$',b'  (void)0;',data,flags=re.M)
            assert n==1,(msg,n)
        f.write_bytes(data)
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__': prepare(OUT/sys.argv[1])
