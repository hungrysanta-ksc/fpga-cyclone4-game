# SPDX-License-Identifier: MIT
"""Replay the shared collector and the core on the five valid configurations."""
import sys,shutil
from prepare_boards1322 import TREE,OUT,PRIOR,V,PROBES
import test_boards1312 as vert
import test_boards1320 as hor
from test_boards1311 import change
from test_cart1102 import seed,run
import loader_cart1102 as spi

GAMES=vert.GAMES|hor.GAMES
CARTS=vert.CARTS|hor.CARTS
GUARDS=('sprite','clip','left','early','mask','edge')


def game(key):
    if key.startswith('boss') or key=='overflow':return 'joe'
    if key.startswith('f') or key in GUARDS:return 'dec'
    return key.split('-')[0]


def rom(key):
    k=game(key)
    return (vert if k in vert.GAMES else hor).rom(k)


def replay(root,key):
    name=GAMES[game(key)][0]
    v=int(name in vert.CARTS)
    s=int(CARTS[name][1]==17)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    if key=='overflow':
        tb=change(tb,'if(0 && display_mask[3])',
                  "if(scanline==60 && dot==80)display_mask=8'h18; if(0 && display_mask[3])")
    tb=change(tb,'logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=change(tb,'#(.TILE_QUERY(0)) dut(',f"#(.TILE_QUERY(0)) dut(.vertical(1'b{v}),.m4_small(1'b{s}),")
    spi.run('replay-1322-'+key,root/TREE,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))


def play(root,key,full):
    k=game(key)
    name,crc=GAMES[k]
    v=int(name in vert.CARTS)
    s=int(CARTS[name][1]==17)
    def adapt(tb):
        tb=change(tb,'initial begin repeat(5200000)',"""initial begin
   repeat(120000)@(posedge clk);
   $display("BOOT init=%b paused=%b sleep=%b idle=%b req=%b loaded=%d line=%d dot=%d ca=%h pa=%h cpu_valid=%b service=%b arb=%b",init_done,paused,sleeping,rom_idle,request,loads,line_no,dot,ca,pa,cpu_valid,service_fault,arb_fault);
   $fflush();
 end
 always @(posedge clk) if (!core_reset && !boot_hold && (service_fault || arb_fault))
    $fatal(1,"boot ROM fault code=%h line=%d dot=%d cpu=%h ppu=%h",code,line_no,dot,ca,pa);
 initial begin repeat(5200000)""")
        tb=change(tb,'nes_probe core(',f"nes_probe core(.vertical(1'b{v}),.mt_small(1'b{int(name=='txs')}),.m4_small(1'b{s}),")
        tb=change(tb,'nes_rom_early service(',f"nes_rom_early service(.m4_small(1'b{s}),")
        return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    def state(key):
        if key.startswith('boss'):
            data=seed('f'+key[4:],OUT=PRIOR)
            data[20]&=~8
            return data
        if key=='f310':
            data=seed(key,OUT=V.parent.parent)
            data[20]&=~8
            return data
        return (vert if v else hor).scene(key)
    chips={TREE:CARTS[name]}
    run(key,OUT=root,GAMES={key:(TREE,crc)},CARTS=chips,rom=rom,seed=state,adapt=adapt,
        buttons=128 if key.startswith(('boss','f')) else None,record_trace=True,pins_only=not full)
    replay(root,key)
    if full:
        spi.checkpoint(OUT=root,CARTS=chips,cart_name=TREE,scene=key)
        for p in root.glob('checkpoint-*.log'):
            shutil.copyfile(p,root/(key+'-'+p.name))


def main():
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key=='reference':
            # The old f310 capture used neutral input after this NMI.
            # Hold Right on both cores when comparing the new state bytes.
            from test_boards1313 import replay as original
            before=root/'reference'
            shutil.copytree(V,before/'m4v')
            original(before,'f310',OUT=V.parent.parent,gameplay='f310',edition=1316,buttons=128)
        elif key=='overflow':
            shutil.copyfile(OUT/'trial01/boss460-pins.txt',root/'overflow-pins.txt')
            replay(root,key)
        elif key.startswith('v:'):
            k=key[2:]
            shutil.copyfile(V.parent/(k+'-pins.txt'),root/(k+'-pins.txt'))
            replay(root,k)
        elif key in CARTS:hor.io(root,key,TREE=TREE,CARTS=CARTS,unified=True)
        else:play(root,key.removeprefix('full:'),key.startswith('full:'))
        print('PASS',key,flush=True)


if __name__=='__main__':main()
