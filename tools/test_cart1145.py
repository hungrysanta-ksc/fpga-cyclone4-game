from play_cart1145 import *
from test_cart1102 import run,seed

from test_cart1105 import test
from verify_cart1145 import SAMPLES,SAVE
import traceback,struct,hashlib
import loader_cart1102 as spi
def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    struct.pack_into('<Q',state,33*8,row[14])
    state[20]&=~8
    return state

def pad(game,frame):
    values=conditions(game)
    return sum(1<<i for i,k in enumerate(['a','b','select','start','up','down','left','right'])
               if eval(values.get(k,'false'),{'__builtins__':{},'frame':frame,'false':False}))

def trial(key,full):
    game=next(game for game in GAMES if key.startswith(game))
    games={key:GAMES[game]}
    args=dict(OUT=OUT,CARTS=CARTS,GAMES=games,rom=lambda _:rom(game))
    frame=int((OUT/(key+'.trace')).read_bytes().split(b' ',1)[0])
    # Match the controller at the sampled NMI.
    buttons=pad(game,frame)
    if full:
        test(key,OUT=OUT,CARTS=CARTS,GAMES=games,scene=scene,ARGS=dict(args,buttons=buttons))
    else:
        alias=key+'sync'
        (OUT/(alias+'.trace')).write_bytes((OUT/(key+'.trace')).read_bytes())
        args['GAMES']={alias:GAMES[game]}
        run(alias,seed=scene,pins_only=True,buttons=buttons,**args)
        (OUT/(key+'-pins.txt')).write_bytes((OUT/(alias+'-pins.txt')).read_bytes())
    display(key,full,OUT/GAMES[game][0])
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{frame} {buttons} {hashlib.sha256(pins).hexdigest()}')

def display(key,full,board):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    if full:assert seed(key,OUT=OUT/"following")[784:8976]==(OUT/(key+'-gameplay.bin')).read_bytes()[784:8976]
    tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),.address_change(change),.pattern_data(pattern),")
    tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run(f'replay-1145-{key}',board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def guard(tb,name):
    prg=1<<CARTS[name][1]
    tb=tb.replace('wire short_prg;', 'wire direct;').replace('endpoint(.mem_clk','endpoint(.ux_direct(direct),.mem_clk')
    tb=tb.replace('half<=0','half<=1').replace('4*half','8*half').replace(f'prg={prg};n={prg+8192};',f"""
   prg={prg};n=prg;
   restart();packet('h60,0,6);
   if(!spi_failed || loaded || running)$fatal(1,"invalid config accepted");""")
    tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
    tb=tb.replace('edge_write(0);edge_write(prg-1);edge_write(prg);edge_write(prg+8);',"""
   if(direct!==half[0])$fatal(1,"BEGIN");
   edge_write(0);
   for(int k=16384;k<n;k+=16384)begin
    edge_write(k-1);if(boot.loader.count_complete)$fatal(1,"early completion");
    edge_write(k);
   end""")
    return tb.replace('addr=prg;addr<=n;addr+=n-prg','addr=16384;addr<=n;addr+=16384')

def registers(name):
    b=OUT/name
    bus=next(line for line in (b/'rtl/nes.v').read_text().splitlines() if line.startswith('assign prg_din ='))
    tb=(spi.TESTS/'cart1104_tb.sv').read_text().split(' initial begin')[0]
    tb=tb.replace("load(1'b0)","load(load)").replace("wren(1'b0)","wren(load)").replace("10'd0","10'd32").replace("64'd0","saved")
    tb=tb.replace('.prg_din(data)','.prg_din(prg_din)').replace(' cart_top dut(', """ bit load;
 bit [63:0] saved;
 wire [63:0] q;
 bit [12:0] lane;
 bit [3:0] cfg;
 wire prg_conflict,prg_conflict_d0;
 wire [7:0] dbus=data;
 wire [7:0] prg_din;
 bit [7:0] cpumem_din;
 """+bus+"""
 cart_top dut(.flags({44'd0,cfg,16'h8002}),.SaveStateBus_Dout(q),.Savestate_MAPRAMAddr(lane),
 .prg_conflict(prg_conflict),.prg_conflict_d0(prg_conflict_d0),""")
    tb+="""
 initial begin
  for(int m=0;m<16;m++)begin
   int mask;
   mask=(2 << (m>>2))-1;
   cfg=m;reset=1;tick();reset=0;tick();if(q!==0)$fatal;
   for(int i=0;i<16;i++)begin
    for(int j=0;j<16;j++)begin
     cpumem_din='hf0+j;
     write_reg('h8000+j,'hf0+i);
     if(q!==(i & mask & (cfg[1]?15:j)) || prg_conflict!==!cfg[1])$fatal(1,"bus %d",m);
     write_reg('hffff-j,'hf0+i);
     if(q!==(i & mask & (cfg[1]?15:j)))$fatal(1,"upper bus");
    end
    for(int j=0;j<16384;j++)begin
     addr='h8000+j;#1;if(!ok || prg!==(i&mask)*16384+j)$fatal(1,"page %d",m);
     addr='hc000+j;#1;if(!ok || prg!==mask*16384+j)$fatal(1,"fixed %d",m);
    end
    for(int k=1;k<8;k++)begin lane=k;#1;if(q!==0)$fatal;end
    lane=0;#1;saved=q;
    write_reg('h8000,15-i);wr=1;load=1;tick();wr=0;load=0;#1;if(q!==(i&mask))$fatal;
    write_reg('h7fff,0);if(q!==saved || ok || prg_conflict)$fatal;
   end
   for(int i=0;i<12288;i++)begin
    ppu=i;#1;
    if(!ca || a10!==(cfg[0]?ppu[10]:ppu[11]))$fatal;
    if(i<8192 && (chr!=='h200000+i || hint!==chr))$fatal;
    if(i>=8192 && chr!=='h3a0000+1024*a10+i%1024)$fatal;
   end
  end
  $display("PASS UxROM 16 configurations, direct and AND, fixed and switched banks, CHR RAM, H/V, save and restore");
  $finish;
 end
endmodule"""
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    if name in CARTS:
        tb=tb.replace('for(int m=0;m<16;m++)','for(int m=13;m<=15;m+=2)').replace(
            'if(q!==saved || ok || prg_conflict)$fatal;',"""if(q!==saved || !ok || prg_conflict)$fatal;
            for(int a=0;a<8192;a++)begin
             addr='h6000+a;wr=1;#1;
             if(!ok || prg_conflict || prg!=='h3c0000+a)$fatal;
             wr=0;#1;if(!ok || prg!=='h3c0000+a)$fatal;
            end""").replace('16 configurations','2 configurations with 8 KiB work RAM').replace('H/V','vertical')
    if name=='ux512':
        tb=tb.replace('mask=(2 << (m>>2))-1;', 'mask=31;').replace('i<16;', 'i<32;').replace('j<16;', 'j<32;').replace("'hf0","'he0").replace('15:j','31:j').replace('15-i','31-i')
    spi.run('registers-'+name,b,'cart1104_tb',units+tb,'',OUT=OUT)

if __name__=='__main__':
    failed=[]
    samples=[("" if i==SAVE[g] else "+")+g+str(i) for g in GAMES for i in SAMPLES[g]]
    for key in sys.argv[1:] or ["registers",*CARTS,*samples]:
        try:
            if key=='registers':
                for name in CARTS:registers(name)
            elif key in CARTS:spi.loader(key,OUT=OUT,CARTS=CARTS,adapt=lambda tb:guard(tb,key))
            else:trial(key.lstrip('+'),not key.startswith('+'))
        except Exception:
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
            failed.append(key)
    if failed:raise RuntimeError(failed)
