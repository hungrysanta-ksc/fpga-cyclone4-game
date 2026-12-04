"""Correlate the two-bank save and SH2 STOP capture with an A-button battle in Mesen."""
import argparse
import json
import os
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

from test_fire1081 import MESEN, ROM, ROOT, TESTS

OUT = ROOT.parent / 'probes/nes-fire1083'


def slot(path):
    data = path.read_bytes()
    header = struct.unpack_from('<9I', data)
    assert header[:6] == (0x5353454e, 1, zlib.crc32(ROM.read_bytes()), 0xa0000, 1, 17168)
    assert len(data) == 36 + header[5]
    assert header[7:] == (zlib.crc32(data[36:]), zlib.crc32(data[:32]))
    return header[6], data[36:]


def reference(path):
    sequence, payload = slot(path)
    OUT.mkdir(parents=True, exist_ok=True)
    init = (TESTS/'fire1082_reference.lua').read_text().split('emu.addEventCallback(function()')[0]
    # The B journal copy paused during JMP $C156 after fetching operand $56.
    # Restart that side-effect-free instruction at its known opcode in Mesen.
    # The FPGA restore path always consumes the original microstate verbatim.
    init = init.replace('assert(emu.read(pc,m.nesMemory)==bits(1,16,255))', '''
 if emu.read(pc,m.nesMemory)~=bits(1,16,255) then
  assert(bits(1,16,255)==0x4c and emu.read(pc-1,m.nesMemory)==0x4c and
         emu.read(pc,m.nesMemory)==bits(3,8,255))
  pc=pc-1
 end''')
    route = (TESTS/'fire1083_battle.lua').read_text()
    with tempfile.TemporaryDirectory(prefix='fire1083-ref-') as folder:
        work = Path(folder)
        (work/'slot.bin').write_bytes(payload)
        script = work/'replay.lua'
        script.write_text('ROOT='+json.dumps(work.as_posix())+'\n'+init+route)
        with (OUT/'mesen.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',script,ROM,'--timeout=160','--doNotSaveSettings',
                            '--enableStdout','--nes.autoConfigureInput=false','--nes.port1.type=NesController',
                            '--debug.scriptWindow.allowIoOsAccess=true','--preferences.overrideSaveDataFolder=true',
                            '--preferences.saveDataFolder='+folder], cwd=work,
                           env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                           stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,
                           timeout=185,check=True)
        trace=(work/'battle.tsv').read_bytes()
        assert trace.rstrip().endswith(b'END'), trace[-150:]
        (OUT/'battle.tsv').write_bytes(trace)
        (OUT/'battle-map.tsv').write_bytes((work/'battle-map.tsv').read_bytes())
        for pic in work.glob('battle-*.ppm'):
            (OUT/pic.name).write_bytes(pic.read_bytes())
    print('replayed slot sequence',sequence)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('slot',type=Path)
    reference(parser.parse_args().slot)
