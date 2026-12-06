from play_cart1146 import OUT,PRIOR,CARTS
from prepare_cart1129 import edit,copytree
from shutil import copyfile

def board(name):
    b=OUT/name
    copytree(OUT.with_name('nes-cart1128')/'s1rom',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h94",f"snapshot<={{8'h{CARTS[name][0]:02x}"))
    f=b/'cart_nrom.sv'
    if name=='ser32':
        from prepare_cart1126 import constrain_address
        constrain_address(b)
        # Fully disabled rows may use the backdrop only after every pixel agrees.
        stripe=OUT.with_name('nes-cart1106')/'m4sc'
        for filename in ('nes_native_frame201.sv','nes_patch_capture181.sv','nes_native_raster181.sv'):
            copyfile(stripe/filename,b/filename)
        edit(f,("128 KiB CHR ROM","32 KiB CHR ROM"),("22'h200000 | chr);","22'h200000 | chr[14:0]);"),
             ("22'h200000 | prediction;","22'h200000 | prediction[14:0];"))
        edit(b/'nes_probe.sv',("20'h1ffff","20'h07fff"))
        for unit in ('nes_rom_loader','nes_rom_boot','nes_source_epoch207'):
            edit(b/(unit+'.sv'),("20'h40000","20'h28000"))
        edit(b/'nes_rom_service.sv',("22'h220000","22'h208000"))
        # count_update already admits only reset, STOP, BEGIN and completed RELEASE.
        # Remove the phase fanout on the data inputs, retaining the original enable.
        edit(b/'nes_rom_loader.sv',
             ('!active_reset && phase[RELEASE] && !stop;', '!active_reset && !accepted_load_begin && !stop;'),
             ('count_begin && load_chr32 && !active_reset','accepted_load_begin && load_chr32 && !active_reset && !stop'))
        return
    # Conflict writes need the current bank's ROM byte before the latch clock.
    m3=OUT.with_name('nes-cart1130')/'m3'
    for unit in ('rtl/nes.v','rtl/ppu.sv'):copyfile(m3/unit,b/unit)
    edit(b/'nes_probe.sv',("mapper_flags(64'd1)","mapper_flags(64'd11)"))
    body=f.read_text().split('wire [25:0] mapper_state;')[0]
    body+='''// Mapper 11. The shared CPU bus supplies data AND the current ROM byte.
reg [5:0] page;
wire [3:0] next_chr=game158_preview_write && prg_ain[15] ? prg_din[7:4] : page[5:2];
always @(posedge clk) begin
 if(reset)page<=0;
 else if(SaveStateBus_load && SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_Adr==32)
  page<=SaveStateBus_Din[5:0];
 else if(ce && prg_write && prg_ain[15])page<={prg_din[7:4],prg_din[1:0]};
end
assign SaveStateBus_Dout=SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==0 ? {58'd0,page} : 64'd0;
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
                prg_ain[15] ? {8'd0,page[1:0],prg_ain[14:0]} : 25'h3fffff;
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign prg_conflict=prg_ain[15];
assign prg_dout=prg_ain[15:8];
assign vram_ce=chr_ain_orig[13];
assign vram_a10=chr_ain_orig[10];
assign chr_aout=vram_ce ? {11'h740,chr_ain_orig[10:0]} : {5'h10,page[5:2],chr_ain_orig[12:0]};
assign game148_hint_physical={5'h10,next_chr,game148_hint_logic[12:0]};
'''+'assign chr_allow=0;'+(m3/'cart_nrom.sv').read_text().split('assign chr_allow=0;')[1]
    f.write_bytes(body.encode())

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_planner211.c',('nes_board_id!=0x99)', 'nes_board_id!=0x99 && nes_board_id!=0xae)'))
    edit(s/'nes_cartridge_header.h',(' if(c->mapper==2 && c->wiring==3',""" if(!c->diskdude && !c->submapper && !c->pattern_ram && c->prg_size==131072) {
  if(c->mapper==1 && c->wiring<=1 && c->chr_size==32768 &&
     (c->format==NES_INES ? c->work_ram<=1 : (!c->work_ram || c->work_ram==7)))return 0xae;
  if(c->mapper==11 && c->wiring==1 && !c->work_ram && c->chr_size==131072)return 0xaf;
 }
 if(c->mapper==2 && c->wiring==3"""))
    edit(s/'nes_menu_diagnostic.c',(r'"ux512\0";',r'"ux512\0" "ser32\0" "cd11\0";'),('index>=50','index>=52'))
    edit(s/'nes_mmc479.h',('return index<50;', 'return index<52;'),
         ('return nes_board_id==0xad','return (nes_board_id&0xfe)==0xae || nes_board_id==0xad'))
    edit(s/'nes_savefile.c',('nes_board_id==0x9b && id.rom_bytes==0x28000u','(nes_board_id==0x9b || nes_board_id==0xae) && id.rom_bytes==0x28000u'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1145',b'debug1146').replace(b'DEBUG1145',b'DEBUG1146').replace(b'edition=1145',b'edition=1146'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    for name in CARTS:board(name)
    for mode in ('debug','release'):arm(mode)
