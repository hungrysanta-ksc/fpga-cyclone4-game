# SPDX-License-Identifier: MIT
"""Verify both linked ARM builds and replay the supplied MXR state on scratch disks."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart1424 as check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_PC, UC_ARM_REG_LR
import megami1456 as dds
import reload_cart1456 as prev
from prepare_cart1457 import ARM, BASE, MODES, OUT, PRIOR


class Collision(prev.Boot):
    """Replay the real failing 1456 STATUS response after two successful words."""
    def hook(self, u, pc, size, name):
        if name == 'checkpoint_exchange' and self.flags & 4 and self.count == 2:
            assert u.mem_read(u.reg_read(UC_ARM_REG_R0)+1, 1)[0] == 0
            self.flags = 0x99
        return super().hook(u, pc, size, name)


def evidence():
    from pathlib import Path
    from struct import unpack_from
    d = Path.home()/'Downloads'
    final = dict(word.split('=', 1) for word in (d/'nes-game-last-debug1456.txt').read_text().split())
    assert all(final[k] == v for k, v in dict(id='9f', crc='e2091500', err='11', rx='42',
                                             frames='0', gen='0', stop='1', rom='0').items())
    data = (d/'nes-progress-debug1456.txt').read_bytes()
    assert len(data) == 158 * 512
    marks = {}
    for index, stage in [(103,'DISPLAY_NEXT'), (104,'DISPLAY_STOPPED'), (137,'DISPLAY_NEXT'),
                         (138,'DISPLAY_STOPPED'), (140,'STOP_DONE'), (157,'MENU_PREPARED')]:
        line = data[index*512:(index+1)*512].split(b'\n')[0].decode()
        assert line.startswith(f'DEBUG1456 seq={index} stage={stage} ')
        marks[index] = int(line.split('elapsed_ms=')[1])
    assert marks[138]-marks[137] == 510
    frame = (d/'nes-frame-debug1456.bin').read_bytes()
    assert unpack_from('<8I', frame) == (0x3531425a, 1456, 235, 794, 1, 0, 1, 235)
    return dict(before_reload_frames=235, post_reload_frames=0, error=11, rx=42,
                progress_ms=marks, display_attempt_ms=510)


def check_log(m):
    # Use the previous failing record to test the linked formatter and length.
    from pathlib import Path
    record = (Path.home()/'Downloads/nes-stop-debug1456.bin').read_bytes()
    assert len(record) == 328 and record[20] == 11
    m.u.mem_write(m.sym['nes_run136'], record)
    m.u.mem_map(0xe000e000, 4096)
    buf = 0x0807ff80
    m.u.mem_write(buf, b'PREPARED_RESET_HELD\0')
    lines = []

    def capture(u, pc, size, _):
        if not lines:
            lines.append(bytes(u.mem_read(u.reg_read(UC_ARM_REG_R2), u.reg_read(UC_ARM_REG_R3))))
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    pc = m.sym['write_report893'] & ~1
    m.u.hook_add(UC_HOOK_CODE, capture, None, pc, pc)
    m.call('save_report', buf, 1)
    print('Injected report', lines, flush=True)
    assert lines and b'err=11 ' in lines[0] and lines[0].endswith(b' qs=00020099\n')


def reload():
    disk = prev.fat16()
    src = prev.Boot(BASE/'debug', disk)
    for n in [1, 0]:
        src.state[:] = prev.BODY
        src.state[-1] ^= n
        assert src.call('nes_menu_state_io', 1, 0, live=True) == 1
        assert src.call('nes_menu_state_resume') == 1
    assert disk.count(prev.SLOT) == 1
    for mode in MODES:
        m = Collision(ARM/mode, disk)
        assert not m.restore() and not m.resumes and not m.writes
        assert m.ops.count(6) == 2 and m.ops[-1] == 0
        if mode == 'debug':
            code = int.from_bytes(m.u.mem_read(m.sym['qs1457'], 4), 'little')
            print('Injected fault', f'{code:08x}', flush=True)
            assert code == 0x00020099
            check_log(m)
    with patch.object(prev, 'ARM', ARM):
        rows = [prev.run(mode) for mode in MODES]
    assert rows[0] == rows[1]
    return dict(prior_device=evidence(), injected_status='99', debug_qs='00020099', profiles=MODES, cases=rows[0])


def replay():
    prior = PRIOR/'megami'
    path = OUT/'replay'
    path.mkdir(exist_ok=True)
    for pattern in ['replay-1117-dds?-vsim.log', 'dds?-pins.txt', 'dds-writes.txt', 'e9-1455-debug-*.bin']:
        for p in prior.glob(pattern):
            shutil.copyfile(p, path/p.name)
    with patch.object(dds, 'OUT', path):
        dds.test(1457)
        result = dict(planner=dds.planner(1457), wire=dds.display(1457))
    expected = json.loads((prior/'summary.json').read_bytes())['1456']
    for k in result:
        assert json.loads(json.dumps(result[k])) == expected[k]
    return result


def controls():
    from pathlib import Path
    from zlib import crc32
    from struct import unpack_from
    from check_cart_state1059 import state
    subjects = json.loads((OUT/'targets.json').read_bytes())['boards']['mxr']
    results = {}
    for key, ident in [('d494ce84', 0x9f), ('086ae413', 0x88), ('23602799', 0xa0)]:
        entry, = [t for t in subjects if t['crc32'] == key]
        d = Path.home()/'Downloads'
        raw = (d/entry['folder']/entry['file']).read_bytes()
        assert crc32(raw) == int(key, 16) and int(entry['id'], 16) == ident
        payload = None
        if ident == 0x9f:
            slot = (d/'d494ce84-c0000-1b-Moon Cryst.nsv').read_bytes()
            assert unpack_from('<II', slot, 28) == (crc32(slot[36:]), crc32(slot[:32]))
            payload = slot[36:]
        for mode in MODES:
            result = state(ident, crc32(raw), len(raw)-16, 17168, root=ARM, mode=mode,
                           gameplay=payload, check_lengths=True, header_battery=bool(raw[6] & 2))
            assert result == (payload if payload else 17168)
            print(key, mode, 'PASS', flush=True)
        results[key] = dict(profile=entry['id'], source='slot' if payload else 'synthetic')
    return results


def routes():
    rows = {}
    for mode in MODES:
        with ZipFile(PRIOR/'handoff'/f'NES-1456-{mode.upper()}-SD-ROOT.zip') as z:
            installed = set(json.loads(z.read('manifest.json'))['files'])
        row = check.routes(ARM, mode, installed, baseline=BASE, replacements={})
        print(mode, row, flush=True)
        assert row['accepted'] == 116 and row['changed'] == 0
        rows[mode] = row
    with patch.object(check, 'BASE', BASE):
        check.retained(ARM)
    return rows


if __name__ == '__main__':
    for task in sys.argv[1:] or ['reload', 'replay', 'routes', 'controls']:
        result = {'controls': controls, 'reload': reload, 'replay': replay, 'routes': routes}[task]()
        (OUT/(task+'.json')).write_text(json.dumps(result, indent=2)+'\n')
        print('PASS', task, flush=True)
