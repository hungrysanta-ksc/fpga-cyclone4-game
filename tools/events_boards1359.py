# SPDX-License-Identifier: MIT
"""Compare eight-frame bus samples from the two event battles and the idle opening."""
from pathlib import Path
import subprocess,tempfile
from prepare_boards1359 import OUT,REPO,TREE,E
from play_boards1359 import rom
from probe_surom1085 import run_script
from replay_cart1088 import BIN

EVENTS={'knight2':1500,'knight3':4140,'danpei2':540}
REF=OUT/'events'


def capture():
    REF.mkdir(exist_ok=True)
    for key,f in EVENTS.items():
        run_script(key,rom(key),'exrom1097_pins',REF,START=f,PRESS=str(key!='danpei2').lower())
        data=rom(key).read_bytes()[-1048576:]
        (REF/(key+'.hex')).write_text(data.hex(' '),encoding='ascii')
        print('captured',key,flush=True)


def replay(root):
    tb=(REPO/'tests/nes-functional/exrom1086_tb.sv').read_text()
    tb=tb.replace('cart_top dut(',"cart_top dut(.prg_mask(21'hfffff),.chr_mask(20'hfffff),.chr_write(1'b0),")
    for name,board in [('old',E),('new',root/TREE)]:
        with tempfile.TemporaryDirectory() as d:
            w=Path(d)
            (w/'tb.sv').write_text(tb)
            (w/'imports.sv').write_text('import regs_savestates::*;')
            def launch(log,cmd,*args):
                f=root/f'event-{name}-{log}.log'
                with f.open('wb') as out:
                    proc=subprocess.run([BIN/(cmd+'.exe'),*args],cwd=w,stdout=out,stderr=subprocess.STDOUT,timeout=200)
                data=f.read_text(errors='replace')
                assert not proc.returncode and '** Fatal' not in data and '** Error' not in data,data[-600:]
                return data
            launch('vlib','vlib','work')
            launch('vlog','vlog','-mfcu','-sv','+define+OBSERVE1093','+define+BATTLE1097',
                   board/'rtl/regs_savestates.sv','imports.sv',board/'cart_nrom.sv',board/'nes_exrom_voyage1073.sv','tb.sv')
            for key in EVENTS:
                for src,dst in [('trace','trace.txt'),('hex','chr.hex')]:
                    (w/dst).write_bytes((REF/(key+'.'+src)).read_bytes())
                data=launch(key,'vsim','-c','exrom1086_tb','+trace=trace.txt','+rom',
                            '-do','onerror {quit -code 1}; run -all; quit -f')
                assert '# PASS MMC5 IRQ and pins' in data
                pins=(w/'pins.txt').read_bytes()
                assert pins
                (root/f'event-{name}-{key}.pins').write_bytes(pins)
                if name=='new':assert pins==(root/f'event-old-{key}.pins').read_bytes()
                print('PASS event',name,key,flush=True)


if __name__=='__main__':capture()
