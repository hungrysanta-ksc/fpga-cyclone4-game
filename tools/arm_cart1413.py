# SPDX-License-Identifier: MIT
"""Bind 1412 to the verified nes8 board geometries, keeping display scheduling unchanged."""
from play_cart1413 import OUT,OLD,edit
import sys,shutil,re

GAMES={'dds':(0x9f,'mxr',2146),'dds2':(0xbe,'n19r',34529),'ff':(0xc1,'m5f',5857),
       'metal':(0x88,'mxr',2146),'madara':(0xc0,'v26',2658),'ast':(0x85,'ms',2658),'ten':(0xbf,'cool',9826)}
BASE=OLD/'packed'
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
                    d=d.replace(key+b'1412',key+b'1413')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        edit(s/'nes_cartridge_header.h',(' /* Legacy NROM',''' if(!c->submapper && !c->diskdude){
  if(c->format==NES_INES && c->prg_size==262144 && c->work_ram<=1){
   if(!c->wiring && c->mapper==1 && !c->chr_size)return 0x85;
   if(c->chr_size==262144){
    if(!c->wiring && c->mapper==195)return 0x9f;
    if(c->wiring==2 && c->mapper==26)return 0xc0;
   }
  }
  if(c->format==NES_20 && c->wiring==3 && c->work_ram==0x70 && c->prg_size==524288){
    if(c->mapper==19 && !c->chr_size && c->pattern_ram==12)return 0xbe;
    if(c->mapper==192 && c->chr_size==262144 && c->pattern_ram==6)return 0x88;
  }
  if(c->format==NES_20 && c->wiring==2 && !c->chr_size && c->prg_size==1048576){
    if(c->mapper==268 && c->work_ram==0x70 && c->pattern_ram==10)return 0xbf;
    if(c->mapper==5 && c->work_ram==0x90 && c->pattern_ram==7)return 0xc1;
  }
 }
 /* Legacy NROM'''))
        edit(s/'nes_menu_diagnostic.c',(r'fk\000";',r'fk\000n19r\000cool\000v26\000m5f\000";'),
             ('path_offset[66]','path_offset[70]'),('133,137};','133,137,140,145,150,154};'),('index>=66','index>=70'))
        edit(s/'nes_mmc479.h',('return index<66;', 'return index<70;'),
             ('if(i<sizeof config && config[i])', '''if((nes_board_id==0x9f && nes_prg_bytes==262144) || (nes_board_id==0x88 && nes_nr_vertical))return nes_board_id==0x88 ? 88u : 80u;
 if(i<sizeof config && config[i])'''))
        f=s/'nes_h1_stm32.c'
        flags=f.read_text().split("static const uint8_t flags[]={")[1].split("};")[0]
        values=flags.split(",")
        assert len(values)==66 and values[9]=='4'
        values[9]='6'
        edit(f,(flags,','.join(values+['4','4','0','4'])))
        edit(s/'nes_savefile.c',('if(nes_board_id==0xb8)return 34529u*8;', '''if(nes_board_id==0xb8 || nes_board_id==0xbe)return 34529u*8;
    if(nes_board_id==0xbf)return 9826u*8;'''), ('if(nes_board_id==0x91)return 5857u*8;', 'if(nes_board_id==0x91 || nes_board_id==0xc1)return 5857u*8;'))
        edit(s/'nes_savefile.h',('nes_board_id==0x80) ? 32768u','nes_board_id==0x80 || nes_board_id==0xc1) ? 32768u'))
        edit(s/'nes_checkpoint_gpio.inc',('if((nes_board_id==0xbb ||','if((nes_board_id==0xbe || nes_board_id==0xbf || nes_board_id==0xc1 || nes_board_id==0xbb ||'))
        edit(s/'nes_planner211.c',('nes_board_id==0x8d || nes_board_id==0x9c','nes_board_id==0x8d || nes_board_id==0xc0 || nes_board_id==0x9c'))
        # Recover flash from redundant UART startup and selection messages.
        # Retain failures, SD log files, menu output, timers and all SPI operations.
        f=s/'main.c'
        a=f.read_bytes()
        a,n=re.subn(rb'^( +)printf\("(?:AHB[12]ENR=|APB[12]ENR=|SNES GO!|PAIR\\n|test sram|cmd: %d|ROM %s|SNES reset|Recent %s|Autoboot %s|Fav %s|Auto off|Auto %s|loop %x|RTC valid!)[^;\r\n]*\);[ \t]*',rb'\1(void)0;',a,flags=re.M)
        assert n>=14,n
        f.write_bytes(a)
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])

def loader_codes(board):
    # A nonzero error always raises sticky fault on the same clock.
    # While !fault, all four prior diagnostic bits must therefore be zero.
    f=board/'nes_rom_loader.sv'
    d=f.read_text()
    start=d.index(' // 217: mutually exclusive error classes')
    end=d.index('\n end',d.index('error_code[3]<=',start))+5
    body=""" // Reuse registered phase legality from the fault detector.
 wire err5=command_conflict;
 wire err6=stop && (phase[WRITE] || phase[HOLD]);
 always @(posedge mem_clk or posedge reset)begin
  if(reset)error_code<=0;
  else if(active_reset)error_code<=0;
  else if(!fault)begin
   if(commands_blocked)error_code<=err6 ? 4'd6 : 4'd0;
   else if(err5)error_code<=4'd5;
   else begin
    error_code[0]<=illegal_begin || illegal_start;
    error_code[1]<=illegal_end || illegal_start || err6;
    error_code[2]<=illegal_data || err6;
    error_code[3]<=0;
   end
  end
 end"""
    assert 'wire command_conflict=' in d
    f.write_bytes((d[:start]+body+d[end:]).encode())
