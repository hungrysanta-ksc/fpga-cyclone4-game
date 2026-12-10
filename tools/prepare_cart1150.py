"""VRC7b, 256 KiB each of PRG and CHR. No FM on this wiring."""
from play_cart1150 import OUT,PRIOR,CARTS
from prepare_cart1129 import edit,copytree

def board():
    b=OUT/'vrc7b'
    copytree(PRIOR.with_name('nes-cart1148')/'v23l',b,dirs_exist_ok=True)
    edit(b/'nes_rom_spi.sv',("snapshot<={8'hb2","snapshot<={8'hb4"))
    f=b/'cart_nrom.sv'
    v=f.read_text()
    v=v[:v.index('   wire a0=')]+'''   wire odd=cpu[3];
   wire write_chr=page>=10 && page<=13 && !cpu[5];
   wire [2:0] index={~cpu[13],cpu[12],odd};
   wire [7:0] shared_pattern=patterns[state_lane];
   wire [7:0] next_pattern=data;
'''+v[v.index('   wire [7:0] predicted='):]
    v=v[:v.index('       if(write_cpu)case')]+'''       if(write_cpu && !cpu[5])case(page)
         8: if(odd)bank1<=data[4:0];else bank0<=data[4:0];
         9: if(!odd)bank2<=data[4:0];
         10,11,12,13:patterns[index]<=next_pattern;
         14:if(odd)reload_value<=data;else begin ram_en<=data[7];mirror<=data[1:0];end
         15:if(odd)begin enabled<=after_ack;pending<=0;end
            else begin
              after_ack<=data[0];enabled<=data[1];cycle_mode<=data[2];pending<=0;
              if(data[1])begin counter<=reload_value;prescaler<=341;end
            end
       endcase
     end
   end
   wire [4:0] bank=cpu[14:13]==3 ? 31 : cpu[14] ? bank2 : cpu[13] ? bank1 : bank0;
'''+v[v.index('   assign prg={'):]
    f.write_bytes(v.encode())
    edit(f,('nes_cart1056 #(.MAPPER(23)) cartridge(', 'wire work_on;\nnes_cart1056 #(.MAPPER(85)) cartridge(.ram_en(work_on),'),
         ("wire work_ram=1'b1", 'wire work_ram=work_on'),('output wire nt_page, irq','output reg ram_en, output wire nt_page, irq'),
         ('MAPPER==23) begin: vrc4','MAPPER==85) begin: vrc7b'),
         ('reg swap;', 'reg [4:0] bank2;'),('swap<=0;mirror<=1;', 'bank2<=0;ram_en<=0;mirror<=0;'),
         ("22'd0,pending","17'd0,ram_en,bank2,pending"),('{pending,cycle_mode','{ram_en,bank2,pending,cycle_mode'),
         ('mirror,swap,bank1','mirror,bank1'),('state_word[41:0]','state_word[46:0]'))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    anchor='  if(c->mapper==25 && c->prg_size==131072'
    edit(s/'nes_cartridge_header.h',(anchor,"""  if(c->mapper==85 && c->prg_size==262144 && c->chr_size==262144 &&
     (c->format==NES_INES ? c->work_ram<=1 :
       (c->format==NES_20 && c->submapper==1 && (c->work_ram==0 || c->work_ram==7))))return 0xb4;
"""+anchor))
    edit(s/'nes_menu_diagnostic.c',(r'"vrc4b\0";',r'"vrc4b\0" "vrc7b\0";'),('index>=56','index>=57'))
    edit(s/'nes_mmc479.h',('return index<56;', 'return index<57;'),
         ('return nes_board_id==0xb3','return nes_board_id==0xb4 || nes_board_id==0xb3'))
    edit(s/'nes_planner211.c',('nes_board_id!=0xb3 &&','nes_board_id!=0xb4 && nes_board_id!=0xb3 &&'))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1149',b'debug1150').replace(b'DEBUG1149',b'DEBUG1150').replace(b'edition=1149',b'edition=1150'))
    for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
