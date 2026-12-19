# SPDX-License-Identifier: MIT
"""Run inside Starter FLOAT. Use the same merged tree for both decoders."""
from functools import partial
from unittest.mock import patch
import sys
import struct
import shutil
import test_cart1148 as old
from prepare_boards1332 import OUT,TREE,VRC4E
from play_boards1332 import CAP,GAMES,CARTS,SCENES,SAVE,pad,rom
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
        return change(tb,'nes_probe core(',f"nes_probe core(.vrc_small(1'b{int(name=='v23l')}),")
    seed=partial(old.scene,OUT=CAP,GAMES=GAMES,CARTS=CARTS)
    run(key,OUT=root,GAMES=games,CARTS=chip,seed=seed,rom=lambda _:rom(game),
        adapt=None if cross else adapt,record_trace=True,pins_only=not full,buttons=pad(game,frame))
    if full:
        spi.checkpoint(OUT=root,CARTS=chip,cart_name=TREE,scene=key)
        for f in root.glob('checkpoint-*.log'):
            shutil.copyfile(f,root/(key+'-'+f.name))
    display(key,OUT=root,GAMES=games,edition=1332)
    print('PASS',key,flush=True)


def guards(root):
    simulate=spi.run
    for name,cart in CARTS.items():
        e=int(name=='v23l')
        def regs(n,b,top,tb,units,**kw):
            tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4+(e<<14)}),")
            simulate('registers-'+name,b,top,tb,units,**kw)
        with patch.object(spi,'run',regs):
            old.registers(TREE,OUT=root,short=False,a0=4 if e else 8,a1=8 if e else 4)
        def transfer(tb):
            tb=geometry_cases(tb,e,prefix='vrc',family='c7')
            # Both wiring modes use the same 512 KiB loader.
            boot='.read_reset(!running),.load_begin(first),'
            return change(tb,boot+'.vrc_small(vrc_small),',boot)
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=transfer)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    print('PASS guards',flush=True)


def cold(root,key):
    name,crc=GAMES[key]
    cfg=f".vrc_small(1'b{int(name=='v23l')}),"
    def adapt(tb):
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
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
    run(key,OUT=root,GAMES={key:(TREE,crc)},CARTS={TREE:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,record_trace=True,pins_only=True,buttons=0)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    # A disabled display can occupy all 224 rows during startup.
    tb=change(tb,'|| !normal ||','|| normal+blanks+raw!=224 ||')
    spi.run('replay-1332-'+key,root/TREE,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))
    print('PASS cold',key,flush=True)



def stream(root,game):
    """Compare CPU writes against Mesen snapshots. CPU cycles between writes
    are not replayed, so the live IRQ counter is covered by guards instead.
    """
    name,_=GAMES[game]
    e=int(name=='v23l')
    records=(CAP/(game+'.states')).read_text().split('FRAME ')[1:]
    events=iter(struct.iter_unpack('<HHB',(CAP/(game+'.ports')).read_bytes()))
    current=next(events)
    path=root/(game+'-ports.txt')
    frames=[]
    writes=0
    with path.open('w') as fp:
        def emit(a,v):
            nonlocal writes
            if a>=0x8000:
                fp.write(f'{a:x} {v:x}\n')
                writes+=1
        for record in records:
            lines=record.splitlines()
            frame=int(lines[0])
            frames.append(frame)
            state=dict(s.split('=',1) for s in lines[1:])
            while current[0]<frame:
                emit(*current[1:])
                current=next(events,(65536,0,0))
            def get(k):
                v=state['mapper.'+k]
                return int(v=='true') if v in ('true','false') else int(v)
            ctrl=get('prgReg0')|(get('prgReg1')<<5)|(get('prgMode')<<10)
            ctrl|=get('irq.irqReloadValue')<<13
            for i,field in enumerate(('Enabled','EnabledAfterAck','CycleMode')):
                ctrl|=get('irq.irq'+field)<<(38+i)
            banks=0
            for i in range(8):
                offset=get('chrMemoryOffset'+str(i*4))
                assert 0<=offset<262144 and not offset%1024
                banks|=(offset>>10)<<(8*i)
            fp.write(f'{frame:x} {ctrl:x} {banks:x}\n')
        if current[0]<65536:emit(*current[1:])
        for t,a,v in events:emit(a,v)
    assert frames==[60*i+j for i in range(1,121) for j in (0,1)]
    assert writes>0
    b=root/(name if root.name=='cross' else TREE)
    tb=(spi.TESTS/'cart1118_tb.sv').read_text().split(' int a,bank0,bank1;')[0]
    tb=change(tb,'@SHORT@','0')
    tb=change(tb,'cart_top dut(',f"cart_top dut(.flags(64'd{4+(e<<14)}),.Savestate_MAPRAMactive(restore || regnum==33),")
    if root.name=='cross':tb=tb.replace(f".flags(64'd{4+(e<<14)}),",'')
    tb+="""
 int fd,n,port,rows=0,writes=0;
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
     if({saved_ctrl[40:38],saved_ctrl[20:13],saved_ctrl[10:0]}!==
        {value[40:38],value[20:13],value[10:0]})$fatal(1,"PRG/IRQ frame %d",port);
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
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    log=spi.run('stream-'+game,b,'cart1118_tb',units+tb,'',OUT=root,pins=path)
    assert f'PASS VRC stream writes={writes} snapshots={len(frames)}' in log
    print('PASS stream',game,writes,len(frames),flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or ['guards','streams',*SCENES,'cold']:
        try:
            if key=='guards':guards(root)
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
