# SPDX-License-Identifier: MIT
"""Load the Korean slot, save PPU fetch pins and inspect physical CHR updates."""
from unittest.mock import patch
import shutil,sys
import jbr1451_test as game
import jbr1451_display as display
from town1452 import slot, JBR
from town1453 import OUT, START, LENGTH

def record(root):
    shutil.copytree(JBR/'trial07/jbk',root/'jbk',dirs_exist_ok=True)
    state=(OUT/f'ref/jbk{START}/checkpoint.bin').read_bytes()
    assert state[1800:263944]==slot()[1800:263944]
    run=game.run
    class PinsDone(Exception):pass
    def pinrun(*args,**kwargs):
        prepare=kwargs['adapt']
        def adapt(tb):
            tb=prepare(tb)
            tb=tb.replace('integer pins_fd, pin_cycles=0;',"""integer pins_fd, pin_cycles=0;
integer town_n=0,changes=0;
always @(posedge clk) if(tracking && ce && pw && pa[21:18]==4'h8)begin
  $display("CHRWRITE %0d %h %h %h",town_n,line_no,pa[17:0],pd);
  changes++;
end""")
            tb=tb.replace('recording=0;complete=1;$fclose(pins_fd);',"""recording=0;town_n=town_n+1;
       delayed_ce=0;
       $display("TOWN %0d writes=%0d",town_n,changes);$fflush();
       if(town_n==@LENGTH@)begin complete=1;$fclose(pins_fd);end""".replace("@LENGTH@",str(LENGTH)))
            tb=tb.replace('   delayed_ce=core.tap_ce;','   delayed_ce=recording && core.tap_ce;')
            (root/'sim/town.sv').write_text(tb)
            return tb
        kwargs.update(pins_only=True,buttons=16,adapt=adapt)
        run(*args,**kwargs)
        raise PinsDone
    with patch.multiple(game,run=pinrun,snapshot=lambda:state):
        try:game.play(root,'jbk')
        except PinsDone:pass
    pins=(root/'sim/jbk-pins.txt').read_bytes().splitlines(keepends=True)
    indices=[0]+[i+1 for i,line in enumerate(pins) if int(line.split()[2],16)==234]
    assert len(indices)==LENGTH+1 and indices[-1]==len(pins),indices
    for n,(a,b) in enumerate(zip(indices,indices[1:])):
        folder=OUT/f'frame{n}'
        folder.mkdir(exist_ok=True)
        (folder/'jbk-pins.txt').write_bytes(b''.join(pins[a:b]))
        print('FRAME',n,b-a,flush=True)

def replay(n):
    root=OUT/f'frame{n}'
    if not (root/'jbk').exists():shutil.copytree(JBR/'trial07/jbk',root/'jbk')
    with patch.multiple(display,ROOT=root,SLOT=root):
        display.display()

if __name__=='__main__':
    if not (OUT/f'frame{LENGTH-1}/jbk-pins.txt').exists():record(OUT/'rtl')
    for n in map(int,sys.argv[1:] or range(LENGTH)):replay(n)
