"""Low-window Bandai FCG-1/2 (16.4), direct timer writes, no serial RAM."""
from play_cart1144 import OUT,PRIOR,CARTS
from prepare_cart1129 import copytree,edit
def board(name):
    b=OUT/name
    copytree(PRIOR/'fixed/b16e',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'haa",f"snapshot<={{8'h{CARTS[name][0]:02x}"))
    f=b/'cart_nrom.sv'
    s=f.read_text()
    f.write_text(s[:s.index('// Bandai')]+"""// FCG-1/2. Timer writes go directly to the running counter.
reg [63:0] chr;
reg [3:0] bank;
reg [1:0] mirror;
reg [15:0] counter;
reg enabled,pending;
wire [63:0] word_out=SaveStateBus_Adr==32 ? chr :
 SaveStateBus_Adr==33 ? {40'd0,mirror,bank,pending,enabled,counter} : 64'd0;
assign SaveStateBus_Dout=reset ? 64'd0 : {56'd0,word_out[8*Savestate_MAPRAMAddr[2:0]+:8]};
always @(posedge clk)begin
 if(reset)begin
  chr<=0;bank<=0;mirror<=1;counter<=0;enabled<=0;pending<=0;
 end else if(SaveStateBus_load)begin
  if(SaveStateBus_wren && !SaveStateBus_rst)case(SaveStateBus_Adr)
   32:chr<=SaveStateBus_Din;
   33:{mirror,bank,pending,enabled,counter}<=SaveStateBus_Din[23:0];
   default:;
  endcase
 end else if(ce && !paused)begin
  if(enabled)begin
   if(counter==0)pending<=1;
   counter<=counter-1'b1;
  end
  if(prg_write && prg_ain[15:13]==3)case(prg_ain[3:0])
   0,1,2,3,4,5,6,7:chr[8*prg_ain[2:0]+:8]<=prg_din;
   8:bank<=prg_din[3:0];
   9:mirror<=prg_din[1:0];
   10:begin enabled<=prg_din[0];pending<=0;end
   11:counter[7:0]<=prg_din;
   12:counter[15:8]<=prg_din;
   default:;
  endcase
 end
end
assign prg_aout=prg_ain<16'h2000 ? {14'h700,prg_ain[10:0]} :
 {7'd0,prg_ain[14] ? 4'hf : bank,prg_ain[13:0]};
assign prg_allow=prg_ain<16'h2000 || (prg_ain[15] && !prg_write);
assign mapper_prg_write=0;
assign mapper_data_out=0;
assign prg_bus_write=0;
assign prg_dout=0;
"""+s[s.index('assign mapper_addr='):].replace('game158_preview_write && prg_ain[15]','game158_preview_write && prg_ain[15:13]==3'))
    if name=='fcg':
        edit(f,("4'hf : bank","4'h7 : {1'b0,bank[2:0]}"),("4'h8,hint,","5'h10,hint[6:0],"),("4'h8,chr[8*chr_ain_orig[12:10]+:8]","5'h10,chr[8*chr_ain_orig[12:10]+:7]"))
        edit(b/'nes_probe.sv',("21'h03ffff","21'h01ffff"),("20'h3ffff","20'h1ffff"))
        edit(b/'nes_source_epoch207.sv',("20'h80000","20'h40000"))
        edit(b/'nes_rom_boot.sv',("20'h40000","20'h20000"),("20'h80000","20'h40000"),('check_address[18]','check_address[17]'),('check_address[17:0]','check_address[16:0]'))
        edit(b/'nes_rom_loader.sv',("20'h80000","20'h40000"),("loaded_bytes[18]?","loaded_bytes[17]?"),("{4'd0,loaded_bytes[17:0]}","{5'd0,loaded_bytes[16:0]}"))
        edit(b/'nes_rom_service.sv',("25'h40000","25'h20000"),("22'h240000","22'h220000"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    edit(s/'nes_cartridge_header.h',(' if(c->mapper==16 &&',''' if(c->mapper==16 && !c->diskdude && !c->wiring && !c->work_ram && !c->pattern_ram &&
    c->prg_size==c->chr_size && (c->prg_size==131072 || c->prg_size==262144) &&
    ((c->format==NES_20 && c->submapper==4) || (c->format==NES_INES && c->prg_size==131072)))
  return c->prg_size==131072 ? 0xac : 0xab;
 if(c->mapper==16 &&'''))
    edit(s/'nes_menu_diagnostic.c',(r'"b16e\0";',r'"b16e\0" "fcgx\0" "fcg\0";'),('index>=47','index>=49'))
    edit(s/'nes_mmc479.h',('return index<47;', 'return index<49;'),('return (nes_board_id&0xfe)','return nes_board_id==0xab || nes_board_id==0xac || (nes_board_id&0xfe)'),
         (' if(nes_board_id!=0xaa', ''' if(nes_board_id==0xac && (h[7]&12)!=8)return crc==0x5de78f74u;
 if(nes_board_id!=0xaa'''),(' if(crc==0x2688c123u)',' if(crc==0x58b95757u){nes_board_id=0xab;return 1;}\n if(crc==0x2688c123u)'))
    edit(s/'nes_planner211.c',('if(nes_board_id==0xaa && prior_fine','if(nes_board_id>=0xaa && nes_board_id<=0xac && prior_fine'))
    if mode=='debug':
        edit(s/'nes_h1_stm32.c',('ff3_next_slot && nes_board_id==0xa9 && nes_content_crc==0x2688c123u','ff3_next_slot && ((nes_board_id==0xa9 && nes_content_crc==0x2688c123u) || (nes_board_id==0xab && nes_content_crc==0x58b95757u))'))
    edit(s/('nes_h1_stm32.c' if mode=='debug' else 'nes_retail_preload1054.inc'),
         ('image="/sd2snes/nes-b159x.bi3";','image="/sd2snes/nes-b159x.bi3";\n if(nes_board_id==0xab)image="/sd2snes/nes-fcgx.bi3";'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1143',b'debug1144').replace(b'DEBUG1143',b'DEBUG1144').replace(b'edition=1143',b'edition=1144'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    for name in CARTS:board(name)
    for mode in ('debug','release'):arm(mode)
