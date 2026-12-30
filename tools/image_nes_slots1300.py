# SPDX-License-Identifier: MIT
"""Use the final ARM FatFS sources to check the Quartus programming stream."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import subprocess
import sys

from build_nes_verify1183 import QUARTUS
from stage_nes_slots1300 import LINK, ROOT
from nes_cf68_pair_preflight import encode, decode
from nes_delta231 import sha


def check(folder):
    prog = Path(__file__).with_name('test_nes_nrom423_programmer.py')
    a, b = (LINK/m/'link/src' for m in ('release', 'debug'))
    marker = 'struct nes_diag_input {FIL file;'
    assert (a/'fpga.c').read_text().split(marker)[1] == (b/'fpga.c').read_text().split(marker)[1]
    for name in ('ccsbcs.c','rle.h','nes_diag_runtime.h'):
        assert sha(a/name) == sha(b/name)
    # 423 expects historical host04 header copies. Use this edition's
    # two independent link trees and retain its FatFS source comparisons.
    src = prog.read_text()
    layout = src[src.index('prod=BASE/'):src.index('for f in host.glob')]
    src = src.replace(layout, f"""prod=Path({str(a)!r})
host=Path({str(b)!r})
image=Path({str(folder/'nes-m4b.bi3')!r})
raw=Path({str(folder/'board.rbf')!r})
""")
    # The host has no MCU or UART. Supply only the declarations FatFS uses.
    src = src.replace("for f in host.glob('*.h'):shutil.copyfile(f,d/f.name)",
                      "(d/'config.h').write_text('')\n(d/'uart.h').write_text('#include <stdio.h>')")
    # MinGW can lose a non-ASCII include directory. Stage the local
    # integer types in the same checked fixture as the other FatFS headers.
    src = src.replace("'ffconf.h','diskio.h'", "'ffconf.h','diskio.h','integer.h'")
    sys.argv = [str(prog),'--out',str(folder/'programmer')]
    exec(compile(src,str(prog),'exec'),{'__name__':'__main__','__file__':str(prog)})


def main():
    with TemporaryDirectory(prefix='nes1300-') as tmp:
        work = Path(tmp)
        shutil.copyfile(ROOT/'fit01/output_files/board.sof',work/'board.sof')
        with (work/'cpf.log').open('wb') as log:
            subprocess.run([QUARTUS/'quartus_cpf.exe','-c','board.sof','board.rbf'],
                           cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
        raw = (work/'board.rbf').read_bytes()
        blob = encode(raw)
        assert decode(blob) == raw
        (work/'nes-m4b.bi3').write_bytes(blob)
        check(work)
        info = json.loads((work/'programmer/result.json').read_bytes())
        assert info['passed'] and info['image_sha256']==sha(work/'nes-m4b.bi3')
        assert info['rbf_sha256']==sha(work/'board.rbf')
        dst = ROOT/'image'
        dst.mkdir()
        for name in ('cpf.log','board.rbf','board.sof','nes-m4b.bi3','programmer/result.json','programmer/test.log'):
            shutil.copyfile(work/name,dst/Path(name).name)


if __name__=='__main__':
    main()
