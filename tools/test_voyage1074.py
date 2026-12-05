"""Replay serialized first-capture blocks from the two board RTLs on the linked ARM."""
import binascii
import json
import re
import subprocess
import tempfile
from pathlib import Path
from check_ff3_sd1043 import Machine, fat16
from prepare_voyage1074 import BASE, OUT
from prepare_voyage1073 import ROOT

BIN = Path('C:/altera_standard/25.1std/questa_fse/win64')


def capture(board):
    with tempfile.TemporaryDirectory(prefix='voyage-wire-') as folder:
        work = Path(folder)
        joint = (board / 'nes_live_joint.sv').read_text()
        constants = ['fine_receipt','clean_pages','chr_unchanged']
        lines = [re.search(r'assign '+name+r'=[^;]+;',joint)[0] for name in constants]
        for name in constants:
            assert f'.{name}({name})' in joint
        (work/'receipt.svh').write_text('wire fine_receipt,chr_unchanged; wire [7:0] clean_pages;\n'+'\n'.join(lines))
        def call(name, *args):
            run = subprocess.run([BIN/(name+'.exe'), *args], cwd=work, capture_output=True, timeout=150)
            log = (run.stdout+run.stderr).decode(errors='replace')
            if run.returncode or '** Fatal' in log or '** Error' in log:
                raise RuntimeError(log[-3500:])
            return log
        call('vlib','work')
        call('vlog','-sv',*(board/(n+'.sv') for n in (
            'nes_geometry_sender653','nes_input_times1035','nes_native_spi165','nes_native_export203')),
            ROOT/'tests/nes-functional/voyage_first_packet1074.sv')
        log = call('vsim','-c','-voptargs=+acc','work.voyage_first_packet1074','-do','run -all; quit -f')
        assert 'PASS through END' in log
        packets = []
        for token, wire in re.findall(r'^# D1 (\d+) ([0-9a-f]+)',log,re.M):
            data = bytes.fromhex(wire)
            assert int(token)==len(packets)
            assert binascii.crc_hqx(data[:-2],65535)==int.from_bytes(data[-2:],'big')
            packets.append(data[:-2])
        assert packets and packets[0][:4]==bytes.fromhex('e0000007')
        assert bytes.fromhex('e0010007') in packets[-1]
        return packets


def replay(src, packets):
    machine = Machine(src, fat16())
    machine.u.mem_write(machine.sym['nes_board_id'],b'\x8c')
    # Simulated caller memory, outside the firmware stack and globals.
    receiver, payload = 0x20010000, 0x20014000
    machine.u.mem_map(receiver, 0x5000)
    machine.call('nes_native165_reset',receiver)
    for token,data in enumerate(packets):
        machine.u.mem_write(payload,data)
        if not machine.call('nes_native165_packet',receiver,token,payload,len(data)):
            return token
    return len(packets)


def main():
    old, new = (capture(root/'board') for root in (BASE,OUT))
    assert len(old)==len(new)
    assert old[0][:10]==new[0][:10] and old[0][10:12]==b'\x0f\xf8'
    assert new[0][10:12]==b'\0\0' and old[0][12:]==new[0][12:] and old[1:]==new[1:]
    results = {}
    for tag,src in [('1073-debug',BASE/'debug/link/src'),('1074-debug',OUT/'debug/link/src'),
                    ('1074-release',OUT/'release/link/src')]:
        assert replay(src,old)==0 and replay(src,new)==len(new)
        bad = bytearray(new[0])
        bad[8] ^= 0x10   # row count changes from 224
        assert replay(src,[bytes(bad)])==0
        results[tag] = dict(rejected_old_token=0, accepted_new_packets=len(new), invalid_rows_rejected=True)
    result = dict(headers=[p[0][:12].hex() for p in (old,new)], blocks=[len(p) for p in new], arm=results)
    (OUT/'capture.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))


if __name__=='__main__':
    main()
