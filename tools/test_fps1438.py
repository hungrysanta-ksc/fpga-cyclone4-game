# SPDX-License-Identifier: MIT
"""Replay an external CHR-RAM checkpoint, recording writes and PPU pins."""
import shutil
from pathlib import Path
from zlib import crc32
from play_cart1413 import rom,OUT as OLD
from seed_cool_cart1413 import adapt as external
from test_cart1102 import run
from test_boards1338 import change

OUT=OLD.parent/'nes-window1438'
ROOT=OUT/'capture'
SAVE=Path.home()/'Downloads/e0b5fb0c-100000-1b-Tenchi o K.nsv'
COUNT=8

def adapt(tb):
    tb=external(tb)
    tb=change(tb,"reg tracking=0;","")
    tb=change(tb," wire [7:0] buttons=8'h00;", """ reg tracking=0;
 integer nf=0;
 wire [7:0] buttons=(nf>=2 && nf<6) ? 8'h01 : 8'h00;
 integer fd38;
 initial fd38=$fopen("writes.txt","w");
 always @(posedge clk) if(tracking && pw && pa[21:16]==6'h20)
   $fdisplay(fd38,"%d %h %h %h",nf,core.scanline,pa[15:0],pd);""")
    tb=change(tb,'recording=0;complete=1;$fclose(pins_fd);',f"""recording=0; delayed_ce=0; nf=nf+1;
       $display("FRAME %0d",nf); $fflush();
       if(nf=={COUNT})begin complete=1;$fclose(pins_fd);$fclose(fd38);end""")
    tb=change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
    tb=change(tb,"pr,ppu_valid,","pr,(init_done && pa[21:16]==6'h20),")
    tb=change(tb,'sample1106={core.scanline',"sample1106={1'b0,pq,core.scanline")
    # Hardware slot was taken mid-instruction. Check the next opcode
    # fetched after the saved jump, not the synthetic NMI fixture.
    tb=change(tb,'resume_fetch[0][23:8]!==checkpoint[1][15:0]',"resume_fetch[0]!==32'h01c2b3a2")
    # The saved PC is not an NMI vector, the NMI fixture's entry
    # counter must not treat it as one.
    tb=change(tb,'bit initial_frame=1;', 'bit initial_frame=0;')
    (ROOT/'checkpoint.sv').write_text(tb)
    return tb.replace('repeat(5200000)','repeat(10000000)')

def capture():
    raw=SAVE.read_bytes()
    assert len(raw)==36+9826*8 and crc32(raw[36:])==0x102d80af
    assert raw[:4]==b'NESS' and int.from_bytes(raw[8:12],'little')==crc32(rom('ten').read_bytes())
    assert int.from_bytes(raw[16:20],'little')==1
    # $C2BD: JMP $C2B3. The slot PC points to its final operand.
    assert raw[44:46]==bytes.fromhex('bfc2')
    assert rom('ten').read_bytes()[16+0xfc2bd:16+0xfc2c0]==bytes.fromhex('4cb3c2')
    shutil.copytree(OUT/'trial/cool',ROOT/'cool',dirs_exist_ok=True)
    run('ten',OUT=ROOT,GAMES={'ten':('cool',0)},CARTS={'cool':(0xbf,20,16,1)},
        seed=lambda _:raw[36:],rom=lambda _:rom('ten'),buttons=0,adapt=adapt,
        record_trace=True,pins_only=True,extra_output='writes.txt')

if __name__=='__main__':
    capture()
