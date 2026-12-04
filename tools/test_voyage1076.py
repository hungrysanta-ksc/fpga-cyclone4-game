"""Reproduce the recorded dot-256 fault context with the routed RTL modules."""
import sys
import re
import subprocess
import tempfile
from pathlib import Path
from check_ff3_checkpoint_rtl import BIN
from prepare_voyage1073 import ROOT,replace
from prepare_voyage1076 import FITTED,OUT

def test(candidate=OUT):
    t=ROOT/'tests/nes-functional'
    trace=FITTED.parent/'nes-exrom1072/voyage.trace'
    for root in (FITTED,candidate):
        board=root/'board'
        ppu=(board/'rtl/ppu.sv').read_text()
        nes=(board/'rtl/nes.v').read_text()
        expr=re.search(r'\.sprite_window\(([^)]+)\)',nes)[1]
        wiring=re.search(r'assign sprite_load_en = [^;]+;',ppu)[0]
        if root==candidate:
            assert '.mapper_sprite_fetch(mapper_sprite_fetch)' in nes and expr=='mapper_sprite_fetch'
            wiring+=re.search(r'assign mapper_sprite_fetch = [^;]+;',ppu)[0]
        bench=(t/'voyage_pins1073.sv').read_text()
        bench=replace(bench,' .sprite_window(sprite)',f' .sprite_window(window_test ? ({expr}) : sprite)')
        add=(t/'voyage_window1076.svh').read_text().replace('@WINDOW_WIRING@',wiring)
        bench='`timescale 1ns/1ps\n'+replace(bench,' cart_top dut(',add+'\n cart_top dut(')
        bench=replace(bench,'$display("PASS','window_check();$display("PASS')
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            (work/'tb.sv').write_text(bench)
            (work/'imports.sv').write_text('import regs_savestates::*;')
            def call(tool,*args):
                p=subprocess.run([BIN/(tool+'.exe'),*args],cwd=work,capture_output=True,timeout=180)
                s=(p.stdout+p.stderr).decode(errors='replace')
                if p.returncode or '** Error' in s or '** Fatal' in s:raise RuntimeError(s[-2200:])
                return s
            call('vlib','work')
            call('vlog','-mfcu','-sv',board/'rtl/regs_savestates.sv','imports.sv',board/'nes_exrom_voyage1073.sv',
                 board/'cart_nrom.sv',board/'nes_rom_service.sv',board/'nes_rom_physical.sv','tb.sv')
            for phase in (0,1):
                log=call('vsim','-c','voyage_pins1073','+trace='+str(trace),
                         *(['+old'] if root==FITTED else []),*(['+offset'] if phase else []),
                         '-do','run -all; quit -f')
                assert '# PASS' in log and '# WINDOW' in log
                (candidate/f'window-{root.name}-{phase}.log').write_text(log,encoding='utf-8')

if __name__=='__main__':
    if sys.argv[1:]==['--physical']:
        from test_voyage1073 import simulate
        simulate(OUT/'board',OUT/'boot',32768)
    else:
        test()
