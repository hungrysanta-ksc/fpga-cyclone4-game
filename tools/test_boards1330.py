# SPDX-License-Identifier: MIT
"""Capture the first full raster after reset without importing an NMI state."""
import shutil
import sys
from prepare_boards1330 import CORE,OUT,TREE
from play_boards1329 import GAMES,CARTS,rom
from test_boards1311 import change
from test_cart1102 import run
import loader_cart1102 as spi


def cold(root,key):
    name,crc=GAMES[key]
    cfg=f".s1_small(1'b{int(name=='ser32')}),"
    def adapt(tb):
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
    run(key,OUT=root,GAMES={key:(TREE,crc)},CARTS={TREE:CARTS[name]},seed=lambda _:bytes(21264),
        rom=rom,adapt=adapt,record_trace=True,pins_only=True,buttons=0)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    # A disabled display can occupy all 224 rows during startup.
    tb=change(tb,'|| !normal ||','|| normal+blanks+raw!=224 ||')
    spi.run('replay-1330-'+key,root/TREE,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))
    print('PASS cold',key,flush=True)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    if not (root/TREE).exists():shutil.copytree(CORE/TREE,root/TREE)
    for f in (CORE/TREE).rglob('*'):
        if f.is_file():assert f.read_bytes()==(root/TREE/f.relative_to(CORE/TREE)).read_bytes()
    for k in sys.argv[2:] or GAMES:cold(root,k)
