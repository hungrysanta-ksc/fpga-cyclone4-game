"""Mapper 195 CHR RAM + ROM checkpoint and native display."""
from prepare_cart1117 import *
from test_cart1102 import seed,run
import loader_cart1102 as spi
import sys

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    del state[4880:8976]
    state[4:8]=(4292).to_bytes(4,'little')
    return state

def display(key):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),")
    spi.run('replay-1117-'+key,OUT/GAMES[key][0],'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))

def gameplay(key):
    run(key,seed=scene,**ARGS)
    spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name=GAMES[key][0],scene=key,words=2146)
    for tool in ('vlib','vlog','vsim'):
        (OUT/('checkpoint-'+tool+'.log')).replace(OUT/(key+'-checkpoint-'+tool+'.log'))
    display(key)


def mixed(board='mx195',peer=None):
    b=OUT/board
    units='nes_tile205 nes_chr_snapshot nes_native_arbiter165 nes_source_tile192'
    for n in units.split():
        assert (b/(n+'.sv')).read_bytes()==((peer or OUT/'mx195s')/(n+'.sv')).read_bytes()
    for kind in ('snapshot','tile'):
        top='mixed_'+kind+'1067_tb'
        tb=(spi.TESTS/(top+'.sv')).read_text().replace('MAPPER=191','MAPPER=195')
        tb=tb.replace(" : 'h2000;"," : 'h0;")
        if kind=='tile':
            tb=tb.replace("plan_tag(14'd1)","plan_tag(14'd256)").replace('chr[24+count/2]','chr[4104+count/2]')
            tb=tb.replace('$readmemh("chr.hex",chr);',"for(int i=0;i<LEN;i++)chr[i]=8'hbd^i;")
        spi.run(kind,b,top,'`define TEST_M9K\n`define TEST_SHARED_OWNER\n'+tb,units,OUT=OUT)
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('irq',b,'mixed_irq1068_tb',units+(spi.TESTS/'mixed_irq1068_tb.sv').read_text(),'',OUT=OUT)

def extras(unified=None,peer=None):
    if unified:
        mixed(unified,peer)
    else:
        mixed()
    for n in ([unified] if unified else CARTS):
        b=OUT/n
        tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@','19').replace('@C@','18')
        tb=tb.replace("   end\n  end\n   ppu=", """    if(ca!==(i<4))$fatal(1,"CHR RAM selection %d",i);
   end
  end
   ppu=""")
        assert 'CHR RAM selection' in tb
        units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-'+n,b,'cart1105_tb',units+tb.replace('bank/preview','RAM/ROM bank/preview'),'',OUT=OUT)
        if not unified:
            spi.loader(n,OUT=OUT,CARTS=CARTS)

if __name__=='__main__':
    for key in sys.argv[1:] or [*GAMES,'extras']:
        if key=='extras':extras()
        else:gameplay(key)
