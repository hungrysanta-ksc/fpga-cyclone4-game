# SPDX-License-Identifier: MIT
"""Test the linked ARM release policy and the offline 65816 boot sequence separately."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import sys
from board_fps1430 import IDS, OLD, RTL, TREE
from consumer_galaga1310 import run
from handshake_fps1418 import AXD_IDS, crc, flow
from plan_cart1106 import fields, blocks
from prepare_fps1427 import IDS as CS1_IDS
from prepare_fps1430 import ARM, BASE, OUT, PROBES, MODES
from verify_fps1371 import layout
from verify_fps1416 import stream
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

START = ARM / 'start'
SCENES = {0x97: 'gun', 0x98: 'chip2', 0x9e: 'arma', 0xa7: 'galaga'}
assert tuple(SCENES) == IDS


def handshake(root, mode):
    """Intercept only the hardware and save dependencies, as in handshake_fps1418."""
    link = flow.Track(root, mode, flow.layout(root, mode))
    cpu, sym = link.uc, link.symbols

    def stub(name, callback):
        def invoke(u, pc, size, data):
            u.reg_write(UC_ARM_REG_R0, int(callback(u)) & 0xffffffff)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
        addr = sym[name] & ~1
        cpu.hook_add(UC_HOOK_CODE, invoke, begin=addr, end=addr)

    def screen(u):
        nonlocal stage
        stage = stages.pop(0)
        u.mem_write(sym['nes_run136'] + 33, bytes([1, stage, 0]))
        return 0x100

    def exchange(u):
        nonlocal held
        tx = bytes(u.mem_read(u.reg_read(UC_ARM_REG_R0), 13))
        assert tx[0] == 89 and tx[1] in (0, 2) and crc(tx[:12]) == tx[12]
        reply = bytes([89, 3 if held else 0]) + bytes(10)
        u.mem_write(u.reg_read(UC_ARM_REG_R1), reply + bytes([crc(reply) ^ int(fault == 'crc')]))
        if tx[1] == 2:
            assert held
            held = False
            resumed.append(stage)
        return True

    stub('screen146', screen)
    stub('boot214_signals', lambda u: 6)
    stub('native_service165', lambda u: fault != 'stop')
    stub('delay_us', lambda u: 0)
    if 'dq4_new_session' in sym:
        stub('dq4_new_session', lambda u: 0)
    stub('nes_state_pause', lambda u: 1)
    stub('nes_menu_state_io', lambda u: -1 if fault == 'battery' else 1)
    stub('nes_no_battery', lambda u: 0)
    stub('checkpoint_exchange', exchange)
    boot = next(k for k in sym if k.startswith('native_boot172'))
    cases = {'cold': [1, 65, 65, 2, 3], 'fallback': [1, 2, 3],
             'slot': [1, 65, 3], 'probe': [1, 65, 3], 'crc': [1, 65, 3],
             'stop': [65, 3], 'copy': [1, 225], 'battery': [1, 65, 3]}
    report = {}
    for chip in (*IDS, *AXD_IDS, *CS1_IDS, 0x88, 0xa0, 0x9f, 0xc4, 0x96, 0x99):
        # The older MN4 link and adjacent ordinary boards release immediately.
        defer = chip not in (0x96, 0x99) and (chip not in IDS or root == ARM)
        tests = cases if defer and chip in (*IDS, 0xa0, 0xa4) else {'cold': cases['cold']}
        rows = report[f'{chip:02x}'] = {}
        for name, seq in tests.items():
            resumed, stages, held, stage = [], list(seq), True, 0
            fault = name if name in ('crc', 'stop', 'copy', 'battery') else None
            for key, val in dict(gpio_owned=1, nes_board_id=chip, ff3_next_slot=name == 'slot',
                                 rendezvous1404=0, nes_trainer=0, nes_boot_probe798=name == 'probe').items():
                cpu.mem_write(sym[key], bytes([val]))
            start = link.call('nes_restore_boot_battery', [])
            assert bool(start) == (fault != 'battery')
            delayed = bool(cpu.mem_read(sym['rendezvous1404'], 1)[0])
            assert delayed == (defer and name not in ('slot', 'probe', 'battery')), (chip, name, delayed)
            ready = bool(start and link.call(boot, [0]))
            expected = [] if fault else [0 if not delayed else 3 if name == 'fallback' else 65]
            assert resumed == expected and ready == (not fault) and held == bool(fault), (chip, name, resumed)
            rows[name] = dict(deferred=delayed, resume_at=resumed, ready=ready)
    return report


def arm_tests():
    result = {}
    for version, root in [('1429', BASE), ('1430', ARM)]:
        a, b = [handshake(root, m) for m in MODES]
        assert a == b
        result[version] = a
        print(version, sum(map(len, a.values())), 'handshake cases per link', flush=True)
    for key, value in result['1429'].items():
        if int(key, 16) not in IDS:
            assert result['1430'][key] == value
    (START / 'handshake.json').write_text(json.dumps(result, indent=2) + '\n')


def observe(script):
    return script + """
cb(w,0x7000,0x7000,function(a,v) event("stage",v) end)
cb(w,0x2107,0x2107,function(a,v) event("mapbase",v) end)
"""


def boot_test(job):
    chip, mode, scene, skew = job
    old = scene == 'old'
    fw = BASE if old else ARM
    sink = (OLD if old else RTL) / 'fit/inputs/sink-program.hex'
    if not old:
        assert sink.read_bytes() == (RTL / TREE / 'sink-program.hex').read_bytes()
    folder = START / f'{chip:02x}-{mode}-{scene}-{skew}'
    if scene in ('old', 'closed'):
        seq = stream('closed')[:2]
    else:
        parts = fields(scene, OUT=PROBES / 'nes-window1365/trial04', edition=1322)
        seq = [blocks(parts, generation=g) for g in (1, 2)]
    stats = run(fw, mode, seq, layout(fw, mode), folder,
                sink=sink, board=chip, skew=skew, instrument=observe)
    log = [line.split() for line in (folder / 'events').read_text().splitlines()]
    events = lambda kind: [list(map(int, e[1:])) for e in log if e[0] == kind]
    phases = events('stage')
    assert [r[2] for r in phases] == ([1, 2, 3] if old else [1, 65, 2, 3]), (job, phases)
    ready = phases[-1][0]
    assert ready < events('boot_poll')[0][0]
    ack = events('final')
    assert [g for _, _, g in ack] == [1, 2]
    assert [r[0] for r in ack] == [s['final'] for s in stats]
    pages = [r for r in events('mapbase') if r[0] > ready]
    assert len(pages) == len(ack)
    for i, ((t, line, _), (end, last, _)) in enumerate(zip(pages, ack, strict=True)):
        assert (ready if not i else ack[i-1][0]) < t < end
        assert 225 <= line <= 261 and 225 <= last <= 261, (job, pages, ack)
    return dict(scene=scene, skew=skew, stage=phases, pages=pages, ack=ack,
                packets=[s['packets'] for s in stats],
                release_line=None if old else phases[1][1], ready_line=phases[-1][1],
                ready_to_ack_ms=round((ack[0][0]-ready)/21477.27, 4),
                sink_sha256=sha256(bytes.fromhex(sink.read_text())).hexdigest())


def cpu_tests():
    jobs = [(chip, mode, scene, skew)
            for chip, key in SCENES.items() for mode in MODES
            for scene, skew in [('old', 0), (key, 0), ('closed', 0), ('closed', 9600)]]
    report = {}
    with ProcessPoolExecutor(3) as pool:
        for (chip, mode, scene, skew), row in zip(jobs, pool.map(boot_test, jobs), strict=True):
            board = report.setdefault(f'{chip:02x}', {})
            label = f'{scene}-{skew}'
            if mode == 'debug':
                board[label] = row
            else:
                assert row == board[label]
    data = dict(scope='Independent offline Mesen consumer. Linked E1 packets, synthetic tile bytes, '
                      'two WRAM map comparisons per run. No concurrent ARM/65816 timing.',
                modes=MODES, runs=len(jobs), boards=report)
    (START / 'consumer.json').write_text(json.dumps(data, indent=2) + '\n')
    print('PASS', len(jobs), 'consumer runs')


if __name__ == '__main__':
    START.mkdir(exist_ok=True)
    for test in sys.argv[1:] or ('arm', 'cpu'):
        {'arm': arm_tests, 'cpu': cpu_tests}[test]()
