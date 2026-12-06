"""Bandai 256+256 KiB. Keep b159 (128 KiB CHR) and its checkpoints untouched."""
from prepare_cart1129 import edit,copytree
from play_cart1141 import ROOT,OUT as PRIOR
from pathlib import Path
from zlib import crc32
OUT=PRIOR.with_name('nes-cart1142')
CARTS={'b159x':(0xa9,18,18,1),'b16e':(0xaa,18,18,1)}
GAMES={'z1':('b159x',0x2688c123),'z3':('b16e',0xae9a9c3d)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'b159x'
    copytree(OUT.with_name('nes-cart1135')/'b159',b,dirs_exist_ok=True)
    edit(b/'nes_probe.sv',("20'h1ffff","20'h3ffff"))
    edit(b/'nes_rom_service.sv',("22'h220000","22'h240000"),('[16:0]','[17:0]'),("{2'b00,(use_prefetch","{1'b0,(use_prefetch"))
    edit(b/'nes_source_epoch207.sv',("20'h60000","20'h80000"))
    edit(b/'nes_rom_boot.sv',("20'h60000","20'h80000"),('check_address[16:0]','check_address[17:0]'))
    edit(b/'nes_rom_loader.sv',("20'h60000","20'h80000"),("{5'd0,loaded_bytes[16:0]}","{4'd0,loaded_bytes[17:0]}"))
    f=b/'cart_nrom.sv'
    s=f.read_text()
    f.write_text(s[:s.index('// Byte-aligned selection')]+"""// Preserve all eight CHR address bits in each slot, including checkpoints.
reg [63:0] chr;
"""+s[s.index('reg [3:0] bank;'):])
    edit(f,("state0={2'd0,mirror,bank,packed_chr}", "state0=chr"),
         ("state1 : 64'd0","state1 : SaveStateBus_Adr==34 ? {58'd0,mirror,bank} : 64'd0"),
         ("32:begin {mirror,bank}<=SaveStateBus_Din[61:56];chr<=restored_chr;end","32:chr<=SaveStateBus_Din;\n   34:{mirror,bank}<=SaveStateBus_Din[5:0];"),
         ("{1'b0,prg_din[6:0]}","prg_din"),("wire [6:0] hint=preview ? prg_din[6:0]", "wire [7:0] hint=preview ? prg_din"),
         ("+:7]","+:8]"),("{5'h10,","{4'h8,"))

def eeprom256():
    b=OUT/'b16e'
    copytree(OUT/'b159x',b,dirs_exist_ok=True)
    # RECEIVE is asynchronously cleared in reset and stays cleared through
    # release. Do not route the reset tree back through SPI status bit 40.
    # SPI selection, request acceptance and the PSRAM pins keep reset gates.
    edit(b/'nes_rom_loader.sv',("assign load_ready=!active_reset && !fault && phase[RECEIVE]", "assign load_ready=!fault && phase[RECEIVE]"))
    edit(b/'nes_probe.sv',("64'd159","64'd16"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'ha9","snapshot<={8'haa"))
    edit(b/'nes_checkpoint_memory.sv',("state_address[12:7]","state_address[12:8]"),("(i==PRG)?7:11","(i==PRG)?8:11"))
    f=b/'cart_nrom.sv'
    edit(f,("mapper 159","mapper 16.5"),("first 128 bytes","first 256 bytes"),
         ("MASTER_ACK=6;","MASTER_ACK=6,CHIP=7;"),("reg [6:0] pointer","reg [7:0] pointer"),
         ("state1={4'd0","state1={3'd0"),("SaveStateBus_Din[59:0]","SaveStateBus_Din[60:0]"),
         ("6'd0,pointer","5'd0,pointer"),("di ? IDLE : ADDR","di ? IDLE : CHIP"))
    s=f.read_text()
    f.write_text(s[:s.index('     ADDR:begin')]+"""     CHIP,WRITE_DATA:begin data<={data[6:0],di};count<=count+1'b1;end
     ADDR:begin pointer<={pointer[6:0],di};count<=count+1'b1;end
     ACK_ADDR,ACK_WRITE:serial_out<=0;
     READ_DATA:begin serial_out<=data[7];data<={data[6:0],1'b0};count<=count+1'b1;end
     MASTER_ACK:begin reading<=!di;data<=mapper_data_in;end
     default:;
    endcase
    else if(scl && !ck)case(phase)
     CHIP:if(count==8)begin
      phase<=data[7:1]==7'h50 ? ACK_ADDR : IDLE;
      reading<=data[0];
     end
     ACK_ADDR:begin
      phase<=reading ? READ_DATA : ADDR;
      data<=mapper_data_in;count<=0;serial_out<=1;
     end
     ADDR:if(count==8)phase<=ACK_WRITE;
     ACK_WRITE:begin count<=0;serial_out<=1;phase<=WRITE_DATA;end
     MASTER_ACK:begin count<=0;serial_out<=1;phase<=reading ? READ_DATA : IDLE;end
     READ_DATA,WRITE_DATA:if(count==8)begin
      phase<=phase==READ_DATA ? MASTER_ACK : ACK_WRITE;
      pointer<=pointer+1'b1;serial_out<=1;
     end
"""+s[s.index('     default:;',s.index('     ACK_WRITE:begin')):])


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',
         (' if(c->mapper==159 &&', ''' /* Legacy mapper 16 has no serial type. Both loaders resolve it before BEGIN. */
 if(c->mapper==16 && !c->diskdude && c->prg_size==262144 && c->chr_size==262144 &&
    !c->pattern_ram && ((c->format==NES_INES && !c->wiring && !c->work_ram) ||
     (c->format==NES_20 && c->submapper==5 && c->wiring==2 && c->work_ram==0x20)))return 0xaa;
 if(c->mapper==159 &&'''),
         ('c->chr_size==131072 && !c->pattern_ram &&\n    (c->format==NES_20 ? c->work_ram==0x10','(c->chr_size==131072 || c->chr_size==262144) && !c->pattern_ram &&\n    (c->format==NES_20 ? c->work_ram==0x10'))
    edit(s/'nes_menu_diagnostic.c',(r'"b159\0";',r'"b159\0" "b16e\0";'),('index>=46','index>=47'),
         ('board="t48x";','board="t48x";\n    if(id==0xa9 && nes_cart_bytes==0x80000u)board="b159x";'))
    edit(s/'nes_mmc479.h',('return index<46;', 'return index<47;'),
         ('extern uint32_t nes_content_crc;', '''extern uint32_t nes_content_crc;
/* The three known old 16 dumps even share the same battery-less header.
 * Never map the low-port FCG game to either serial board. */
static inline int nes_bandai_resolve(const uint8_t *h,uint32_t crc){
 if(nes_board_id!=0xaa || (h[7]&12)==8)return 1;
 if(crc==0x2688c123u)nes_board_id=0xa9;
 else if(crc!=0xae9a9c3du)return 0;
 nes_cart_battery=2;
 return 1;
}'''))
    edit(s/'nes_savefile.h',('return nes_board_id==0xa9 ? 128u', 'return nes_board_id==0xaa ? 256u : nes_board_id==0xa9 ? 128u'))
    if mode=='debug':
        edit(s/'nes_h1_stm32.c',('!=((ff3_next_slot && nes_board_id==0x8f','!=((ff3_next_slot && nes_board_id==0xa9 && nes_content_crc==0x2688c123u)?0xaa:(ff3_next_slot && nes_board_id==0x8f'),
             (' if(nes_board_id==0xa8){',''' if(!nes_bandai_resolve(header,expected_crc)){r->result=NES_MCU_LOAD_HEADER;goto cleanup;}
 if(nes_board_id==0xa9 && NES_CART_BYTES==0x80000u)image="/sd2snes/nes-b159x.bi3";
 if(nes_board_id==0xa8){'''))
    else:
        edit(s/'nes_retail_preload1054.inc',(' if(nes_board_id==0xa8){',''' if(!nes_bandai_resolve(header,~crc)){r->result=NES_MCU_LOAD_HEADER;goto closed;}
 if(nes_board_id==0xa8){'''),
             (' if(nes_board_id==0x8f)image=', ''' if(nes_board_id==0xa9 && NES_CART_BYTES==0x80000u)image="/sd2snes/nes-b159x.bi3";
 if(nes_board_id==0x8f)image='''))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1141',b'debug1142').replace(b'DEBUG1141',b'DEBUG1142').replace(b'edition=1141',b'edition=1142'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    eeprom256()
    for mode in ('debug','release'):arm(mode)
