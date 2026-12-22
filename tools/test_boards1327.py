# SPDX-License-Identifier: MIT
"""Both latch profiles on the same tree. Run with the Starter FLOAT wrapper."""
from unittest.mock import patch
import sys
import shutil
import test_cart1147 as ax
import test_cart1145 as ux
import test_cart1129 as legacy
from test_cart1102 import run,seed
from test_boards1311 import change,geometry_cases
from prepare_boards1327 import OUT,TREE
from play_boards1327 import CAP,CARTS,GAMES,SCENES,OLD,rom,direct
import loader_cart1102 as spi


def guards(root):
    for name,cart in CARTS.items():
        is_ax=int(name=='ax256')
        profile=ax if is_ax else ux
        simulate=spi.run
        def registers(n,b,top,body,units,**kw):
            if not is_ax:
                # Sweep upper bits as well as the four physical latch bits.
                body=change(body,"16'h8002","16'hc002")
                body=change(body,'for(int i=0;i<16;i++)begin','for(int i=0;i<256;i++)begin')
                body=change(body,'for(int j=0;j<16;j++)begin','for(int j=0;j<256;j++)begin')
                body=change(body,"'hf0+i","i")
                body=change(body,"'hf0+j","j")
                body=change(body,'for(int j=0;j<16384;j++)begin',
                            'if(i>=16)continue;\n    for(int j=0;j<16384;j++)begin')
            return simulate(n,b,top,body,units,**kw)
        with patch.object(profile,'OUT',root),patch.object(profile,'CARTS',{TREE:cart}),patch.object(spi,'run',registers):
            profile.registers(TREE)
            for f in root.glob('registers-'+TREE+'-*.log'):
                shutil.copyfile(f,root/f.name.replace(TREE,name))
        def transfer(tb):
            tb=profile.guard(tb,name)
            tb=change(tb,'wire direct;', 'wire direct; wire short_prg;')
            tb=geometry_cases(tb,is_ax,prefix='ax',family='c3')
            # Direct writes are valid in both modes. Reject reserved bit 4 instead.
            tb=change(tb,f"packet('h60,0,{74+4*is_ax});",f"packet('h60,0,{82+4*is_ax});")
            boot='.read_reset(!running),.load_begin(first),'
            return change(tb,boot+'.ax_small(ax_small),',boot)
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
        print('PASS guards',name,flush=True)


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    chip={TREE:CARTS[name]}
    profile=ax if game=='rash' else ux if game=='hera' else legacy
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    buttons=None if profile is legacy else profile.pad(game,frame)
    def adapt(tb):
        return change(tb,'nes_probe core(',f"nes_probe core(.ax_small(1'b{int(name=='ax256')}),.ux_direct(1'b{direct(game)}),")
    with patch.object(profile,'OUT',CAP):
        run(key,OUT=root,GAMES={key:(TREE,crc)},CARTS=chip,seed=profile.scene,rom=lambda _:rom(game),
            adapt=adapt,record_trace=True,buttons=buttons)
    spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
    for f in root.glob('checkpoint-*.log'):
        shutil.copyfile(f,root/(key+'-'+f.name))
    data=(root/(key+'-gameplay.bin')).read_bytes()
    assert data==(OLD[key]/(key+'-gameplay.bin')).read_bytes()
    assert seed(key,OUT=CAP/'following')[784:8976]==data[784:8976]
    with patch.object(ax,'OUT',root):
        ax.display(key,False,root/TREE)
    for f in root.glob('replay-1147-'+key+'-*.log'):
        shutil.copyfile(f,root/f.name.replace('1147','1327'))
    print('PASS',key,flush=True)


def stream(root,game):
    import json
    board=root/TREE
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    axrom=game=='rash'
    flags=(0x8007 if axrom else 0xc002) | (direct(game)<<17)
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    bus=next(l for l in (board/'rtl/nes.v').read_text().splitlines() if l.startswith('assign prg_din ='))
    tb=change(tb,'.prg_din(data)','.prg_din(prg_din)')
    tb=change(tb,' cart_top dut(',f"""
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 {bus}
 cart_top dut(.flags(64'd{flags}),.prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),""")
    tb+="""
 int fd,a,v,busbyte,low,high,screen,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d %d %d %d %d %d",a,v,busbyte,low,high,screen);
   if(n==6)begin
    if(a!=0)begin
     cpumem_din=busbyte;
     write_reg(a,v);writes++;
    end else frames++;
    addr='h8000;ppu='h2000;#1;
    if(!ok || prg!==(low<<14) || a10!==screen[0])$fatal(1,"lower page/screen frame %d",frames);
    addr='hffff;#1;
    if(!ok || prg!==((high<<14)+16383))$fatal(1,"upper frame %d",frames);
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS latch stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(board/'cart_nrom.sv').read_text()+'\n'
    log=spi.run('stream-'+game,board,'cart1104_tb',units+tb,'',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS latch stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def decoder(root):
    board=root/TREE
    before=(OUT/'trial01'/TREE/'nes_plan_spi200.sv').read_text()
    after=(board/'nes_plan_spi200.sv').read_text()
    expected=change(before,"wire ours=header963||command==8'he8||command==8'he9||command==8'hea;",
                    "(* keep *) wire ours=command[7:2]==6'b111010;")
    assert after==expected
    # Drive the real SPI sampling chain. Check selection, STOP and deselection.
    tb="""
module decoder_tb;
 bit clk,reset=1,ss=1,sck,mosi,stop;
 wire selected;
 nes_plan_spi200 dut(.clk(clk),.reset(reset),.enable(1'b1),.stop(stop),.source_fault(1'b0),
    .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.selected(selected),.plan_idle(1'b1),
    .plan_ready(1'b1),.retire_done(1'b0),.chunk_ready(1'b0),.end_sealed(1'b0));
 task step;repeat(6)begin #5;clk=1;#5;clk=0;end endtask
 initial begin
  step();reset=0;step();
  for(int op=0;op<256;op++)begin
   ss=0;step();
   for(int i=7;i>=0;i--)begin
    if(selected!==0)$fatal(1,"early select");
    mosi=op[i];step();sck=1;step();sck=0;step();
   end
   if(selected!==(op>=232 && op<=235))$fatal(1,"select %h",op);
   if(op[0])stop=1;else ss=1;
   #1;if(selected!==0)$fatal(1,"cancel");
   stop=1;ss=1;step();stop=0;step();
  end
  $display("PASS E8-EB decode 256 opcodes and cancel");$finish;
 end
endmodule"""
    spi.run('decoder',board,'decoder_tb',tb,'nes_domain_reset124 nes_plan_spi200',OUT=root)
    print('PASS decoder',flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:] or ['guards',*SCENES]:
        if key=='guards':guards(root)
        elif key=='decoder':decoder(root)
        elif key=='streams':
            for game in GAMES:stream(root,game)
        else:play(root,key)
