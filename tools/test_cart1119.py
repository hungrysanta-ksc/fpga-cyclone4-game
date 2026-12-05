"""Check MMC3 A12, page extension, saved scene and high tile capture."""
from prepare_cart1119 import *
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1112 import display
import loader_cart1102 as spi
import sys,struct

def scene(key,*,OUT=OUT):
    state=seed(key,OUT=OUT)
    # Entering at the first handler opcode means T65 already consumed /NMI.
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1]
    trace,meta=raw.split(b'IRQSTATE',1)
    regs=dict(l.split('=',1) for l in meta.decode().splitlines() if l.startswith('mapper.'))
    writes=[(a,v) for _,a,v in struct.iter_unpack('<HHB',trace) if 0x4020<=a<0x6000]
    value=writes[-1][1]
    assert int(regs['mapper.chrSelection'])==value==16
    assert regs['mapper.irqEnabled']=='false' and regs['mapper.irqReload']=='false'
    state[35*8]=value&1|(value>>3)&2
    assert state[35*8]==2
    return state

def gameplay():
    test('deja',scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
    display('deja',OUT=OUT,name='m12',edition=1119)

def extras():
    spi.loader('m12',OUT=OUT,CARTS=CARTS)
    tile_and_registers()

def tile_and_registers(*,OUT=OUT):
    b=OUT/'m12'
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
    units+=(b/'cart_nrom.sv').read_text()+'\n'+(spi.TESTS/'cart1119_tb.sv').read_text()
    spi.run('registers-m12',b,'cart1119_tb',units,'nes_tile205',OUT=OUT)

if __name__=='__main__':
    for job in sys.argv[1:] or ['extras','gameplay']:
        {'extras':extras,'gameplay':gameplay}[job]()
