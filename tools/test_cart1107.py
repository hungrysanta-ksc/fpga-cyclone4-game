"""Replay the in-game HKROM state on a freshly booted console and checkpoint over SPI."""
from prepare_cart1107 import OUT,CARTS,GAMES,ARGS
from test_cart1102 import seed
from test_cart1105 import test
from functools import partial
import loader_cart1102 as spi
import sys

scene=partial(seed,OUT=OUT)

def registers(*,OUT=OUT):
    board=OUT/'hkrom'
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().split("write_reg('ha001,'h80);")[0]
    tb=tb.replace('@P@','18').replace('@C@','18').replace(' cart_top dut(','''
 bit load;
 bit [12:0] lane;
 bit [63:0] saved;
 wire [63:0] dout;
 wire [7:0] pd;
 wire drive;
 cart_top dut(.prg_dout(pd),.prg_bus_write(drive),.Savestate_MAPRAMAddr(lane),
 .SaveStateBus_Dout(dout),''')
    for pin,old,new in [('load',"1'b0",'load'),('wren',"1'b0",'load'),('Adr',"10'd0","10'd32"),('Din',"64'd0",'saved')]:
        anchor=f'.SaveStateBus_{pin}({old})'
        assert tb.count(anchor)==1
        tb=tb.replace(anchor,f'.SaveStateBus_{pin}({new})')
    units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
    units+=(board/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-hkrom',board,'cart1105_tb',units+tb+(spi.TESTS/'mmc61107.svh').read_text(),'',OUT=OUT)

def display():
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run('replay-1107-star',OUT/'hkrom','replay1106',tb,
        'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
        OUT=OUT,pins=OUT/'star-pins.txt')

if __name__=='__main__':
    for key in sys.argv[1:] or ['registers','loaders','star','display']:
        if key=='display':display()
        elif key=='registers':registers()
        elif key=='capture':
            from play_cart1102 import capture
            capture('star',2300,OUT=OUT,rom=ARGS['rom'])
        else:test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
