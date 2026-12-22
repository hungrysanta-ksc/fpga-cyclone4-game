# SPDX-License-Identifier: MIT
"""Run inside Starter FLOAT. Use the same merged tree for both decoders."""
import sys
import json
import shutil
from test_fme1103 import seed as load_scene
from prepare_boards1333 import OUT,TREE
from play_boards1333 import CAP,GAMES,CARTS,SCENES,SAVE,rom
from test_boards1311 import change,geometry_cases,run,display
import loader_cart1102 as spi


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    cross=root.name=='cross'
    tree=name if cross else TREE
    chip={tree:CARTS[name]}
    games={key:(tree,crc)}
    full=not cross and key==game+str(SAVE[game])
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    def adapt(tb):
        cfg=f".fm_small(1'b{int(name=='fm1')}),"
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
        return change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
    def seed(k):
        state=load_scene(k,OUT=CAP,frame_no=frame)
        # The trace starts at the first opcode of the NMI handler.
        # The active-low NMI edge has already been accepted by the CPU.
        state[20]&=~8
        return state
    buttons=(128*(frame%140<80)+int(frame%73<18)+2*(frame%17<5)) if game=='bat' else int(frame%35<6)
    run(key,OUT=root,GAMES=games,CARTS=chip,seed=seed,rom=lambda _:rom(game),
        adapt=None if cross else adapt,record_trace=True,pins_only=not full,buttons=buttons)
    if full:
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    display(key,OUT=root,GAMES=games,edition=1333)
    print('PASS',key,flush=True)


def add_mask(tb,name):
    return change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'h{(1<<CARTS[name][2])-1:x}),")


def guards(root):
    for name,cart in CARTS.items():
        mask=(1<<(cart[2]-10))-1
        tb=add_mask((spi.TESTS/'fme1103_tb.sv').read_text(),name)
        tb=tb.replace('d*1024',f'(d&{mask})*1024').replace('(255-i)*1024',f'({mask}-i)*1024')
        tb=change(tb,'cmd(8,21);',f"""
  for(int i=0;i<8;i++)for(int d=0;d<256;d++)begin
   ppu=i*1024;cmd(i,d);ppu=i*1024+1023;wordaddr=32;lane=i;#1;
   if(pattern!==('h200000+(d&{mask})*1024+1023) || result[7:0]!==d)$fatal(1,"CHR register %d %d",i,d);
  end
  cmd(8,21);""")
        spi.run('registers-'+name,root/TREE,'fme1103_tb',tb,'cart_nrom',OUT=root)
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=lambda tb:geometry_cases(tb,int(name=='fm1'),prefix='fm',family='c8'))
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    print('PASS guards',flush=True)


def cold(root,key):
    name,crc=GAMES[key]
    tree=name if root.name=='cross' else TREE
    cfg=f".fm_small(1'b{int(name=='fm1')}),"
    def adapt(tb):
        if tree==TREE:
            tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
            tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        # Use the normal cold release, never request a checkpoint load.
        start=tb.index(' $readmemh("slot.hex",checkpoint);')
        return tb[:start]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(complete);
 if(cpu_reads<64 || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS pin capture PRG=%0d CHR=%0d",cpu_reads,chr_reads);$finish;
end
initial begin repeat(1200000)@(posedge clk);$fatal(1,"no first raster");end
endmodule"""
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,record_trace=True,pins_only=True,buttons=0)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    # A disabled display can occupy all 224 rows during startup.
    tb=change(tb,'|| !normal ||','|| normal+blanks+raw!=224 ||')
    spi.run('replay-1333-'+key,root/tree,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))
    print('PASS cold',key,flush=True)



def stream(root,game):
    name=GAMES[game][0]
    board=root/(name if root.name=='cross' else TREE)
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' initial begin')[0]
    if root.name!='cross':tb=add_mask(tb,name)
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
     addr=a;data=v;wr=1;tick();wr=0;writes++;
    end else begin
     for(int k=0;k<12;k++)begin
      if($fscanf(fd,"%d",v)!=1)$fatal(1,"short frame");
      if(v==65535)begin
       if(frames>2 || k==3 || (frames==2 && k<4))$fatal(1,"missing mapping");
       continue;
      end
      if(k<4)begin
       addr='h8000+k*8192;#1;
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
  $display("PASS FME7 stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    log=spi.run('stream-'+game,board,'fme1103_tb',tb,'cart_nrom',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS FME7 stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or ['guards','streams',*SCENES,'cold']:
        try:
            if key=='paired':
                for k in ('danpei2700','danpei2250'):
                    play(OUT/'cross',k)
                    play(root,k)
            elif key=='guards':guards(root)
            elif key=='cold':
                for game in GAMES:cold(root,game)
            elif key=='streams':
                for game in GAMES:stream(root,game)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            failures.append(key)
    if failures:raise SystemExit(str(failures))
