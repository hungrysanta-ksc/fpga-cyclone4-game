# SPDX-License-Identifier: MIT
"""Exercise mapper 191 with the real READ16 path and a separate fault injection."""
from pathlib import Path
from spi_fps1463 import OUT,boards
from loader_cart1102 import run

b=boards()['191']
core=(b/'rtl/nes.v').read_text()
boot=(b/'nes_rom_boot.sv').read_text()
gate=core[core.index('wire sprite_wait;'):core.index('assign refresh    = corepause_active')]
hold=core[core.index('module nes_sprite_wait1069'):]
layout=boot[boot.index('function automatic [21:0] layout'):boot.index('wire [21:0] response_pins')]
test=Path(__file__).with_suffix('.sv').read_text().replace('@GATE@',gate).replace('@LAYOUT@',layout)
log=run('mother-physical',b,'mother_tb',test+hold,'nes_rom_physical nes_native_arbiter165 nes_rom_service',OUT=OUT)
print(next(l for l in log.splitlines() if '# PASS ' in l),flush=True)
test=Path(__file__).with_name('test_cart1459.sv').read_text()
test=test[:test.index(' reg ce=0')]+''' integer i;
'''+test[test.index(' initial begin\n  exercise'):test.index('  check_bank(16')]+'''
  $display("PASS 1458 context, 1..16, late, wrong tag, RAM and reset");
  $finish;
 end
endmodule
'''
log=run('mother-fault',b,'test1459',test.replace('@GATE@',gate)+hold,'nes_rom_service',OUT=OUT)
print(next(l for l in log.splitlines() if '# PASS ' in l),flush=True)
