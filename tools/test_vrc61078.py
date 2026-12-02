"""Replay the real game's address trace, then exercise the complete checkpoint walker."""
import subprocess
import tempfile
from shutil import copyfile
from pathlib import Path
from probe_vrc61078 import ROOT,OUT
from check_ff3_checkpoint_rtl import BIN
from test_cart_resume1059 import run

def check():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        copyfile(OUT/'mapper.trace',d/'pins.txt')
        def execute(label,tool,args,marker=None):
            proc=subprocess.run([BIN/(tool+'.exe'),*args],cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
            (OUT/(label+'-'+tool+'.log')).write_bytes(proc.stdout)
            if proc.returncode or (marker and marker not in proc.stdout):
                raise RuntimeError(proc.stdout[-1000:])
        execute('pins','vlib',['work'])
        for label,top,files,marker in (
            ('pins','vrc6pins1078',['cart_nrom.sv'],b'PASS VRC6a 86950 writes 5760 translated addresses'),
            ('blocks','vrc6blocks1078',['nes_native_spi165.sv','nes_geometry_sender653.sv','nes_input_times1035.sv'],b'PASS 164 block shapes')):
            execute(label,'vlog',['-sv',*[OUT/'board'/f for f in files],ROOT/'tests/nes-functional'/(top+'.sv')])
            execute(label,'vsim',['-c',top,'-do','onerror {quit -code 1}; run -all; quit -f'],marker)
        copyfile(d/"literal.bin",OUT/"literal.bin")
    run(24)

if __name__=='__main__':check()
