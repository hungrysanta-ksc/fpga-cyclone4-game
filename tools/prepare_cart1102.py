"""Install the checked menu, checkpoint walker and paired-plane reader on ROM carts."""
from shutil import copytree,copyfile
from prepare_namco1101 import OUT as PRIOR
from prepare_jump1098 import ROOT,edit

OUT=PRIOR.with_name("nes-cart1102")
BASE=OUT.parent/"nes-cart1092"
# Firmware profile, PRG address bits, CHR address bits, initial mirror flag.
CARTS={"m4-32":(0x8b,18,17,1),"tf":(0x89,17,17,1),
       "chrrom":(0x7c,19,18,0),"m3":(0x81,15,15,1)}


def board(name):
    ident,p,c,vertical=CARTS[name]
    d=OUT/name
    copytree(BASE/"m10",d,dirs_exist_ok=True)
    # Mapper 192 uses the same CPU/PPU and the bounded pre-sample wait.
    for f in ("rtl/nes.v","nes_probe.sv"):
        copyfile(BASE/"192"/f,d/f)
    if name=="chrrom":
        # Kirby enables rendering before filling primary OAM. Start each
        # physical copy with identical bytes, including the Y / flip bits.
        edit(d/"rtl/ppu.sv",('.power_up_uninitialized("TRUE")','.power_up_uninitialized("FALSE")'))
    edit(d/"rtl/nes.v",
         (" : (Savestate_RAMType == 0) ? Savestate_OAMReadData",
          " : (Savestate_RAMType == 2) ? 8'd0 : (Savestate_RAMType == 0) ? Savestate_OAMReadData"))
    edit(d/"nes_live_joint.sv",(" nes_probe dut(.*);",
         " wire cart_ppu_ready=rom_ppu_valid,cart_cpu_ready=rom_cpu_valid;\n nes_probe dut(.*);"))
    edit(d/"nes_probe.sv",("64'h80c0","64'd3" if name=="m3" else "64'd4"),
         ("21'h07ffff",f"21'h{(1<<p)-1:06x}"),("20'h3ffff",f"20'h{(1<<c)-1:05x}"))
    if name=="m3":
        copyfile(OUT.parent/"nes-carts1056/board-3/cart_nrom.sv",d/"cart_nrom.sv")
        edit(d/"cart_nrom.sv",
             ("nes_cart1056 #(.MAPPER(3)) cartridge(", """wire [1:0] saved_bank;
assign SaveStateBus_Dout=(SaveStateBus_Adr==32 && Savestate_MAPRAMAddr[2:0]==0) ? {62'd0,saved_bank} : 0;
nes_cart1056 #(.MAPPER(3)) cartridge(.saved_bank(saved_bank),.load_bank(SaveStateBus_Din[1:0]),
 .restore_bank(SaveStateBus_load && SaveStateBus_wren && !SaveStateBus_rst && SaveStateBus_Adr==32),"""),
             (" SaveStateBus_Dout,Savestate_MAPRAMReadData}"," Savestate_MAPRAMReadData}"),
             ("input wire clk, reset, ce, write_cpu, preview_write,","input wire [1:0] load_bank,output wire [1:0] saved_bank,input wire restore_bank,\n input wire clk,reset,ce,write_cpu,preview_write,"),
             ("reg [4:0] latch;","reg [4:0] latch;\n   assign saved_bank=latch[1:0];"),
             ("if(reset) latch<=0;","if(reset) latch<=0;\n     else if(restore_bank)latch<={3'b0,load_bank};"))
        edit(d/"rtl/nes.v",("(prg_addr[15:13]==3'b100 || prg_addr[15:13]==3'b101)","prg_addr[15]"))
    else:
        copyfile(OUT.parent/"nes-compat1071/board/cart_nrom.sv",d/"cart_nrom.sv")
        edit(d/"cart_nrom.sv",("32'd16388",f"32'd{4+(vertical<<14)}"),
             ("21'h3ffff",f"21'h{(1<<p)-1:05x}"),("22'h01ffff",f"22'h{(1<<c)-1:06x}"))
        # Plain MMC3 has a fixed penultimate PRG bank, a one-bit IRQ and
        # no multicart/MMC6 registers. Never make these mutable on restore.
        mapper=d/"cart_nrom.sv"
        t=mapper.read_text()
        edit(mapper,(t[t.index("          mapper37_multicart <="):t.index("      default: ;",t.index("          mapper37_multicart <="))],"      end\n"),
             ("          prg_bank_2[5:0] <= SaveStateBus_Din[41:36];",""),
             ("irq_reg <= SaveStateBus_Din[ 6: 0];","irq_reg <= {6'd0,SaveStateBus_Din[0]};"),
             ("[ 6: 0] = irq_reg;","[ 6: 0] = {6'd0,irq_reg[0]};"),
             (t[t.index("assign SS_MAP2_BACK[49:47]"):t.index("assign SS_MAP3_BACK[63:50]")+len("assign SS_MAP3_BACK[63:50] = 14'b0;")],
              "assign SS_MAP2_BACK[63:47] = 0;\nassign SS_MAP3_BACK = 0;"))
    total=f"20'h{(1<<p)+(1<<c):05x}"
    edit(d/"nes_source_epoch207.sv",("20'h60000",total))
    edit(d/"nes_rom_loader.sv",("20'h60000",total),("loaded_bytes[18]?",f"loaded_bytes[{p}]?"),
         ("{4'd0,loaded_bytes[17:0]}","{%d'd0,loaded_bytes[%d:0]}"%(22-c,c-1)))
    edit(d/"nes_rom_boot.sv",("20'h60000",total),("check_address[18] ?",f"check_address[{p}] ?"),
         ("| check_address[17:0]",f"| check_address[{c-1}:0]"),
         ("(raw_check_address[21] ? 20'h40000 : 20'd0) | raw_check_address[17:0]",
          f"(raw_check_address[21] ? 20'h{1<<p:05x} : 20'd0) | raw_check_address[{p-1}:0]"))
    edit(d/"nes_rom_service.sv",("25'h40000",f"25'h{1<<p:05x}"),("22'h240000",f"22'h{0x200000+(1<<c):06x}"))
    spi=d/"nes_rom_spi.sv"
    t=spi.read_text()
    edit(spi,("snapshot<={8'h7e",f"snapshot<={{8'h{ident:02x}"),
         (t[t.index(" function automatic [7:0] crc_byte"):t.index(" wire [7:0] incoming")],""),
         ("if(byte_count<6)crc<=crc_byte(crc,incoming);",""),
         ("shift<=incoming;bit_count<=bit_count+1'b1;","""shift<=incoming;bit_count<=bit_count+1'b1;
    if(byte_count<6)crc<={crc[6:0],1'b0} ^ ((crc[7]^mosi_sync[1]) ? 8'h07 : 8'h00);"""))
    if name=="m4-32":
        # Only bytes 1..7 are visible on MISO. The command reloads every
        # bit before the first falling edge of the reply. Don't route SS
        # or a byte counter across the entire shift enable at 168 MHz.
        edit(spi,("    if(byte_count>=1 && byte_count<=7)snapshot<={snapshot[54:0],1'b0};",""),
             ("   // A complete coherent status snapshot", """   if(sck_sync[1] && !sck_previous)snapshot<={snapshot[54:0],1'b0};
   // A complete coherent status snapshot"""))
        # Register both physical lanes directly. Each already has its own
        # constrained CDC. The reply address is held until that reply.
        edit(d/"nes_rom_physical.sv",
             ("lane?psram_data[3:0]:psram_data[11:8]","psram_data[11:8]"),
             ("lane?psram_data[7:4]:psram_data[15:12]","psram_data[15:12]"),
             ("assign rom_data=reply_data;","assign rom_data=address_hold[0]?bg_word:reply_data;"),
             ("assign check_data=data_hold;","assign check_data=lane?bg_hold:data_hold;"))


def arm(mode):
    link=OUT/mode/"link"
    copytree(PRIOR/mode/"link",link,dirs_exist_ok=True)
    src=link/"src"
    if mode=="debug":
        for name in ("nes_menu_diagnostic.c","nes_checkpoint112.c"):
            edit(src/name,("debug1101","debug1102"))
        edit(src/"nes_checkpoint112.c",("DEBUG1101","DEBUG1102"))
        edit(src/"nes_budget210.c",("edition=1101","edition=1102"))
    edit(src/"nes_mmc479.h",("return index<23 && ((0x7f5fdeu >> index)&1u);","return index<23;"))
    edit(src/"nes_savefile.c",("return ((nes_board_id==0x8a", "return ((nes_board_id==0x81 && id.rom_bytes==0x10000u) || (nes_board_id==0x8a"))
    for name in ("nes_menu_play.inc","nes_checkpoint_gpio.inc"):
        edit(src/name,("nes_board_id==0x7f || nes_board_id==0x82 || nes_board_id==0x8d",
                       "nes_board_id==0x7f || nes_board_id==0x82 || nes_board_id==0x8d || nes_board_id==0x89 || nes_board_id==0x8b || nes_board_id==0x81"))
    if mode=="release":
        edit(src/"nes_retail_preload1054.inc",
             (" if((nes_board_id==0x86", """ if(nes_board_id==0x86 && ~crc==0xa1489f3eu && !header[8])nes_board_id=0x8f;
 if((nes_board_id==0x86"""),
             (" *changed=true;", """ if(nes_board_id==0x8f)image="/sd2snes/nes-su.bi3";
 *changed=true;"""))
    else:edit(src/"nes_h1_stm32.c",
         ("nes_image_id(header,f_size(&file))!=nes_board_id",
          "nes_image_id(header,f_size(&file))!=((ff3_next_slot && nes_board_id==0x8f && nes_content_crc==0xa1489f3eu)?0x86:nes_board_id)"),
         (" expected_crc=crc^0xffffffffu;", """ expected_crc=crc^0xffffffffu;
 // Ambiguous legacy MMC1. Match the complete original file before configuration.
 if(nes_board_id==0x86 && expected_crc==0xa1489f3eu && !header[8]){
  nes_board_id=0x8f;
  image="/sd2snes/nes-su.bi3";
 }"""))
    for f in src.glob("nes_*.c"):f.touch()


if __name__=="__main__":
    for name in CARTS:board(name)
    for mode in ("debug","release"):arm(mode)
