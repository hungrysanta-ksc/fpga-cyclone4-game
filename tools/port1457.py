# SPDX-License-Identifier: MIT
"""Exercise 1456 MXR checkpoint SPI with the production VHDL state machine."""
import json,struct,subprocess,tempfile
from pathlib import Path
from replay_cart1088 import BIN,TESTS
from megami1456 import OUT as source,slot

BOARD=source/'mx195u'
OUT=source.parents[1]/'nes-window1457/port'
OUT.mkdir(parents=True,exist_ok=True)

def test():
    base=(TESTS/'ff3_spi_tb.sv').read_text().split(' task automatic issue(')[0]
    base=base.replace('BOOT=0, LINK=0','BOOT=1, LINK=1').replace('2657','2145')
    base=base.replace('always #5 clk','always #23.280 clk').replace('ss=0;#100;','ss=0;#2000;')
    base=base.replace('#60;sck=1;#45;','#190.476;sck=1;#0.001;').replace('#15;sck=0;','#190.475;sck=0;')
    base=base.replace('#65;ss=1;#100;','#2000;ss=1;#4000;')
    base=base.replace('if(ram_wdata!==ram_data)','if(ram_wdata!==image[65+ram_writes/8][8*(ram_writes%8)+:8])')
    base+=Path(__file__).with_suffix('.sv').read_text()
    (OUT/'tb.sv').write_text(base)
    with tempfile.TemporaryDirectory(prefix='dds1457-') as folder:
        w=Path(folder)
        (w/'game.hex').write_text(''.join(f'{word:016x}\n' for word, in struct.iter_unpack('<Q',slot)))
        def tool(name,*args):
            out=OUT/(name+'.log')
            with out.open('wb') as log:
                subprocess.run([BIN/(name+'.exe'),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT,timeout=300,check=True)
            text=out.read_text(errors='replace')
            assert '** Fatal' not in text and '** Error' not in text,text[-600:]
            return text
        tool('vlib','work')
        tool('vcom','-2008',BOARD/'rtl/bus_savestates.vhd',BOARD/'rtl/savestates.vhd')
        tool('vlog','-sv',BOARD/'nes_checkpoint_spi.sv',BOARD/'nes_run_observer134.sv',OUT/'tb.sv')
        text=tool('vsim','-c','ff3_spi_tb','-do','onerror {quit -code 1}; run -all; quit -f')
        results=[s[2:] for s in text.splitlines() if s.startswith('# PASS ')]
        assert results
        (OUT/'summary.json').write_text(json.dumps(results,indent=2))
        print(*results,sep='\n')

if __name__=='__main__':test()
