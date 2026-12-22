# SPDX-License-Identifier: MIT
"""Shared admission, mapper/IRQ, gameplay and SPI save checks for v47."""
from play_boards1362 import *
from unittest.mock import patch
import test_boards1349 as prev
import test_cart1150 as hk
import loader_cart1102 as spi
import traceback
from test_boards1311 import change,run,display

def config(tb,name):
    cfg=prev_config(tb,name)
    return change(cfg,'nes_probe core(',f"nes_probe core(.vrc7(1'b{int(name=='vrc7b')}),")
prev_config=prev.config

def guards(root,full=True):
    simulate=spi.run
    def inject(n,b,t,tb,*args,**kw):
        if n=='registers-'+TREE:
            n='registers-vrc7b'
            tb=change(tb,'cart_top dut(',"cart_top dut(.flags(64'd65540),")
        elif n.startswith('boot-'):
            tb=change(tb,"8'hd6","8'hde")
            tb=change(tb,'k!=79','k!=79 && k!=82 && k!=83')
            tb=change(tb,'top.vrc_small!==',f"top.vrc7!==1'b{int(n=='boot-vrc7b')} || top.vrc_small!==")
            tb=tb.replace('PASS 1349','PASS 1362')
        elif n=='boundary':
            tb=change(tb,'.vrc_small(vrc_mem),.vrc_narrow(width_mem)', '.vrc7(seven_mem),.vrc_small(vrc_mem),.vrc_narrow(width_mem)')
            tb=change(tb,'vrc_mem!==vrc_small','seven_mem!==vrc7 || vrc_mem!==vrc_small')
            tb=change(tb,'m<4','m<5')
            tb=change(tb,'id=m==3',"id=m==4 ? 'hb4 : m==3")
            tb=change(tb,'vrc_small!==m[0]','vrc7!==m[2] || vrc_small!==m[0]')
            tb=tb.replace('36 ','45 ')
        return simulate(n,b,t,tb,*args,**kw)
    prev.registers(root)
    with patch.object(spi,'run',inject),patch.object(hk,'OUT',root):
        hk.registers(TREE)
        for name in CARTS:
            prev.boot(root,name)
            print('PASS boot',name,flush=True)
        prev.boundary(root)
        prev.addresses(root)
        if not full:return
        for name in ('v23s','v23l'):prev.full_load(root,name)

def play(root,key):
    if key in four.SCENES:
        prev.play(root,key)
        return
    frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
    games={key:(TREE,seven.GAMES['tiny2'][1])}
    carts={TREE:CARTS['vrc7b']}
    with patch.object(hk,'OUT',CAP):
        run(key,OUT=root,GAMES=games,CARTS=carts,seed=hk.scene,rom=lambda _:rom('tiny2'),
            adapt=lambda tb:config(tb,'vrc7b'),record_trace=True,pins_only=key!='tiny221',buttons=seven.pad('tiny2',frame))
    if key=='tiny221':
        spi.checkpoint(OUT=root,CARTS=carts,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):shutil.copyfile(f,root/(key+'-'+f.name))
    display(key,OUT=root,GAMES=games,edition=1362)

def replay(root,key):
    src=FOUR.parent
    shutil.copyfile(src/(key+'-pins.txt'),root/(key+'-pins.txt'))
    display(key,OUT=root,GAMES={key:(TREE,0)},edition=1362)


def stream7(root):
    """Drive every recorded mapper write, comparing all three PRG and eight CHR pages."""
    import struct
    path=root/'tiny2-ports.txt'
    records=(CAP/'tiny2.states').read_text().split('FRAME ')[1:]
    events=list(struct.iter_unpack('<HHB',(CAP/'tiny2.ports').read_bytes()))
    at=0
    frames=[]
    with path.open('w') as fp:
        for record in records+['65536']:
            lines=record.splitlines()
            frame=int(lines[0])
            while at<len(events) and events[at][0]<frame:
                _,port,value=events[at]
                assert port>=32768
                fp.write(f'{port:x} {value:x}\n')
                at+=1
            if frame==65536:break
            frames.append(frame)
            d=dict(row.split('=',1) for row in lines[1:])
            def get(k):
                val=d['mapper.'+k]
                return int(val=='true') if val in ('true','false') else int(val)
            assert get('page3')==31
            val=get('page0') | get('page1')<<5 | get('page2')<<41
            val|=(get('controlFlags')&3)<<10 | (get('controlFlags')>>7)<<46
            val|=get('irq.irqReloadValue')<<12
            for i,field in enumerate(('Enabled','EnabledAfterAck','CycleMode')):
                val|=get('irq.irq'+field)<<(37+i)
            banks=sum((get('chrMemoryOffset'+str(i*4))//1024)<<(8*i) for i in range(8))
            fp.write(f'{frame:x} {val:x} {banks:x}\n')
    assert frames==[60*i+j for i in range(1,121) for j in (0,1) if 60*i+j!=5100]
    assert at==len(events)==227973
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' int a,bank0,bank1;')[0].replace('@SHORT@','0')
    tb=change(tb,'cart_top dut(',"cart_top dut(.flags(64'd65540),.Savestate_MAPRAMactive(restore || regnum==33),")
    tb+="""
 int fd,n,port,writes=0,rows=0;
 reg [63:0] value,banks;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%h %h",port,value);
   if(n==2)begin
    if(port>=32768)begin put(port,value[7:0]);writes++;end
    else begin
     if($fscanf(fd,"%h",banks)!=1)$fatal(1,"missing CHR vector");
     capture_control();
     if({saved_ctrl[46:41],saved_ctrl[39:37],saved_ctrl[19:0]}!==
        {value[46:41],value[39:37],value[19:0]})$fatal(1,"PRG/IRQ frame %d %h %h",port,saved_ctrl,value);
     for(int i=0;i<8;i++)begin
      ppu=i<<10;#1;
      if(chr!==('h200000+(banks[8*i+:8]<<10)))$fatal(1,"CHR frame %d bank %d",port,i);
     end
     rows++;
    end
   end else if(!$feof(fd))$fatal(1,"malformed stream");
  end
  $display("PASS VRC stream writes=%0d snapshots=%0d",writes,rows);$finish;
 end
endmodule
"""
    b=root/TREE
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('stream-tiny2',b,'cart1118_tb',units+tb,'',OUT=root,pins=path)

def compare(root):
    """Compare original vs merged chip signals before and after each M2 write, including slot reloads."""
    b=root/TREE
    for name,arg in BEGIN.items():
        src=SEVEN if name=='vrc7b' else FOUR
        old=(src/'cart_nrom.sv').read_text().replace('cart_top','prior_top').replace('nes_cart1056','prior_mapper')
        tb=(spi.TESTS/'cart1118_tb.sv').read_text()
        common=tb[tb.index(' wire [63:0] state_out;'):tb.index(' task tick;')]
        common=common.replace('cart_top dut(',f"cart_top dut(.flags(64'd{4+((arg>>2 & 7)<<14)}),.Savestate_MAPRAMactive(restore || regnum==33),")
        prior=common.replace('cart_top dut(','prior_top reference(')
        for token in ('state_out','prg','chr','hint','dout','ok','drive','a10','irq'):
            prior=prior.replace(' '+token+';', ' '+token+'_old;').replace(','+token+';',','+token+'_old;')
            prior=prior.replace(' '+token+',',' '+token+'_old,').replace(','+token+',',','+token+'_old,')
            prior=prior.replace('('+token+')','('+token+'_old)')
        tb=tb.split(' wire [63:0] state_out;')[0].replace('@SHORT@','0')+common+prior+"""
 task compare_pins;
  #1;
  if({prg,chr,hint,dout,ok,drive,a10,irq,state_out}!=={prg_old,chr_old,hint_old,dout_old,ok_old,drive_old,a10_old,irq_old,state_out_old})
    $fatal(1,"mapper mismatch %h %h %d %h %h",addr,data,lane,state_out,state_out_old);
 endtask
 int seed=1362;
 initial begin
  #5;clk=1;#5;clk=0;reset=0;
  for(int i=0;i<32768;i++)begin
   addr=$random(seed);data=$random(seed);ppu=$random(seed);
   regnum=32+(i>>3 & 1);lane=i&7;
   restore=(i%257==0);wr=!restore && addr[15];preview=wr;
   if(wr)regnum=32;
   state_in={$random(seed),$random(seed)};
   compare_pins();clk=1;#4;clk=0;wr=0;preview=0;restore=0;compare_pins();
  end
  $display("PASS differential 32768 cycles");$finish;
 end
endmodule
"""
        units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
        spi.run('diff-'+name,b,'cart1118_tb',units+old+'\n'+tb,'',OUT=root)

def status(root):
    """Change all nine loader indications just after sampling, check the byte on MISO."""
    bus=(spi.TESTS/'namco1099_loader.sv').read_text()
    tb="""`timescale 1ns/1ps
module status1362;
 bit clk,reset=1,ss=1,sck,mosi;
 always #3 clk=!clk;
 wire miso;
 bit [8:0] v;
 nes_rom_spi_check dut(.mem_clk(clk),.reset(reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
  .spi_miso(miso),.load_ready(v[0]),.loaded(v[2]),.run_enable(v[3]),.boot_fault(v[5]),
  .boot_error(4'd0),.loaded_bytes(20'd0),.check_fault(1'b0),.check_response(1'b0),.check_ready(1'b0));
 always @(posedge clk)if(dut.command_first_byte)v<=~v;
""" + bus[bus.index(' byte rx'):bus.index(' task automatic status')]+"""
 logic [7:0] expected;
 initial begin
  for(int cmd=0;cmd<2;cmd++)for(int i=0;i<512;i++)begin
   reset=1;#96;reset=0;#96;
   v=i;
   force dut.verified=v[8];
   force dut.check_done=v[7];
   force dut.check_enable=v[6];
   force dut.fault=v[4];
   force dut.check_busy=v[1];
   expected={i[8:4],i[3]&&!i[4],i[2]&&!i[4],i[6]?i[1]:i[0]&&!i[4]};
   packet(cmd?'h6a:'h65,0,0);
   if(v!==(i[8:0]^9'h1ff) || rx[2]!==expected)$fatal(1,"flags %h cmd=%d got=%h expected=%h",i,cmd,rx[2],expected);
  end
  $display("PASS status 1024 coherent flag replies");$finish;
 end
endmodule
"""
    spi.run('status',root/TREE,'status1362',tb,'nes_rom_spi',OUT=root)

if __name__=='__main__':
    root=OUT/sys.argv[1]
    failed=[]
    with patch.multiple(prev,config=config,TREE=TREE,CARTS=CARTS,GAMES=GAMES,rom=rom):
        for task in sys.argv[2:]:
            try:
                if task=='guards':guards(root)
                elif task=='final':guards(root,False)
                elif task=='status':status(root)
                elif task=='compare':compare(root)
                elif task=='stream7':stream7(root)
                elif task=='cold':
                    for game in GAMES:prev.cold(root,game)
                elif task=='streams':
                    for game in four.GAMES:prev.stream(root,game)
                elif task=='screen':
                    for key in list(four.SCENES)+['tmnt300','tmnt450','tmnt480','tmnt540','tmnt600','tmnt720']:
                        if key not in ('tmnt50','gradius17'):replay(root,key)
                elif task=='edge':prev.edge(root)
                else:play(root,task)
                print('PASS',task,flush=True)
            except Exception:
                traceback.print_exc()
                failed.append(task)
    if failed:raise SystemExit(str(failed))
