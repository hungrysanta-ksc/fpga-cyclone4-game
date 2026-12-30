# SPDX-License-Identifier: MIT
"""Replay DQ4 K1.2 slot 2A with the unchanged 1431 M5U and collect consecutive frames."""
from pathlib import Path
import shutil
from zlib import crc32

import test_boards1338 as games
from prepare_fps1431 import OUT as PRIOR, TREE, RTL
from slots_fps1431 import verify_bank, ROM_NAME, ROM_CRC

OUT=PRIOR.parent/'nes-window1432'
ROOT=OUT/'north'
SAVE=Path.home()/'Downloads/9ac62bb9-100000-2a-Dragon Que (1).nsv'
COUNT=10


def capture():
    raw=SAVE.read_bytes()
    assert verify_bank('2a',raw)==dict(generation=13,payload_bytes=22280,payload_crc32='a442e834')
    rom=Path.home()/'Downloads/test'/ROM_NAME
    assert crc32(rom.read_bytes())==ROM_CRC
    pc=int.from_bytes(raw[44:46],'little')
    bank=rom.read_bytes()[-8192:]
    assert pc==0xff7b and bank[pc-0xe002:pc-0xdfff]==bytes.fromhex('e6 12 cd')
    shutil.copytree(RTL/TREE,ROOT/TREE)
    def adapt(tb):
        for unit in ('nes_probe core(', 'nes_rom_early service('):
            tb=games.change(tb,unit,unit+".mu_small(1'b0),")
        tb=games.change(tb,"reg tracking=0;","")
        tb=games.change(tb," wire [7:0] buttons=8'h10;", """ reg tracking=0;
 integer nf1432=0;
 wire [7:0] buttons=nf1432<4 ? 8'h10 : 8'h80;
 integer out1432;
 initial out1432=$fopen("writes.txt","w");
 always @(posedge clk) if(tracking && pw && pa[21:13]==9'h100)
   $fdisplay(out1432,"%d %h %h %h",nf1432,core.scanline,pa[12:0],pd);""")
        tb=games.change(tb,'recording=0;complete=1;$fclose(pins_fd);',f"""recording=0; delayed_ce=0; nf1432=nf1432+1;
       $display("FRAME %0d",nf1432); $fflush();
       if(nf1432=={COUNT})begin complete=1;$fclose(pins_fd);$fclose(out1432);end""")
        tb=games.change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
        return tb.replace('repeat(5200000)','repeat(8000000)')
    games.run('dqk',OUT=ROOT,GAMES={'dqk':(TREE,ROM_CRC)},CARTS={TREE:games.CARTS['m5']},
              seed=lambda _:raw[36:],rom=lambda _:rom,buttons=0x10,adapt=adapt,
              record_trace=True,pins_only=True,extra_output='writes.txt')


def replay():
    n=0
    rows=[]
    for line in (ROOT/'dqk-pins.txt').read_bytes().splitlines(keepends=True):
        rows.append(line)
        if line.split()[2]==b'0ea':
            assert len(rows)==77151 and rows[0].split()[2:4]==[b'007',b'101']
            key=f'imur{n:02d}'
            (ROOT/(key+'-pins.txt')).write_bytes(b''.join(rows))
            games.replay(key,ROOT/TREE,ROOT)
            print('PASS',key,flush=True)
            rows=[]
            n+=1
    assert not rows and n==COUNT


if __name__=='__main__':
    capture()
    replay()
