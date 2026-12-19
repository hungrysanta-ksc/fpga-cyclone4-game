# SPDX-License-Identifier: MIT
"""Bind both ROM sizes to the same Bandai design under Starter FLOAT."""
import sys
import shutil
from prepare_boards1323 import OUT, TREE
from play_boards1323 import CAP, CARTS, GAMES, rom
from test_boards1311 import change, geometry_cases, run, display
import loader_cart1102 as spi
import test_cart1135 as narrow
import test_cart1142 as wide


def layout(root,name,width):
    # Compare each serialized byte with the legacy bit positions. A symmetric
    # error in both directions would pass a save/restore round trip alone.
    mask=(1<<width)-1
    tb=(spi.TESTS/'bandai1135_tb.sv').read_text().split(' initial begin')[0]
    tb=change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'd{(mask<<10)|1023}),")
    tb+="""
 initial begin
  logic [63:0] expected[0:2];
  cold();
  for(int n=0;n<256;n++)begin
   expected[0]=0;
   for(int k=0;k<8;k++)begin
    put('h8000+k,n+37*k);
    expected[0][@WIDTH@*k+:@WIDTH@]=n+37*k;
   end
   put('h8008,n);put('h8009,n>>4);
   if(@WIDTH@==7)expected[0][61:56]=n;
   expected[2]=@WIDTH@==8 ? n&63 : 0;
   paused=1;
   for(int i=0;i<=2;i+=2)for(int j=0;j<8;j++)begin
    wordaddr=32+i;lane=j;#1;
    if(result[7:0]!==expected[i][8*j+:8])$fatal(1,"legacy save");
   end
   load=1;we=1;
   wordaddr=32;wordin=0;tick();wordaddr=34;tick();
   wordaddr=32;wordin=expected[0];tick();
   wordaddr=34;wordin=@WIDTH@==8 ? expected[2] : ~n;tick();
   load=0;we=0;paused=0;
   addr='h8123;#2;if(phys!==((n&15)*16384+'h123))$fatal(1,"PRG");
   for(int k=0;k<8;k++)begin
    ppu=k*1024+43;#2;
    if(pattern!=='h20002b+((n+37*k)&@MASK@)*1024)$fatal(1,"legacy CHR");
   end
   for(int k=0;k<4;k++)begin
    ppu='h2000+k*1024;#2;
    if(a10!==(n[5]?n[4]:k[n[4]]))$fatal(1,"legacy mirror");
   end
  end
  $display("PASS 256 mixed layouts, @WIDTH@ bit banks");
  $finish;
 end
endmodule
""".replace('@WIDTH@',str(width)).replace('@MASK@',str(mask))
    spi.run('layout-'+name,root/TREE,'bandai1135_tb',tb,
            'cart_nrom nes_local_memory nes_native_ciram165 nes_checkpoint_memory',OUT=root)


def suite(root,key,tests):
    name,crc=GAMES[key]
    small=int(name=='b159')
    old=narrow if small else wide
    old.OUT=CAP
    chip={TREE:CARTS[name]}
    games={key:(TREE,crc)}
    cfg=f".band_small(1'b{small}),"
    if 'layout' in tests:
        layout(root,name,chip[TREE][2]-10)
    if 'regs' in tests:
        tb=(spi.TESTS/'bandai1135_tb.sv').read_text() if small else wide.register_test()
        mask=(1<<chip[TREE][2])-1
        tb=change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'd{mask}),")
        spi.run('registers-'+name,root/TREE,'bandai1135_tb',tb,
                'cart_nrom nes_local_memory nes_native_ciram165 nes_checkpoint_memory',OUT=root,pins=old.boot_serial())
    if 'loader' in tests:
        def transfer(tb):
            tb=wide.reset_guard(tb).replace("count<'h80000",f"count<'h{0x60000 if small else 0x80000:x}")
            return geometry_cases(tb,small,prefix='band',family='c0')
        spi.loader(TREE,OUT=root,CARTS=chip,adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    if 'play' in tests:
        def adapt(tb):
            tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
            return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        run(key,OUT=root,GAMES=games,CARTS=chip,seed=old.scene,rom=rom,adapt=adapt,record_trace=True)
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    if 'display' in tests:
        display(key,OUT=root,GAMES=games,edition=1323)
    print('PASS',key,tests,flush=True)


if __name__=='__main__':
    for k in GAMES:
        if not set(sys.argv[2:]).intersection(GAMES) or k in sys.argv[2:]:
            suite(OUT/sys.argv[1],k,sys.argv[2:] or ['regs','loader','play','display','layout'])
