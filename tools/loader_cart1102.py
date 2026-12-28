"""Exercise both SPI paths on every geometry, then the exact 1101 CHR collision."""
from prepare_cart1102 import OUT,CARTS
from replay_cart1088 import BIN,TESTS
import subprocess,tempfile,struct
from pathlib import Path

def run(n,board,top,sv,files,*,OUT=OUT,scene='usa',pins=None,timeout=180,chr_bytes=None):
    with tempfile.TemporaryDirectory(prefix='loader1102-') as folder:
        w=Path(folder)
        (w/'tb.sv').write_text(sv)
        if chr_bytes is not None:
            (w/'chr.hex').write_text(chr_bytes.hex('\n',1)+'\n')
        if pins is not None:
            (w/'pins.txt').write_bytes(pins.read_bytes())
        if n=='checkpoint':
            data=(OUT/(scene+'-gameplay.bin')).read_bytes()
            (w/'game.hex').write_text(''.join(f'{word:016x}\n' for word, in struct.iter_unpack('<Q',data)))
        def tool(name,*args):
            path=OUT/f'{n}-{name}.log'
            with path.open('wb') as fp:
                r=subprocess.run([BIN/(name+'.exe'),*args],cwd=w,stdout=fp,stderr=subprocess.STDOUT,timeout=timeout)
            log=path.read_text(errors='replace')
            assert not r.returncode and '** Fatal' not in log and '** Error' not in log,log[-600:]
            return log
        tool('vlib','work')
        tool('vlog','-sv',*[board/(f+'.sv') for f in files.split()],'tb.sv')
        result=tool('vsim','-c',top,'-do','onerror {quit -code 1}; run -all; quit -f')
        assert '# PASS ' in result
        return result

def loader(n,*,OUT=OUT,CARTS=CARTS,adapt=None):
    b,p,c,_=CARTS[n]
    tb=(TESTS/'namco1099_loader.sv').read_text()
    tb=tb.replace("8'h92",f"8'h{b:02x}").replace(".short_prg(short_prg),","").replace("[20:0]","[19:0]")
    tb=tb.replace("half<=1","half<=0").replace("prg=half?'h20000:'h40000;n=prg*2;",f"""
   prg={2**p};n={2**p+2**c};
   restart();bad_crc=1;packet('h60,0,2);bad_crc=0;
   if(!spi_failed || loaded || running)$fatal(1,"bad CRC accepted");
   """)
    tb=tb.replace("b[6]=crc;","b[6]=crc ^ bad_crc;").replace("byte rx[8];","byte rx[8]; bit bad_crc=0;")
    tb=tb.replace("boot.loader.low_full=(&addr[7:0]);","").replace("addr+=prg","addr+=n-prg")
    tb=tb.replace("21'h100000","20'h00008").replace("PASS N163","PASS "+n)
    tb=tb.replace("16'ha6a6","16'ha65b").replace("rx[3]!==8'ha6","rx[3]!==expected").replace("packet('h68,address,8'ha6);","packet('h68,address,expected);")
    tb=tb.replace("task automatic readback(input int address);",f"""task automatic readback(input int address);
  byte expected;
  expected=((address<{2**p})?address[0]:address[3])?8'h5b:8'ha6;""")
    if b in (0x9f,0xa0):
        tb=tb.replace("force check_response_address=20'h00008","force check_response_address=20'h80000")
        tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
        tb=tb.replace("   packet('h63,n,0);packet('h64,n,0);", """   packet('h63,n,0);status('h86,n);
   for(int i=0;i<512;i++)begin
     // Observe the final PSRAM output mux after the registered CDC stage.
     @(negedge clk);
     force boot.read_address=(i<256?'h80000:0)+((i&255)<<8)+37;
     #1;
     if(boot.psram_address!==(boot.read_address & ((i<256 && PROFILE=='ha0)?'h3f7fff:'h3fffff)))
      $fatal(1,"A17 mirror %h",boot.psram_address);
     release boot.read_address;
   end
   packet('h64,n,0);""").replace("for(int i=0;i<512;i++)","for(i=0;i<512;i++)").replace("int prg,n,seen;", "int prg,n,seen,i;")
    if b in (0x9c,0xa3,0xb7):
        tb=tb.replace('   inject=1;',"""   // Withdraw the checker grant between range validation and PSRAM launch.
   fork
     packet('h67,0,0);
     begin
       for(int i=0;i<6000 && !boot.checked_launch;i++)@(negedge clk);
       if(!boot.checked_launch)$fatal(1,"missing checked launch");
       force check_enable=0;
       repeat(32)begin
         @(negedge clk);
         if(!oe || check_response || running)$fatal(1,"cancelled read");
       end
       release check_enable;
     end
   join
   restart();packet('h60,0,3);packet('h62,n,0);packet('h66,0,0);
   inject=1;""")
        tb=tb.replace('[19:0] count','[21:0] count').replace('[19:0] check_address','[21:0] check_address')
        tb=tb.replace('.load_begin(first),', '.load_begin(first),.short_prg(short_prg),')
        tb=tb.replace('boot.loader.loaded_bytes=addr;','boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
        tb=tb.replace("force check_response_address=20'h00008","force boot.check_pins=22'h100000").replace(
            'release check_response_address','release boot.check_pins')
    if c>p:
        tb=tb.replace("edge_write(n-1);","edge_write(2*prg-1);edge_write(2*prg);edge_write(n-1);")
        tb=tb.replace("addr+=n-prg","addr+=prg")
    if b==0xa7:
        tb=tb.replace('wire short_prg;', 'wire [1:0] nr_config;')
        tb=tb.replace('endpoint(.mem_clk','endpoint(.nr_config(nr_config),.mem_clk').replace('boot(.clk','boot(.short_prg(nr_config[1]),.clk')
        tb=tb.replace('half<=0','half<=3').replace('prg=32768;n=40960;', 'prg=(half&1)?16384:32768;n=prg+8192;')
        tb=tb.replace('address<32768','address<(nr_config[1]?16384:32768)').replace('   edge_write(0);', '''   if(nr_config!=={half[0],half[1]})$fatal(1,"configuration");
   edge_write(0);''')
    if adapt:tb=adapt(tb)
    return run('loader-'+n,OUT/n,'namco1099_loader',tb,'nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi',OUT=OUT)

def collision(fix):
    b=OUT/'m4-32' if fix else OUT.parent/'nes-compat1071/board'
    tb=(TESTS/'cap1102.sv').read_text().replace("FIX=1","FIX="+str(int(fix)))
    tb=tb.replace('@PLANES@',".chr_plane1(plane),.ppu_data(pixel)," if fix else '')
    wait=(OUT/'m4-32/rtl/nes.v').read_text()
    tb+='\n'+wait[wait.index('module nes_sprite_wait1069'):]
    return run('incident-'+str(int(fix)),b,'cap2',tb,'nes_rom_service nes_native_arbiter165 nes_rom_physical')

def checkpoint(*,OUT=OUT,CARTS=CARTS,cart_name='m4-32',scene='usa',words=2658):
    board=OUT/cart_name
    for filename in ('nes_checkpoint_spi.sv','nes_run_observer134.sv'):
        for cart in CARTS:
            assert (board/filename).read_bytes()==(OUT/cart/filename).read_bytes()
    tb=(TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2658',str(words)).replace('2657',str(words-1)).replace('2659',str(words+1))
    return run('checkpoint',board,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=OUT,scene=scene)

if __name__=='__main__':
    for fix in [False,True]:collision(fix)
    for name in CARTS:loader(name)
    checkpoint()
