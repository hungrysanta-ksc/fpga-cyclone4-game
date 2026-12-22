# SPDX-License-Identifier: MIT
"""Verify MMC4 and mapper 190 live bus and state stream independently."""
import sys,json,struct,shutil
from test_cart1102 import seed as load_scene,run
from prepare_boards1337 import OUT,TREE,SMALL,LARGE
from play_boards1337 import CAP,GAMES,CARTS,SCENES,SAVE,rom
from test_boards1311 import change,geometry_cases
import loader_cart1102 as spi


def seed(key):
    fields,_=(CAP/(key+'.trace')).read_bytes().split(b'\n',1)
    a,b,c,d,prg,latches,horizontal,_=map(int,fields.split()[19:])
    state=load_scene(key,OUT=CAP)
    mapper=prg|(a<<4)|(b<<10)|(c<<16)|(d<<22)|(latches<<28)|(horizontal<<30)
    struct.pack_into('<QQ',state,33*8,mapper,0)
    return state


def config(tb,name,legacy):
    cfg='' if legacy else f".md_small(1'b{int(name=='m190')}),"
    tb=change(tb,'.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),',cfg)
    return tb.replace('core.native_addr_write,pq,core.scanline','core.scanline')


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    legacy=root.name=='cross'
    tree=name if legacy else TREE
    if legacy:shutil.copytree(SMALL if name=='m190' else LARGE,root/tree,dirs_exist_ok=True)
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=seed,rom=lambda _:rom(game),
        adapt=lambda tb:config(tb,name,legacy),record_trace=True,pins_only=legacy or game not in SAVE,buttons=0)
    replay(root,key,root/tree)
    print('PASS',key,flush=True)


def replay(OUT,key,board):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run('replay-1337-'+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))


def guards(root):
    for name,cart in CARTS.items():
        def adapt(tb):
            tb=geometry_cases(tb,int(name=='m190'),prefix='md',family='cc')
            tb=change(tb,'.read_reset(!running),.load_begin(first),.md_small(md_small),',
                      '.read_reset(!running),.load_begin(first),')
            return tb
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=adapt)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    print('PASS guards',flush=True)


def registers(root):
    for name in CARTS:
        md=int(name=='m190')
        tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' task cmd')[0]
        tb=change(tb,' bit clk,reset=1',' bit fetch; bit clk,reset=1')
        tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{190 if md else 10}),.ppu_fetch(fetch),.chr_read(fetch),")
        tb+=r"""
 localparam bit MD=@MD@;
 int count=0, bank,expect_chr;
 initial begin
  tick();reset=0;wordaddr=32;
  for(int x=0;x<64;x++)
   for(int regno=0;regno<4;regno++) begin
    // Distinct pages make pre-read, post-read and wrong-latch aliasing visible.
    load=1;we=1;wordin={1'b0,x[0],regno[1:0],6'd23,6'd11,6'd7,6'd1,x[3:0]};
    tick();load=0;we=0;
    for(int j=0;j<8;j++)begin
     lane=j;#1;if(result[7:0]!==wordin[8*j+:8])$fatal(1,"save lane");
    end
    for(int side=0;side<2;side++)begin
     addr='h8123+(side<<14);#1;
     if(phys!==(((side?(MD?0:15):(x&15))<<14)+'h123))$fatal(1,"fixed bank");
    end
    ppu='h2800;#1;
    if(a10!==(!MD && x[0]))$fatal(1,"mirror");
    for(int half=0;half<2;half++)
     for(int fe=0;fe<2;fe++)
      for(int off=-1;off<9;off++)begin
       ppu=(half<<12)+'hfd8+(fe<<4)+off;
       fetch=1;
       bank=MD?ppu[12:11]:2*half+wordin[28+half];
       expect_chr='h200000+(wordin[4+6*bank+:6]<<(MD?11:12))+(ppu&(MD?2047:4095));
       #1;if(pattern!==expect_chr)$fatal(1,"trigger read");
       if(!MD && off>=0 && off<8)wordin[28+half]=fe;
       bank=MD?ppu[12:11]:2*half+wordin[28+half];
       expect_chr='h200000+(wordin[4+6*bank+:6]<<(MD?11:12))+(ppu&(MD?2047:4095));
       if(hint!==expect_chr)$fatal(1,"prediction");
       tick();fetch=0;#1;
       if(pattern!==expect_chr)$fatal(1,"next fetch");
       count++;
      end
    addr=MD?('ha000+regno):('hb000+(regno<<12));data=x;wr=1;
    ppu=MD?(regno<<11):((regno>>1)<<12);
    // Both MMC4 latches now select FE. Preview only selected writes.
    if(MD || (regno&1))begin
     #1;if(hint!==('h200000+((x&(MD?63:31))<<(MD?11:12))))$fatal(1,"write preview");
    end
    tick();wr=0;
    for(int high=0;high<2;high++)begin
     addr=MD?('h8000+(high<<14)):'ha000;wr=1;tick();wr=0;
     addr='h8000;#1;
     if(phys!==((MD?((x&7)+(high<<3)):(x&15))<<14))$fatal(1,"CPU bank");
    end
   end
  $display("PASS mapper checks %0d",count);$finish;
 end
endmodule"""
        spi.run('registers-'+name,root/TREE,'fme1103_tb',tb.replace('@MD@',str(md)),'cart_nrom',OUT=root)
    print('PASS latch boundaries, mapping and restore',flush=True)


def cold(root,key):
    name,crc=GAMES[key]
    tree=name if root.name=='cross' else TREE
    def adapt(tb):
        tb=config(tb,name,False)
        # Use the normal cold release, never request a checkpoint load.
        tb=change(tb,'reg tracking=0;',"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk) if(tracking && core.rom_cpu_sample) begin
  if(ca=='h3fffc) vec_lo<=1;
  if(ca=='h3fffd && vec_lo) vec_hi<=1;
 end""")
        if name=='m190':tb=tb.replace("ca=='h3fff","ca=='h03ff")
        start=tb.index(' $readmemh("slot.hex",checkpoint);')
        return tb[:start]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(360000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,boot_only=True,buttons=0)
    print('PASS cold',key,flush=True)

def stream(root,game):
    name=GAMES[game][0]
    board=root/(name if root.name=='cross' else TREE)
    latch=name=='m10'
    report=json.loads((OUT/'latches/report.json').read_bytes()) if latch else json.loads((OUT/'streams/report.json').read_bytes())[game]
    tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' task cmd')[0]
    tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{190 if name=='m190' else 10}),.ppu_fetch(fetch),.chr_read(fetch),")
    tb=change(tb,' bit clk,reset=1',' bit fetch; bit clk,reset=1')
    tb+="""
 int fd,a,v,n,frames=0,writes=0,reads=0;
 reg [7:0] chr[0:131071];
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!dut.flags[2])for(int i=0;i<131072;i++)begin
   if($fscanf(fd,"%d",v)!=1)$fatal(1,"missing CHR");
   chr[i]=v;
  end
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d",a);
   if(n==1)begin
    if(a!=0)begin
     if($fscanf(fd,"%d",v)!=1)$fatal(1,"short write");
     if(a<8192)begin
      ppu=a;fetch=1;#1;
      if(pattern[21:17]!=16 || chr[pattern[16:0]]!==v[7:0])$fatal(1,"trigger read %d",reads);
      tick();fetch=0;reads++;
     end else begin
      addr=a;data=v;wr=1;tick();wr=0;tick();writes++;
     end
    end else begin
     for(int k=0;k<12;k++)begin
      if($fscanf(fd,"%d",v)!=1)$fatal(1,"short frame");
      if(v==65535 && frames<20)continue;
      if(k<4)begin
       ppu=0;addr='h8000+k*8192;#1;
       if(phys!==(v<<13))$fatal(1,"PRG %d/%d actual %h expected %d",frames,k,phys,v);
      end else begin
       ppu=(k-4)*1024;#1;
       if(pattern!==('h200000+(v<<10)) || hint!==pattern)$fatal(1,"CHR %d/%d actual %h expected %d",frames,k,pattern,v);
      end
     end
     frames++;
    end
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS MD stream frames=%0d writes=%0d reads=%0d",frames,writes,reads);$finish;
 end
endmodule"""
    pins=OUT/'streams'/(game+'.txt')
    if latch:
        pins=root/'latches.txt'
        with pins.open('wb') as out,(OUT/'latches/gaiden.txt').open('rb') as trace:
            out.write((' '.join(map(str,rom(game).read_bytes()[16+262144:]))+'\n').encode())
            shutil.copyfileobj(trace,out)
    log=spi.run('stream-'+game,board,'fme1103_tb',tb,'cart_nrom',OUT=root,pins=pins)
    assert f"PASS MD stream frames=7212 writes={report['writes']} reads={report.get('latch_reads',0)}" in log
    print('PASS stream',game,flush=True)


def checkpoint(root,key):
    words=len(seed(key))//8
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(spi.TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2658',str(words)).replace('2657',str(words-1)).replace('2659',str(words+1))
    spi.run('checkpoint',root/TREE,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=root,scene=key)
    shutil.copyfile(root/'checkpoint-vsim.log',root/f'{key}-checkpoint-vsim.log')
    print('PASS SPI',key,flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or ['guards','registers','cold','streams',*SCENES,'checkpoint','cross','references']:
        try:
            if key=='guards':guards(root)
            elif key=='registers':registers(root)
            elif key=='cross':
                (OUT/'cross').mkdir(exist_ok=True)
                for game in SCENES:play(OUT/'cross',game)
            elif key=='checkpoint':
                for game in SCENES:
                    if SCENES[game] in SAVE:checkpoint(root,game)
            elif key.startswith('legacy-'):play(OUT/'cross',key[7:])
            elif key.startswith('spi-'):checkpoint(root,key[4:])
            elif key=='streams':
                for game in GAMES:
                    stream(root,game)
            elif key=='references':
                for game in GAMES:
                    stream(OUT/'cross',game)
            elif key=='cold':
                for game in GAMES:cold(root,game)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            failures.append(key)
    if failures:raise SystemExit(str(failures))
