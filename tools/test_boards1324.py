# SPDX-License-Identifier: MIT
"""Replay Taito 33/48 in Starter FLOAT on one source tree."""
import sys
import shutil
from unittest.mock import patch
import edge_cart1141 as boundary
from prepare_boards1324 import OUT,TREE
from play_boards1324 import CAP,CARTS,GAMES,FRAMES,rom
from test_boards1311 import change,run,display
import loader_cart1102 as spi
import test_cart1133 as small
import test_cart1141 as large


def play(root,key):
    game=key if key in GAMES else 'don'
    name,crc=GAMES[game]
    chip={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    old=small if name=='t48' else large
    old.OUT=CAP
    size=f".tc_small(1'b{int(old==small)}),"
    mode=f".taito_config(2'd{0 if game=='don' else 2}),"
    def adapt(tb):
        tb=change(tb,'nes_probe core(','nes_probe core('+size+mode)
        return change(tb,'nes_rom_early service(','nes_rom_early service('+size)
    run(key,OUT=root,GAMES=games,CARTS=chip,seed=old.scene,rom=lambda _:rom(game),
        adapt=adapt,record_trace=True,pins_only=key!=game)
    if key==game:
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    display(key,OUT=root,GAMES=games,edition=1324)
    print('PASS',key,flush=True)


def transfer(tb,narrow):
    # Bits 2/3 are independent of CHR size, including when the menu is
    # re-entered after a bad command. Keep the original four mode tests.
    tb=small.config(tb)
    tb=change(tb,'wire [1:0] cfg;', 'wire [1:0] cfg; wire tc_small;')
    tb=change(tb,'.load_begin(first),','.load_begin(first),.tc_small(tc_small),')
    tb=change(tb,'bit bad_crc=0;', 'bit bad_crc=0,bad_inverse=0;')
    tb=change(tb,'b[5]=~arg;', 'b[5]=(~arg)^bad_inverse;')
    first=66+16*narrow
    for arg in (2,3):
        tb=change(tb,f"packet('h60,0,{arg}",f"packet('h60,0,{first+arg-2}")
    tb=change(tb,'restart();bad_crc=1;',f"""restart();packet('h65,0,0);
   if(rx[1]!=='hc1 || ready || loaded)$fatal(1,"family");
   restart();packet('h60,0,2+4*half);
   if(!spi_failed || ready || endpoint.tc_bound)$fatal(1,"old protocol");
   restart();packet('h60,0,{first+32}+4*half);
   if(!spi_failed || ready || endpoint.tc_bound)$fatal(1,"reserved bit");
   restart();bad_inverse=1;packet('h60,0,{first}+4*half);bad_inverse=0;
   if(!spi_failed || ready || endpoint.tc_bound)$fatal(1,"bad inverse");
   restart();packet('h60,0,{first}+4*half);status(1,0);
   if(!ready || tc_small!==1'b{narrow})$fatal(1,"bind");
   packet('h60,0,{first^16}+4*(3-half));
   if(!spi_failed || tc_small!==1'b{narrow} || cfg!=={{half[0],half[1]}})$fatal(1,"rebind");
   restart();bad_crc=1;""")
    return tb


def registers(root,name,width):
    # Six distinct bank values catch offset errors even when pack and
    # unpack are inverses. Also force the high bits in the narrow mode.
    tb=(spi.TESTS/'taito1133_tb.sv').read_text()
    b=width-10
    if b==8:tb=tb.replace('&127','&255').replace("'h21fc00","'h23fc00")
    tb=change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'd{(1<<width)-1}),")
    tb=change(tb,"   addr='h6000;", """   begin
    logic [63:0] expected;
    for(int n=0;n<256;n++)begin
     put('h8000,n);put('h8001,n>>4);put('he000,n);
     expected=n;
     for(int j=0;j<6;j++)begin
      put(j<2?'h8002+j:'ha000+j-2,n+j*39);
      if(j<2)expected[8+j*(@B@-1)+:@B@-1]=n+j*39;
      else expected[6+j*@B@+:@B@]=n+j*39;
     end
     expected[6+6*@B@]=n[6];
     snapshot();if(saved[0]!==expected)$fatal(1,"word 32 %h != %h",saved[0],expected);
     reset=1;tick();reset=0;restore();
     addr='h8000;ppu='h2400;#1;
     if(phys!==(n&15)*8192 || a10!==!n[6])$fatal(1,"PRG or mirror");
     for(int k=0;k<8;k++)begin
      int v;
      v=k<4 ? (n+(k>>1)*39)*2+k%2 : n+(k-2)*39;
      ppu=k*1024;#1;
      if(pattern!=='h200000+1024*(v&@MASK@))$fatal(1,"CHR restore");
     end
    end
    for(int j=0;j<6;j++)put(j<2?'h8002+j:'ha000+j-2,255);
   end
   addr='h6000;""".replace('@B@',str(b)).replace('@MASK@',str((1<<b)-1)))
    spi.run('registers-'+name,root/TREE,'taito1133_tb',tb,'cart_nrom',OUT=root)


def guards(root):
    for name,cart in CARTS.items():
        registers(root,name,cart[2])
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=lambda tb:transfer(tb,int(cart[2]==17)))
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    def bench(board,live):
        tb=boundary_bench(board,live)
        for inst in ('nes_probe core(','nes_rom_early service('):
            tb=change(tb,inst,inst+".tc_small(1'b0),")
        return tb
    boundary_bench=boundary.bench
    with patch.multiple(boundary,OUT=root,bench=bench):
        boundary.edge(root/TREE)
    for name,override in [('bg','display_mask[1]=0;'),('obj','display_mask[4]=1;')]:
        tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
        tb=change(tb,'scroll_access}=v;', 'scroll_access}=v; if(scanline>=221)begin '+override+' end')
        files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
        log=spi.run(name+'-clip',root/TREE,'replay1106',tb,files,OUT=root,pins=root/'entry-pins.txt')
        assert 'valid=0' in log and 'patcherr=00' not in log
    print('PASS guards',flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:] or [*FRAMES,'guards']:
        if key=='guards':guards(root)
        else:play(root,key)
