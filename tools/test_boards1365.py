# SPDX-License-Identifier: MIT
"""Single-seat RTL checks for the shared NROM / MMC3 / TxSROM image."""
from pathlib import Path
import json,sys,shutil,traceback
from unittest.mock import patch
import test_boards1322 as mm
import test_galaga1302 as ga
from prepare_boards1365 import OUT,M,N,TREE,PROBES
from test_boards1311 import change
import loader_cart1102 as spi

CASES=('galaga','f310','boss460','wood','arma','gun','chip2','uninvited')
OLD=PROBES/'nes-window1303'
GAMES={**mm.GAMES,**ga.GAMES,'bokosuka':('nr0',0xbdf55be5)}
CARTS={**mm.CARTS,**ga.CARTS}
def rom(k):
    if k=='bokosuka':return Path.home()/'Downloads/nes4/Bokosuka Wars (J) [p1].nes'
    return ga.rom(k) if k=='galaga' else mm.rom(k)

def play(root,key):
    if key=='galaga':
        def adapt(tb):
            tb=change(tb,'nes_probe core(',"nes_probe core(.nrom(1'b1),.m4_small(1'b0),.mt_small(1'b0),.vertical(1'b0),")
            tb=change(tb,'nes_rom_early service(',"nes_rom_early service(.nrom(1'b1),.m4_small(1'b0),")
            return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        carts={TREE:ga.CARTS['nr0']}
        mm.run(key,OUT=root,GAMES={key:(TREE,ga.GAMES[key][1])},CARTS=carts,seed=ga.scene,rom=rom,
               record_trace=True,adapt=adapt,buttons=0)
        with patch.dict(mm.GAMES,{key:('m4lc',ga.GAMES[key][1])}):
            mm.replay(root,key)
        spi.checkpoint(OUT=root,CARTS=carts,cart_name=TREE,scene=key)
        for p in root.glob('checkpoint-*.log'):shutil.copyfile(p,root/(key+'-'+p.name))
    else:
        old=mm.run
        def run(*args,**kw):
            adapt=kw['adapt']
            def bind(tb):
                return adapt(tb).replace('nes_probe core(',"nes_probe core(.nrom(1'b0),").replace(
                    'nes_rom_early service(',"nes_rom_early service(.nrom(1'b0),")
            kw['adapt']=bind
            return old(*args,**kw)
        with patch.object(mm,'run',run):mm.play(root,key,True)

def attract(root):
    import compare_galaga1303 as obj
    def verify(name,b,top,tb,files,**kw):
        tb=change(tb,'nes_native_compact181 dut(',"nes_native_compact181 dut(.small_bg(1'b0),.vertical(1'b0),")
        return spi.run(name,root/TREE,top,tb,files,**kw)
    with patch.multiple(obj,ROOT=root,run=verify):obj.simulate()
    assert (root/'objects.txt').read_bytes()==(OLD/'objects.txt').read_bytes()

def begin(root):
    import test_boards1363 as sweep
    def folder(key,mode='debug'):
        return {TREE:root/'fit','m4u':M.parent/'fit','nr0':N.parent}[key]
    with patch.multiple(sweep,NAMES=['m4u','nr0',TREE],folder=folder,OUT=root):
        sweep.simulate(include_release=False)
    args={k:set(v['arguments']) for k,v in json.loads((root/'begin.json').read_bytes()).items()}
    assert not args['m4u']&args['nr0'] and args[TREE]==args['m4u']|args['nr0'] and len(args[TREE])==18

def io(root,k):
    old=spi.run
    def run(n,b,top,tb,*args,**kw):
        if top=='namco1099_loader':
            tb=change(tb,"rx[1]!==8'hbf","rx[1]!==8'he0")
            tb=change(tb,"packet('h60,0,2);\n   if(!spi_failed || ready || loaded)","packet('h60,0,34);\n   if(!spi_failed || ready || loaded)")
            tb=change(tb,"wire short_prg,","wire short_prg,nrom,")
            tb=change(tb,".m4_small(m4_small),",".nrom(nrom),.m4_small(m4_small),")
            tb=change(tb,'|| vertical!==','|| nrom || vertical!==')
        return old(n,b,top,tb,*args,**kw)
    with patch.object(spi,'run',run):
        mm.hor.io(root,k,TREE=TREE,CARTS=mm.CARTS,unified=True)

def fixed(root):
    from test_cart1142 import reset_guard
    def transfer(tb):
        tb=reset_guard(tb).replace("count<'h80000","count<(nr_config[1] ? 'h6000 : 'ha000)")
        tb=change(tb,'wire [1:0] nr_config;', 'wire [1:0] nr_config; wire nrom,mt;')
        tb=change(tb,'.nr_config(nr_config),', '.vertical(nr_config[0]),.m4_small(nr_config[1]),.nrom(nrom),.mt_small(mt),')
        tb=change(tb,'.short_prg(nr_config[1]),','.nrom(nrom),.m4_small(nr_config[1]),')
        tb=change(tb,'if(nr_config!==','if(!nrom || mt || nr_config!==')
        tb=change(tb,'restart();bad_crc=1;',"""restart();packet('h65,0,0);
   if(rx[1]!==8'he0)$fatal(1,"family");
   packet('h60,0,2+4*half);packet('h60,0,66);
   if(!spi_failed || !nrom || nr_config!=={half[0],half[1]})$fatal(1,"rebind");
   restart();bad_crc=1;""")
        return tb
    spi.loader(TREE,OUT=root,CARTS={TREE:ga.CARTS['nr0']},adapt=transfer)
    for p in root.glob('loader-'+TREE+'-*.log'):shutil.copyfile(p,root/p.name.replace(TREE,'nr0'))
    tb="""`timescale 1ns/1ps
module fixed1365;
 bit clk,reset=1,wr,short_prg,vertical;
 bit [15:0] a;
 bit [13:0] c;
 wire [24:0] p;
 wire [21:0] q,hint;
 wire allow,irq,ce,a10,chr_allow;
 wire [63:0] saved;
 cart_top dut(.clk(clk),.ce(1'b1),.cpu_ce(1'b1),.reset(reset),.paused(1'b0),
   .flags({43'd0,1'b1,3'd0,vertical,short_prg,15'd4}),.prg_ain(a),.prg_din(~a[7:0]),
   .prg_read(!wr),.prg_write(wr),.prg_allow(allow),.prg_aout(p),.irq(irq),
   .game148_hint_logic(c),.game148_hint_physical(hint),.game158_preview_write(wr),
   .chr_ain_orig(c),.chr_aout(q),.chr_allow(chr_allow),.chr_read(1'b1),.vram_ce(ce),.vram_a10(a10),
   .SaveStateBus_wren(wr),.SaveStateBus_rst(reset),.SaveStateBus_load(wr),.SaveStateBus_Adr(10'd32),
   .SaveStateBus_Din('1),.SaveStateBus_Dout(saved));
 initial begin
   for(int m=0;m<4;m++)begin
     {short_prg,vertical}=m[1:0];
     reset=1;#1;clk=1;#1;clk=0;reset=0;
     for(int j=0;j<131072;j++)begin
       wr=j[16];a=j[15:0];c=j[13:0];#1;clk=1;#1;clk=0;
       if(irq!==0 || saved!==0 || chr_allow!==0 || allow!==(a<8192 || (a[15]&&!wr)))$fatal(1,"control");
       if(p!==(a<8192 ? 'h380000+(a&2047) : a&(short_prg ? 'h3fff : 'h7fff)))$fatal(1,"PRG");
       if(ce!==c[13] || a10!==(vertical ? c[10] : c[11]) || hint!==('h200000+(c&8191)))$fatal(1,"mirror");
       if(q!==(ce ? 'h3a0000+(a10*1024)+(c&1023) : hint))$fatal(1,"CHR");
     end
   end
   $display("PASS fixed NROM 524288 CPU PPU IRQ save checks");$finish;
 end
endmodule"""
    units=(root/TREE/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(root/TREE/'cart_nrom.sv').read_text()+'\n'
    spi.run('fixed',root/TREE,'fixed1365',units+tb,'',OUT=root)

def epoch(root):
    tb="""`timescale 1ns/1ps
module epoch1365;
 bit nrom,m4_small,mem_clk,nes_clk,reset,local_reset,load_begin,load_valid,loaded,run_enable,loader_fault;
 bit [19:0] loaded_bytes;
 wire source_ready,source_is_rom,source_writing;
 wire [31:0] live_epoch;
 nes_source_epoch207 dut(.*);
 always #3 mem_clk=~mem_clk;
 always #23 nes_clk=~nes_clk;
 task automatic expect_state(input bit valid);
  #1;
  if({source_ready,source_is_rom,source_writing}!=={valid,valid,~valid} ||
     (valid && live_epoch!==1))$fatal(1,"invalid source admission");
 endtask
 task automatic settle(input bit valid);
  repeat(12)@(negedge nes_clk);expect_state(valid);
 endtask
 task automatic pulse;
  @(negedge mem_clk);load_begin=1;expect_state(0);
  @(negedge mem_clk);load_begin=0;
 endtask
 initial begin
  for(int i=0;i<4;i++)begin
   reset=1;local_reset=1;run_enable=0;loaded=0;
   {nrom,m4_small}=i[1:0];
   loaded_bytes=((nrom ? 32768 : 262144)>>m4_small)+(nrom ? 8192 : 262144);
   repeat(4)@(negedge mem_clk);reset=0;local_reset=0;
   loaded=1;run_enable=1;settle(0);
   loaded=0;run_enable=0;pulse();
   loaded=1;run_enable=1;loaded_bytes--;settle(0);
   loaded_bytes++;settle(1);
   local_reset=1;run_enable=0;expect_state(0);settle(0);
   local_reset=0;run_enable=1;settle(1);
   loader_fault=1;expect_state(0);loader_fault=0;settle(1);
   pulse();settle(0);local_reset=1;settle(0);local_reset=0;settle(0);
  end
  $display("PASS epoch 4 shapes, short length, STOP resume, fault and duplicate BEGIN");$finish;
 end
endmodule"""
    spi.run('epoch',root/TREE,'epoch1365',tb,'nes_domain_reset124 nes_source_epoch207',OUT=root)

def memory(root):
    """Check real write strobes and readback at both PRG/CHR and lane boundaries."""
    import test_boards1343 as pins
    original=spi.run
    def run(name,b,top,tb,*args,**kwargs):
        if name=='full-load':
            for size in (16384,32768):
                test=change(tb,".cd(1'b0),.short_prg(1'b0),.bank_mask(2'b10)",
                            f".nrom(1'b1),.m4_small(1'b{int(size==16384)})")
                test=test.replace('32768',str(size)).replace('163840',str(size+8192))
                original(name+'-'+str(size),root/TREE,top,test,*args,**kwargs)
            return
        tb=change(tb,'.cd(cd),.short_prg(short_prg),.bank_mask(mask)', '.nrom(cd),.m4_small(short_prg)')
        tb=tb.replace('top.queued','(!top.reader.idle)')
        tb=tb[:tb.index('for(int m=0;')]+"""for(int m=0;m<4;m++)begin
    cd=m[1];short_prg=m[0];
    prg=(cd ? 32768 : 262144)>>short_prg;
    total=prg+(cd ? 8192 : 262144);
    init();
    for(int i=0;i<total;i+=8192)begin
     read_at(i);read_at(i+8191);
    end
    for(int i=0;i<16;i++)read_at(prg+i);
    """+tb[tb.index('addr=total;req=1;'):]
        tb=change(tb,'readback 8 sizes','readback 4 sizes')
        return original(name,root/TREE,top,tb,*args,**kwargs)
    with patch.object(spi,'run',run):
        pins.readback(root)
        pins.full_load(root)

def cold(root,key):
    name,crc=GAMES[key]
    chip,p,c,v=CARTS[name]
    n=int(chip==0xa7)
    s=int(p==(14 if n else 17))
    vert=int(v if not n else bool(rom(key).read_bytes()[6]&1 or crc==0xbdf55be5))
    def adapt(tb):
        tb=change(tb,'nes_probe core(',f"nes_probe core(.nrom(1'b{n}),.m4_small(1'b{s}),.mt_small(1'b{int(chip==0x9e)}),.vertical(1'b{vert}),")
        tb=change(tb,'nes_rom_early service(',f"nes_rom_early service(.nrom(1'b{n}),.m4_small(1'b{s}),")
        vector=(1<<p)-4
        tb=change(tb,'reg tracking=0;',f"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk)if(tracking && core.rom_cpu_sample)begin
   if(ca=={vector})vec_lo<=1;
   if(ca=={vector+1} && vec_lo)vec_hi<=1;
 end""")
        return tb[:tb.index(' $readmemh("slot.hex",checkpoint);')]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(360000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    dest=root/'cold'
    shutil.copytree(root/TREE,dest/TREE,dirs_exist_ok=True)
    mm.run(key,OUT=dest,GAMES={key:(TREE,crc)},CARTS={TREE:CARTS[name]},seed=lambda _:bytes(21264),
           rom=rom,buttons=0,adapt=adapt,record_trace=True,boot_only=True)
    shutil.copyfile(dest/(key+'-vsim.log'),root/('cold-'+key+'-vsim.log'))
    print('PASS cold',key,flush=True)

def tests(root,key):
    if key=='begin':begin(root)
    elif key=='guards':
        for case in (*mm.GUARDS,'overflow'):
            src=M.parent/(case+'-pins.txt')
            shutil.copyfile(src,root/src.name)
            mm.replay(root,case)
    elif key=='cold':
        for k in GAMES:cold(root,k)
    elif key.startswith('cold-'):cold(root,key[5:])
    elif key=='fixed':fixed(root)
    elif key=='epoch':epoch(root)
    elif key=='memory':memory(root)
    elif key=='attract':attract(root)
    elif key in mm.CARTS:io(root,key)
    else:play(root,key)

if __name__=='__main__':
    root=OUT/sys.argv[1]
    failed=[]
    with patch.object(mm,'TREE',TREE):
        for key in sys.argv[2:] or ['begin','attract','fixed','memory','epoch',*mm.CARTS,'cold','guards',*CASES]:
            print('RUN',key,flush=True)
            try:tests(root,key)
            except Exception:
                traceback.print_exc()
                failed.append(key)
            else:print('OK',key,flush=True)
    if failed:raise SystemExit(str(failed))
