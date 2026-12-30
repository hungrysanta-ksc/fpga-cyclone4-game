# SPDX-License-Identifier: MIT
"""Use the authorized FLOAT wrapper with scenes1458.ps1 and optionally
scenes1458active.ps1 to restore the original Cat Ninden pause and START.
For the unpaused HUD and latest US slot first run scenes1458cat.py and
scenes1458castle.py and scenes1458akuma.py from the Git root. Use
scenes1458castle.ps1, scenes1458akuma.ps1 and scenes1458nmi.ps1
with the same wrapper. scenes1458cat.ps1 and
scenes1458run.ps1 are negative controls for the synthetic NMI edge.
All ROM, slot, pin and screenshot files stay outside Git.
"""
from pathlib import Path
import shutil,struct,sys,zlib
from unittest.mock import patch
from test_cart1102 import run
from test_boards1311 import change
import test_boards1322 as mn
P=Path(__file__).resolve().parents[2]/'probes'
OUT=P/'nes-window1458/scenes'
D=Path.home()/'Downloads'
GAME=D/'nes2/Cat Ninden Teyandee (K).nes'

def state():
    raw=(D/'c8fd5dbf-80000-1a-Cat Ninden.nsv').read_bytes()
    assert struct.unpack('<6I',raw[:24])==(0x5353454e,1,zlib.crc32(GAME.read_bytes()),524288,1,21264)
    assert struct.unpack_from('<II',raw,28)==(zlib.crc32(raw[36:]),zlib.crc32(raw[:32]))
    return raw[36:]

def cat(active=False,checkpoint=None,follow=False,exact=False):
    assert not (active and checkpoint is not None)
    assert not follow or checkpoint is not None
    assert not exact or (checkpoint is not None and not follow)
    slot=state() if checkpoint is None else checkpoint
    OUT.mkdir(exist_ok=True,parents=True)
    shutil.copytree(P/'nes-window1430/mn4-active/fit/inputs',OUT/'mn4',dirs_exist_ok=True)
    def adapt(tb):
        tb=change(tb,'nes_probe core(',"nes_probe core(.nrom(1'b0),.vertical(1'b0),.mt_small(1'b0),.m4_small(1'b0),")
        tb=change(tb,'nes_rom_early service(',"nes_rom_early service(.nrom(1'b0),.m4_small(1'b0),")
        tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        if checkpoint is None:
            # The supplied slot was captured in the busy loop, not at NMI.
            tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','if($isunknown(resume_fetch[0]))$fatal(1,"unknown fetch");')
        if active or follow:
            press="num1458<2?8'h08:8'h00" if active else "8'h00"
            tb=change(tb,"wire [7:0] buttons=8'h00;",f"integer num1458=0;wire [7:0] buttons={press};")
            tb=change(tb,'recording=0;complete=1;$fclose(pins_fd);','''recording=0; delayed_ce=0;
       num1458=num1458+1;
       $display("CAPTURED %d",num1458);$fflush();
       if(num1458==6) begin complete=1;$fclose(pins_fd); end''')
            tb=change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
            tb=change(tb,'repeat(5200000)','repeat(10200000)')
            if follow:tb=change(tb,'if(num1458==6)', 'if(num1458==5)')
        if exact:
            tb=change(tb,"wire [7:0] buttons=8'h00;","integer num1458=0;wire [7:0] buttons=8'h00;")
        if follow or exact:
            tb=change(tb,'reg tracking=0;',"""reg tracking=0;
 always @(posedge clk)if(!core_reset && !paused && !boot_hold && core.core.cpu_ce &&
   ((core.core.cpu.ss_2_back[39:37]==0 && core.core.cpu_addr_full[15:0]==16'hfccd) ||
    (!core.core.cpu_rnw && (core.core.cpu_addr_full[15:0]>=16'hc000 ||
     core.core.cpu_addr_full[15:0]==16'h2005 || core.core.cpu_addr_full[15:0]==16'h2000))))
   $display("CATBUS %0d %0d %0d %b %h %h",num1458,core.scanline,core.cycle,
     core.core.cpu_rnw,core.core.cpu_addr_full[15:0],core.core.cpu_dout);""")
        (OUT/(key+'.sv')).write_text(tb)
        return tb
    key='catnmi' if exact else 'catrun' if follow else 'catfield' if checkpoint is not None else 'active' if active else 'cat'
    if not (OUT/(key+'-pins.txt')).exists():
        run(key,OUT=OUT,GAMES={key:('mn4',0xc8fd5dbf)},CARTS={'mn4':(0x98,18,18,0)},
            rom=lambda _:GAME,seed=lambda _:slot,adapt=adapt,buttons=0,record_trace=True,pins_only=True)
    keys=[key]
    if active or follow:
        rows=(OUT/(key+'-pins.txt')).read_bytes().splitlines(keepends=True)
        ends=[i+1 for i,l in enumerate(rows) if int(l.split()[2],16)==234]
        assert len(ends)==(5 if follow else 6) and ends[-1]==len(rows),ends
        keys=[]
        for i,(a,b) in enumerate(zip([0]+ends,ends)):
            name=f'{key}{i}'
            (OUT/(name+'-pins.txt')).write_bytes(b''.join(rows[a:b]))
            keys.append(name)
        if follow:
            assert (OUT/'catrun0-pins.txt').read_bytes()==(OUT/'catfield-pins.txt').read_bytes()
            keys=keys[1:]
    for key in keys:
        with patch.object(mn,'TREE','mn4'),patch.dict(mn.GAMES,{key:('m4lc',0xc8fd5dbf)}):
            mn.replay(OUT,key)

if __name__=='__main__':cat('--active' in sys.argv)
