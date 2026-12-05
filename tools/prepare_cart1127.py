"""Common CNROM boot configuration. Keep the 128 KiB extension separate."""
from prepare_cart1125 import ROOT, edit, Path, copytree, crc32
from prepare_cart1126 import OUT as PRIOR
OUT=PRIOR.with_name('nes-cart1127')
CARTS={'m3':(0x81,15,15,1)}
GAMES={'moai':('m3',0x4a958fc4),'tetris':('m3',0x6118313f)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/test').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    b=OUT/'m3'
    copytree(PRIOR/'nr0',b,dirs_exist_ok=True)
    p=b/'cart_nrom.sv'
    p.write_text(p.read_text().split('// BEGIN configuration')[0]+"""
// Stable until STOP. Preserve the original M3 checkpoint word and lane.
wire [1:0] mask=flags[18:17];
reg [1:0] bank;
wire [1:0] next_bank=(game158_preview_write && prg_ain[15]) ? prg_din[1:0]&mask : bank;
always @(posedge clk) begin
 if(reset)bank<=0;
 else if(SaveStateBus_load && SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_Adr==32)
   bank<=SaveStateBus_Din[1:0]&mask;
 else if(ce && prg_write && prg_ain[15])bank<=prg_din[1:0]&mask;
end
assign SaveStateBus_Dout=SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==0 ? {62'd0,bank} : 64'd0;
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
    {10'd0,prg_ain[14] & ~flags[15],prg_ain[13:0]};
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign prg_conflict=prg_ain[15] && !flags[16];
assign prg_dout=prg_ain[15:8];
assign game148_hint_physical={7'h40,next_bank,game148_hint_logic[12:0]};
assign vram_ce=chr_ain_orig[13];
assign vram_a10=flags[14] ? chr_ain_orig[10] : chr_ain_orig[11];
assign chr_aout=vram_ce ? {11'h740,vram_a10,chr_ain_orig[9:0]} : {7'h40,bank,chr_ain_orig[12:0]};
assign chr_allow=0;
assign Savestate_MAPRAMReadData=0;
assign chr_dout=8'hff;
assign audio=audio_in;
assign has_savestate=1;
assign {irq,prg_bus_write,prg_conflict_d0,has_flashsaves,
 has_chr_dout,mapper_addr,mapper_data_out,mapper_prg_write,mapper_ovr,diskside}='0;
endmodule
""")
    edit(b/'rtl/nes.v',
        ('div_cpu==11 && !ppu_ce &&\n                mr_int && prg_addr[15] && prg_allow;',
         """!ppu_ce && prg_addr[15] &&
                ((div_cpu==11 && mr_int && prg_allow) || (div_cpu==9 && mw_int && prg_conflict));"""),
        ('assign rom_cpu_address_valid=mr_int && prg_addr[15] && prg_allow;',
         'assign rom_cpu_address_valid=prg_addr[15] && ((mr_int && prg_allow) || (mw_int && prg_conflict));'),
        ('assign rom_cpu_sample=!sprite_wait &&','assign rom_cpu_sample=(cart_ce && prg_write && prg_conflict) || !sprite_wait &&'),
        ('game158_preview_write(mw_int &&','game158_preview_write(mw_int && (!prg_conflict || cart_cpu_ready) &&'),
        ('//159 MMC3 writes do not consume ROM data (this adapter has conflict=0).','// CNROM conflict writes consume the tagged ROM byte at cart_ce.'))
    edit(b/'nes_probe.sv',('[1:0] nr_config','[4:0] nr_config'),("48'd0,nr_config","45'd0,nr_config"),("20'h01fff","20'h07fff"))
    edit(b/'nes_live_joint.sv',('[1:0] nr_config_raw','[4:0] nr_config_raw'),('[1:0] nr_meta','[4:0] nr_meta'))
    edit(b/'nes_spi_boot.sv',('[1:0] nr_config','[4:0] nr_config'),('.short_prg(nr_config[1]),','.short_prg(nr_config[1]),.bank_mask(nr_config[4:3]),'))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'ha7","snapshot<={8'h81"),('[1:0] nr_config','[4:0] nr_config'),
        ('nr_config<={pending_arg[2],pending_arg[3]}','nr_config<={pending_arg[6:4],pending_arg[2],pending_arg[3]}'),
        ("((arg&8'hf2)!=8'h02)","((arg&8'h82)!=8'h02 || arg[6:5]==2'b10)"))
    # File pages are 8 KiB. PRG occupies two or four pages; subtract
    # only in the page bits. CHR row/plane interleaving remains unchanged.
    total="{(short_prg ? 7'd3 : 7'd5)+{5'd0,bank_mask},13'd0}"
    def pattern(a):
        return f"({a}[15] || (short_prg && {a}[14]))"
    def chr_addr(a):
        return "{7'h40,"+a+"[14:13] ^ {short_prg,1'b0},"+a+"[12:0]}"
    for n in ('nes_rom_loader','nes_rom_boot'):
        edit(b/(n+'.sv'),('input wire short_prg,load_begin','input wire [1:0] bank_mask,input wire short_prg,load_begin'),
            ("short_prg ? 20'h06000 : 20'h0a000",total))
    edit(b/'nes_rom_loader.sv',("short_prg ? loaded_bytes[14] : loaded_bytes[15]",pattern('loaded_bytes')),
         ("{9'h100,loaded_bytes[12:0]}",chr_addr('loaded_bytes')))
    edit(b/'nes_rom_boot.sv',('.short_prg(short_prg),','.bank_mask(bank_mask),.short_prg(short_prg),'),
        ('(short_prg ? check_address[14] : check_address[15])',pattern('check_address')),
        ("{9'h100,check_address[12:0]}",chr_addr('check_address')),
        ("((short_prg ? 20'h04000 : 20'h08000) | raw_check_address[12:0])",
         "{5'd0,raw_check_address[14:0]} + (short_prg ? 20'h04000 : 20'h08000)"))
    edit(b/'nes_source_epoch207.sv',("(loaded_bytes!=20'h06000 && loaded_bytes!=20'h0a000)",
        "!(loaded_bytes==20'h06000 || loaded_bytes==20'h08000 || loaded_bytes==20'h0a000 || loaded_bytes==20'h0c000 || loaded_bytes==20'h10000)"))
    edit(b/'nes_rom_service.sv',("22'h202000","22'h208000"))
    with (b/'board.sdc').open('a') as f:
        for i in range(2,5):
            path=f" -from [cdc181_exact {{nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_spi_check:control|nr_config[{i}]}}] -to [cdc181_exact {{nes_live_joint:core|nr_meta[{i}]}}]\n"
            f.write("\nset_max_delay 11.904"+path+"set_false_path -hold"+path)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    p=s/'nes_cartridge_header.h'
    src=p.read_text().replace('Legacy horizontal CNROM and MMC5 retain','Ambiguous MMC5 layouts retain')
    src=''.join(line for line in src.splitlines(True) if not ('c->mapper==3 ' in line and 'return 0x81' in line))
    anchor=' if(!c->mapper &&'
    assert src.count(anchor)==1
    p.write_text(src.replace(anchor,""" if(c->mapper==3 && c->submapper<=2 && c->wiring<=1 &&
    (c->prg_size==16384 || c->prg_size==32768) &&
    (c->chr_size==8192 || c->chr_size==16384 || c->chr_size==32768) &&
    !c->pattern_ram && (c->work_ram==0 || (c->format==NES_INES && c->work_ram==1)))return 0x81;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',('nes_nr_vertical;', 'nes_nr_vertical,nes_cn_direct;'),
        ('nes_nr_vertical=header[6]&1u;', """nes_nr_vertical=header[6]&1u;
   nes_cn_direct=(header[7]&12u)==8u && (header[8]>>4)==1u;"""))
    edit(s/'nes_mmc479.h',('extern uint8_t nes_nr_vertical;',"""extern uint8_t nes_nr_vertical,nes_cn_direct;
/* 6:5 CHR bank mask, 4 direct write, 3 vertical CIRAM, 2 mirrored PRG. */
#define NES_CN_FLAGS ((((nes_cart_bytes-nes_prg_bytes)/8192u-1u)<<5)|(nes_cn_direct?16u:0u))"""),
        ('(nes_board_id==0xa7 ? ((nes_prg_bytes', '((nes_board_id==0x81 || nes_board_id==0xa7) ? ((nes_board_id==0x81?NES_CN_FLAGS:0u)|(nes_prg_bytes'))
    edit(s/'nes_savefile.c',('nes_board_id==0x81 && id.rom_bytes==0x10000u',
        'nes_board_id==0x81 && (id.rom_bytes==0x6000u || id.rom_bytes==0x8000u || id.rom_bytes==0xa000u || id.rom_bytes==0xc000u || id.rom_bytes==0x10000u)'))
    file,crc=('nes_h1_stm32.c','expected_crc') if mode=='debug' else ('nes_retail_preload1054.inc','~crc')
    edit(s/file,(f' || (nes_board_id==0x81 && header[6]==0x30 && {crc}!=0x6118313fu)',''),
        ('if(nes_board_id==0xa7 &&',f'if(nes_board_id==0x81 && {crc}==0x6118313fu)nes_nr_vertical=1;\n if(nes_board_id==0xa7 &&'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1126',b'debug1127').replace(b'DEBUG1126',b'DEBUG1127').replace(b'edition=1126',b'edition=1127'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
