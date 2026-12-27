# SPDX-License-Identifier: MIT
"""Send captured records through both linked runtimes and the fitted SNES consumer."""
from arm_cart1425 import ARM
from consumer_galaga1310 import run
from plan_cart1106 import Machine, palette, blocks, fields


def consume(source, edition, keys, board, chip, root):
    # The consumer harness verifies WRAM maps with synthetic tile data.
    data = {k: fields(k, OUT=source, edition=edition) for k in set(keys)}
    stream = [blocks(data[k], generation=n) for n, k in enumerate(keys, 1)]
    results = {}
    for mode in ('debug', 'release'):
        folder = root/mode
        layout = Machine(ARM/mode/'link/src', palette(),
                         buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        stats = run(ARM, mode, stream, layout, folder, board=chip,
                    sink=board/'sink-program.hex')
        assert all(r['packets'] and 'seal' in r['clocks'] for r in stats)
        final = [list(map(int,line.split()[1:])) for line in (folder/'events').read_text().splitlines()
                 if line.startswith('final ')]
        assert [g for t,l,g in final] == list(range(1,len(stream)+1))
        assert all(225 <= l <= 261 for t,l,g in final)
        results[mode] = dict(final=final, packets=[item['packets'] for item in stats])
    assert results['debug'] == results['release']
    return dict(scenes=keys, synthetic_tile_data=True, **results)


def stack_probe(source, keys):
    """Run the linked local work struct with caller reserves and injected SPI/pad."""
    import session_fps1368 as sess
    stream = [blocks(fields(key, OUT=source, edition=1425), generation=i)
              for i, key in enumerate(keys,1)]

    class Bounded(sess.Session):
        unmetered = False

        def mock(self, cpu, pc, n, name):
            if name == 'ff3_play_step' and self.peer.rearmed and self.peer.generation == len(stream):
                cpu.emu_stop()
            else:
                super().mock(cpu,pc,n,name)

    result = {}
    for mode, reserve in (('debug',688), ('release',544)):
        layout = Machine(ARM/mode/'link/src', palette(),
                         buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        session = Bounded(ARM,mode,layout)
        session.test_windows = session.mid_poll = False
        session.times = list(range(len(keys)))
        session.restart(stream)
        cpu = session.uc
        table = session.symbols
        cpu.mem_write(table['nes_board_id'],bytes([0x7c]))
        base = table['__bss_end__']
        cpu.mem_write(base,b'\xa5'*2500)
        for reg in sess.REGS[:2]:
            cpu.reg_write(reg,0x23602799)
        cpu.reg_write(sess.UC_ARM_REG_SP,table['__stack']-reserve)
        cpu.reg_write(sess.UC_ARM_REG_LR,sess.RETURN|1)
        cpu.reg_write(sess.UC_ARM_REG_XPSR,1<<24)
        entry = next(v for k,v in table.items() if k.startswith('native_frames222'))
        cpu.emu_start(entry|1,sess.RETURN+2,count=40000000)
        retired = session.calls.count(0xea)
        assert retired==len(keys) and session.peer.sent==session.peer.retired and session.peer.rearmed
        clean = next(i for i,b in enumerate(cpu.mem_read(base,2500)) if b!=0xa5)
        assert clean >= 256
        result[mode] = dict(caller_reserve=reserve, low_untouched=clean, retire=retired)
    return result
