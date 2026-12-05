"""VRC2a and VRC4d profiles with the existing paired ROM loader."""
from prepare_cart1117 import ROOT,OUT as PRIOR,edit,Path,copytree,crc32
OUT=PRIOR.with_name('nes-cart1118')
CARTS={'vrc2a':(0xa1,17,17,0),'vrc4d':(0xa2,18,18,0)}
GAMES={'twin':('vrc2a',0x1afec15f),'tmnt':('vrc4d',0x1f590c8c)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes3').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board(name):
    short=name=='vrc2a'
    b=OUT/name
    copytree(OUT.with_name('nes-cart1105')/('m4sh' if short else 'm4lc'),b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h"+('96' if short else '98'),f"snapshot<={{8'h{CARTS[name][0]:02x}"))
    v=(OUT.with_name('nes-cart1092')/'m21/cart_nrom.sv').read_text()
    # Both boards use the VRC register layout, but different CPU decoder
    # pins. Decode the two variants independently at synthesis time.
    v=v.replace('Local-only Mapper4 integration','Local-only VRC integration')
    v=v[:v.index(' end else begin: discrete')]+' end\n endgenerate\nendmodule\n'
    v=v.replace('MAPPER(21)','MAPPER(22)' if short else 'MAPPER(25)').replace('if(MAPPER==21)','if(MAPPER==22 || MAPPER==25)')
    v=v.replace('a0=cpu[1]|cpu[6], a1=cpu[2]|cpu[7]', 'a0=cpu[1], a1=cpu[0]' if short else 'a0=cpu[3], a1=cpu[2]')
    v=v.replace('[6:0]','[7:0]').replace('data[2:0]','data[3:0]').replace('patterns[index][6:4]','patterns[index][7:4]')
    v=v.replace("{1'b0,patterns[state_lane]}","patterns[state_lane]").replace('8*i +: 7','8*i +: 8')
    v=v.replace('mirror<=0;', 'mirror<=1;')
    if short:
        # VRC2a has no IRQ, no switch at $C000, and a one-bit latch
        # at $6000-$6fff. Keep the unused CHR register bit on disk.
        v=v.replace("wire work_ram=1'b1","wire work_ram=1'b0")
        v=v.replace('assign prg_dout=prg_ain[15:8];',"""reg latch;
always @(posedge clk)
 if(reset)latch<=0;
 else if(SaveStateBus_load && SaveStateBus_wren && SaveStateBus_Adr==34)latch<=SaveStateBus_Din[0];
 else if(ce && prg_write && prg_ain[15:12]==6)latch<=prg_din[0];
assign prg_bus_write=prg_ain[15:12]==6;
assign prg_dout={prg_from_ram[7:1],latch};
assign SaveStateBus_Dout[7:0]=SaveStateBus_Adr==34 && Savestate_MAPRAMAddr[2:0]==0 ? {7'b0,latch} : vrc_byte;""")
        v=v.replace('wire [19:0] prg;', 'wire [7:0] vrc_byte;\nwire [19:0] prg;').replace('.state_byte(SaveStateBus_Dout[7:0])','.state_byte(vrc_byte)')
        v=v.replace('assign {prg_bus_write,prg_conflict','assign {prg_conflict')
        v=v.replace('if(a1)swap<=data[1];else mirror<=data[1:0];',"mirror<={1'b0,data[0]};")
        v=v[:v.index('         15:case')]+v[v.index('       endcase\n     end\n   end\n   wire [4:0] bank'):]
        v=v.replace("assign irq=pending;","assign irq=1'b0;").replace('cpu[14]^swap','cpu[14]')
        v=v.replace("assign prg={2'd0,bank,", "assign prg={3'd0,bank[3:0],")
        v=v.replace('patterns[ppu[12:10]],','patterns[ppu[12:10]][7:1],').replace('predicted,lookahead','predicted[7:1],lookahead')
        edit(b/'rtl/nes.v',('.prg_from_ram      (from_data_bus),', '.prg_from_ram      (open_bus_data),'))
    else:
        v=v.replace("assign chr={1'b0,patterns","assign chr={patterns").replace("assign predicted_chr={1'b0,predicted","assign predicted_chr={predicted")
    (b/'cart_nrom.sv').write_bytes(v.encode())

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' /* Legacy unspecified conflicts'
    edit(s/'nes_cartridge_header.h',(anchor,""" if(c->wiring==0 && !c->pattern_ram && !c->diskdude){
  if(c->mapper==22 && c->prg_size==131072 && c->chr_size==131072 &&
     !c->submapper && !c->work_ram)return 0xa1;
  if(c->mapper==25 && c->prg_size==262144 && c->chr_size==262144 &&
     (c->format==NES_INES ? c->work_ram<=1 :
       (c->submapper==2 && (c->work_ram==0 || c->work_ram==7))))return 0xa2;
 }
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"mx195s\0";',r'"mx195s\0" "vrc2a\0" "vrc4d\0";'),('index>=37','index>=39'))
    edit(s/'nes_mmc479.h',('return index<37;', 'return index<39;'),('return nes_board_id==0x7f','return nes_board_id==0xa1 || nes_board_id==0xa2 || nes_board_id==0x7f'))
    edit(s/'nes_planner211.c',('nes_board_id!=0x98 &&','nes_board_id!=0x98 && nes_board_id!=0xa2 &&'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1117','debug1118'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    for n in CARTS:board(n)
    for mode in ('debug','release'):arm(mode)
