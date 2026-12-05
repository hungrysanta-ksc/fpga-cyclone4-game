"""Mapper 195 mixed CHR with separate RAM decode and physical ROM mirroring."""
from prepare_cart1116 import ROOT,OUT as PRIOR,edit,Path,copytree,crc32
OUT=PRIOR.with_name('nes-cart1117')
CARTS={'mx195':(0x9f,19,18,0),'mx195s':(0xa0,19,17,0)}
GAMES={'poiz':('mx195',0x1d0bbbc4),'kuro':('mx195s',0x23602799),'moon':('mx195',0xd494ce84)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes3').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board(name):
    b=OUT/name
    copytree(OUT.with_name('nes-cart1092')/'192',b,dirs_exist_ok=True)
    edit(b/'cart_nrom.sv',(".flags(32'd192)",".flags(32'd195)"))
    edit(b/'nes_rom_spi.sv',("snapshot<={8'h88",f"snapshot<={{8'h{CARTS[name][0]:02x}"))
    for n in ('nes_checkpoint_memory','nes_live_joint','nes_rom_service'):
        edit(b/(n+'.sv'),("10'h202","10'h200"))
    edit(b/'nes_live_joint.sv',(".BASE(18'h2000)",".BASE(18'h0)"))
    edit(b/'nes_source_tile192.sv',("chr_addr[17:12]==6'h2","chr_addr[17:12]==6'h0"))
    # These MMC3_ChrRam layouts expose only $6000-$7FFF work RAM.
    # Never select a nonexistent extended $5000 RAM bank.
    edit(b/'cart_nrom.sv',("assign ram_a13_195 = mapper195 && (prg_ain[15:12] == 4'h5);","assign ram_a13_195 = 1'b0;"))
    # Verification starts only after READY at the fixed physical length.
    # Keep the live length match on BEGIN, END and status. Check the PRG/CHR
    # bit too, so a response with a correct low offset cannot cross regions.
    length="20'hc0000" if name=='mx195' else "20'ha0000"
    edit(b/'nes_rom_spi.sv',("check_next<loaded_bytes","check_next<"+length),
         ("check_next==loaded_bytes","check_next=="+length),
         ('[18:9]','[19:9]'),('19-bit','20-bit'))
    # check_next is stable for the entire read. Its only increment requires
    # the checked echo after BUSY has cleared. Reset/STOP cancel publication.
    f=b/'nes_rom_spi.sv'
    v=f.read_text()
    a=v.index(' // Capturing even a rejected READ')
    v=v[:a]+v[v.index(' // Dynamic faults',a):]
    a=v.index(' // Captured on queued READ')
    v=v[:a]+v[v.index(' (* altera_attribute',a):]
    v=v.replace(' reg [19:0] check_request_tag;', ' wire [19:0] check_request_tag;')
    v=v.replace(' assign check_address=check_next;', ' assign check_request_tag=check_next;\n assign check_address=check_next;')
    f.write_bytes(v.encode())
    if name=='mx195s':
        edit(b/'nes_rom_loader.sv',("12'hbff","12'h9ff"))
        for n in ('nes_rom_loader','nes_rom_boot','nes_source_epoch207'):
            edit(b/(n+'.sv'),("20'hc0000","20'ha0000"))
        # Banks 128..131 are ROM even when they alias the storage at 0..3.
        # Only remove A17 from the physical ROM pins after RAM and tag selection.
        # Decode after the CDC register. A17 is low for every admitted
        # short CHR check, and the CPU/PPU response keeps the logical tag.
        edit(b/'nes_rom_boot.sv',("reader_owner?read_address:load_address",
             "reader_owner?{read_address[21:16],read_address[15] & ~read_address[19],read_address[14:0]}:load_address"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor=' /* Legacy unspecified conflicts'
    edit(s/'nes_cartridge_header.h',
         ('for(unsigned i=10;i<16;i++) if(h[i]) return 0;',"""for(unsigned i=10;i<16;i++) if(h[i] &&
      !(i==15 && h[i]==1 && c->mapper==195 && c->wiring==1 &&
        h[4]==32 && h[5]==32 && !h[8] && !h[9]))return 0;"""),
         (anchor,""" if(c->mapper==195 && !c->submapper && c->prg_size==524288 &&
    (c->format==NES_INES ? (!c->diskdude && c->work_ram<=1) :
     (c->work_ram==((c->wiring&2)?0x70:7) && c->pattern_ram==6))){
  if(c->chr_size==262144)return 0x9f;
  if(c->chr_size==131072)return 0xa0;
 }
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"txs\0";',r'"txs\0" "mx195\0" "mx195s\0";'),('index>=35','index>=37'))
    edit(s/'nes_mmc479.h',('return index<35;', 'return index<37;'),
         ('nes_board_id==0x90 || nes_board_id==0x94','nes_board_id==0x9f || nes_board_id==0xa0 || nes_board_id==0x90 || nes_board_id==0x94'),
         ('return index==33 ||','return index==35 || index==36 || index==33 ||'))
    edit(s/'nes_savefile.c',('nes_board_id==0x87 || nes_board_id==0x8e','nes_board_id==0xa0 || nes_board_id==0x87 || nes_board_id==0x8e'),
         ('if(nes_board_id==0x88 ||','if(nes_board_id==0x9f || nes_board_id==0xa0 || nes_board_id==0x88 ||'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_text(f.read_text().replace('debug1116','debug1117'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    for n in CARTS:board(n)
    for mode in ('debug','release'):arm(mode)
