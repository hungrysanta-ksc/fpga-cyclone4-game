# SPDX-License-Identifier: MIT
"""Run inside Starter FLOAT. Use the same merged tree for both decoders."""
import sys,json
import struct
import shutil
from test_cart1102 import seed as load_scene
from play_cart1159 import pad
from prepare_boards1334 import OUT,TREE
from play_boards1334 import CAP,GAMES,CARTS,SCENES,SAVE,rom
from test_boards1311 import change,geometry_cases,run
import loader_cart1102 as spi


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    cross=root.name=='cross'
    tree=name if cross else TREE
    chip={tree:CARTS[name]}
    games={key:(tree,crc)}
    full=not cross and game in SAVE and key==game+str(SAVE[game])
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    def adapt(tb):
        cfg=f".ms_small(1'b{int(name=='m1')}),"
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
        return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
    def seed(k):
        state=load_scene(k,OUT=CAP)
        fields=list(map(int,(CAP/(k+'.trace')).read_bytes().split(b'\n',1)[0].split()))
        ctrl,c0,c1,p=fields[19:23]
        struct.pack_into('<Q',state,33*8,ctrl|(c0<<5)|(c1<<10)|(p<<15)|(16<<20))
        state[20]&=~8
        return state
    buttons=pad(game,frame) if game=='jesus' else (128 if frame%140<75 else 16)
    run(key,OUT=root,GAMES=games,CARTS=chip,seed=seed,rom=lambda _:rom(game),
        adapt=None if cross else adapt,record_trace=True,pins_only=not full,buttons=buttons)
    if full:
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    replay(root,key,root/tree)
    print('PASS',key,flush=True)


def replay(OUT,key,board):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
    tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run('replay-1334-'+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def guards(root):
    for name,cart in CARTS.items():
        prg=1<<cart[1]
        tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' task cmd')[0]
        tb=change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'h{prg-1:x}),")
        tb+=r"""
 localparam int large_rom=@LARGE@;
 int count=0,expected,outer;
 initial begin
  tick();reset=0;wordaddr=32;
  for(int ctl=0;ctl<32;ctl++)
   for(int c0=0;c0<=16;c0+=16)
    for(int bank=0;bank<32;bank++)begin
     load=1;we=1;wordin=ctl|(c0<<5)|((16-c0)<<10)|(bank<<15)|(16<<20);
     tick();load=0;we=0;
     for(int j=0;j<8;j++)begin
      lane=j;#1;if(result[7:0]!==wordin[8*j+:8])$fatal(1,"save");
     end
     addr='h6123;#1;
     if(phys!==((bank&16)?'h3fffff:'h3c0123))$fatal(1,"RAM");
     for(int a12=0;a12<2;a12++)
      for(int side=0;side<2;side++)begin
       ppu=a12<<12;addr='h8123+(side<<14);#1;
       expected=!(ctl&8)?((bank&14)|side):((((ctl>>2)&1)==side)?(side?15:0):(bank&15));
       outer=large_rom?(((ctl&16)&&a12)?16-c0:c0):0;
       if(phys!==((expected+outer)*16384+'h123))$fatal(1,"PRG");
       count++;
      end
    end
  $display("PASS MMC1 %d PRG, WRAM, slot lanes",count);$finish;
 end
endmodule"""
        spi.run('registers-'+name,root/TREE,'fme1103_tb',tb.replace('@LARGE@',str(int(name=='su'))),'cart_nrom',OUT=root)
        def adapt(tb):
            tb=geometry_cases(tb,int(name=='m1'),prefix='ms',family='c9')
            tb=change(tb,f'prg={prg};n={prg+8192};',f'prg={prg};n=prg;')
            tb=change(tb,'boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
            tb=change(tb,'edge_write(0);edge_write(prg-1);edge_write(prg);edge_write(prg+8);',"""
   edge_write(0);
   for(int k=16384;k<n;k+=16384)begin
    edge_write(k-1);if(boot.loader.count_complete)$fatal(1,"early completion");
    edge_write(k);
   end""")
            return change(tb,'addr=prg;addr<=n;addr+=n-prg','addr=16384;addr<=n;addr+=16384')
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=adapt)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    print('PASS guards',flush=True)


def cold(root,key):
    name,crc=GAMES[key]
    tree=name if root.name=='cross' else TREE
    cfg=f".ms_small(1'b{int(name=='m1')}),"
    def adapt(tb):
        if tree==TREE:
            tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
            tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        # Use the normal cold release, never request a checkpoint load.
        tb=change(tb,'reg tracking=0;',"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk) if(tracking && core.rom_cpu_sample) begin
  if(ca=='h3fffc) vec_lo<=1;
  if(ca=='h3fffd && vec_lo) vec_hi<=1;
 end""")
        start=tb.index(' $readmemh("slot.hex",checkpoint);')
        return tb[:start]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(150000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,boot_only=True,buttons=0)
    print('PASS cold',key,flush=True)

def stream(root,game):
    name=GAMES[game][0]
    board=root/(name if root.name=='cross' else TREE)
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' task cmd')[0]
    tb=change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'h{(1<<CARTS[name][1])-1:x}),")
    tb+="""
 int fd,a,v,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d",a);
   if(n==1)begin
    if(a!=0)begin
     if($fscanf(fd,"%d",v)!=1)$fatal(1,"short write");
     addr=a;data=v;wr=1;tick();wr=0;tick();writes++;
    end else begin
     for(int k=0;k<12;k++)begin
      if($fscanf(fd,"%d",v)!=1)$fatal(1,"short frame");
      if(v==65535)$fatal(1,"missing mapping");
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
  $display("PASS MMC1 stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    log=spi.run('stream-'+game,board,'fme1103_tb',tb,'cart_nrom',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS MMC1 stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or ['guards','cold','streams',*SCENES]:
        try:
            if key=='guards':guards(root)
            elif key=='extra':
                play(OUT/'cross','zelda2550')
                play(root,'zelda2550')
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
