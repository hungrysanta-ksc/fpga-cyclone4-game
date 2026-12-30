# SPDX-License-Identifier: MIT
"""Run under the authorized temporary FLOAT wrapper only."""
import runpy,sys,traceback
from unittest.mock import patch
from pathlib import Path
from prepare_cart1445 import OUT,GAMES,rom
import loader_cart1102 as spi
CARTS={'gim':(0xc5,18,17,0),'jbr':(0xc6,19,18,0),'lag':(0xc7,19,13,0)}
def folder(k):
    return {'gim':OUT/'gim/extended','jbr':OUT/'jbr','lag':OUT/'lag/live'}[k]

def display(k,flash=False):
    root=folder(k)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    if 'input wire snapshot_conflict' in (root/k/'nes_native_frame201.sv').read_text():
        tb=tb.replace('.rom_fault(', ".snapshot_conflict(1'b0),.rom_fault(")
    if flash:
        assert k=='lag' and tb.count('ppu_ce=1;tick()')==1
        tb=tb.replace('ppu_ce=1;tick()', 'emphasis=scanline[2:0];display_mask[7:5]=emphasis;ppu_ce=1;tick()')
    s=spi.run(f'replay-1445-{k}'+('-flash' if flash else ''),root/k,'replay1106',tb,
              'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
              OUT=root,pins=root/(k+'-pins.txt'))
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in s
    if flash:
        control=(root/f'replay-1445-{k}-vsim.log').read_text(errors='replace')
        def payload(log):
            return [line for line in log.splitlines() if line.startswith('# WORD ')]
        assert payload(s) and payload(s)==payload(control)

def epoch():
    root=folder('lag')
    tb="""module counter_test;
 reg m=0,n=0,rst=0,stop=1,reload=0;
 always #3 m=!m;
 always #11 n=!n;
 wire ready,rom,busy;
 wire [31:0] id;
 nes_source_epoch207 dut(.mu_small(1'b1),.mem_clk(m),.nes_clk(n),.reset(rst),
  .local_reset(stop),.load_begin(reload),.load_valid(1'b0),.loaded(1'b1),
  .run_enable(1'b1),.loader_fault(1'b0),.loaded_bytes(21'h80000),
  .source_ready(ready),.source_is_rom(rom),.source_writing(busy),.live_epoch(id));
 task automatic check(input [31:0] serial);
  begin
   repeat(12)@(negedge n);
   if({ready,rom,busy}!==3'b110 || id!==(serial^(serial>>1)))
     $fatal(1,"bad id %h %h",serial,id);
  end
 endtask
 initial begin
  #1 rst=1;@(negedge m);rst=0;stop=0;
  repeat(65535)begin reload=1;@(negedge m);reload=0;@(negedge m);end
  check(65535);@(negedge m);reload=1;@(negedge m);reload=0;
  if(ready!==0)$fatal(1,"stale admission");
  check(65536);stop=1;repeat(6)@(negedge n);stop=0;check(65536);
  @(negedge m);dut.serial=32'hfffffffe;
  reload=1;@(negedge m);reload=0;check(32'hffffffff);
  @(negedge m);reload=1;@(negedge m);reload=0;repeat(12)@(negedge n);
  if(dut.exhausted!==1 || ready!==0 || dut.serial!==32'hffffffff)$fatal(1,"wrapped");
  $display("PASS epoch carry, STOP, Gray publication and exhaustion");$finish;
 end
endmodule"""
    spi.run('epoch',root/'lag','counter_test',tb,'nes_domain_reset124 nes_source_epoch207',OUT=root)

def checkpoint(k):
    root=folder(k)
    words=GAMES[k][2]
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(spi.TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2658',str(words)).replace('2657',str(words-1)).replace('2659',str(words+1))
    if k=='jbr':
        # The MMC5 walker accepts one byte at a time and echoes the assembled word.
        tb=tb.replace(' nes_checkpoint_spi #',''' wire state_push;
 wire [7:0] state_byte;
 always @(posedge clk)if(state_push)stream_write<={state_byte,stream_write[63:8]};
 nes_checkpoint_spi #''')
    if k=='lag':
        tb=tb.replace('wire [12:0] bat_addr','wire [14:0] bat_addr')
    result=spi.run('checkpoint',root/k,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',
                   OUT=root,scene=k,timeout=360)
    assert f'PASS cart SPI {words} words each way' in result

def loader(k):
    def adapt(tb):
        if k=='gim':return tb
        tb=tb.replace('boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
        if k=='jbr':
            tb=tb.replace('.load_begin(first),', ".load_begin(first),.short_prg(short_prg),")
            tb=tb.replace('.short_prg(short_prg),','.mz_small(short_prg),',1).replace('[19:0] count','[21:0] count').replace('[19:0] check_address','[21:0] check_address')
            tb=tb.replace("force check_response_address=20'h00008","force boot.check_pins=22'h100000").replace('release check_response_address','release boot.check_pins')
        else:
            tb=tb.replace('.load_begin(first),', ".load_begin(first),.mu_small(short_prg),")
            tb=tb.replace('[19:0] count','[20:0] count').replace('[19:0] check_address','[20:0] check_address').replace('n=532480','n=524288').replace('edge_write(prg-1);edge_write(prg);edge_write(prg+8);','')
            tb=tb.replace('addr+=n-prg','addr+=prg')
        return tb
    print(spi.loader(k,OUT=folder(k),CARTS=CARTS,adapt=adapt)[-220:])
def test(case):
    k,kind=case.split('-')
    if kind in ('audio','mapper'):
        name=('mapper_' if kind=='mapper' else 'check_' if k=='gim' else 'test_')+k+'1445.py'
        with patch.object(sys,'argv',[name,{'gim':'extended','jbr':'pulse','lag':'fm'}[k]]):
            return runpy.run_path(str(Path(__file__).with_name(name)),run_name='__main__')
    if k=='lag':
        from prepare_lag1445 import simulation
        simulation()
    if kind in ('display','flash'):return display(k,kind=='flash')
    if case=='lag-epoch':return epoch()
    if kind=='slot':return checkpoint(k)
    if kind=='loader':return loader(k)
    from scene_cart1445 import scene
    return scene(k,kind)
if __name__=='__main__':
    failures=[]
    for case in sys.argv[1:]:
        print('BEGIN',case,flush=True)
        try:
            test(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            failures.append(case)
    if failures:raise SystemExit(str(failures))
