# SPDX-License-Identifier: MIT
"""Run M5U pin, lease and physical slot replay under the Starter FLOAT wrapper."""
import sys
import traceback
from pathlib import Path
from zlib import crc32

from prepare_fps1431 import OLD, OUT, RTL, TREE
import lease_fps1414 as lease
import spi_fps1414
import test_boards1338 as games
from slots_fps1431 import verify_bank, ROM_NAME, ROM_CRC


def ownership(phase, old, steady):
    early=int(not old)
    board=(OLD/'fit/inputs' if old else RTL/TREE)
    tb=(lease.steady if steady else lease.bench)(board, phase, early, *([] if steady else [0]))
    # M5U waits for a clean copy before capture. Each 1KiB page takes
    # five clocks per byte plus the dirty-page search.
    tb=tb.replace(".rendering(1'b1),.capture_end(finish),","")
    tb=tb.replace("repeat(4105)tick();","repeat(5140)tick();")
    # The old card has no ready mirror until its initial 8KiB copy ends.
    tb=tb.replace('lease204||!can_start||plan_closed204','lease204||can_start||plan_closed204')
    tb=tb.replace('#4000000','#9000000')
    mode='steady' if steady else 'dirty'
    label=f'{mode}-{early}-{phase}'
    tb=tb.replace('steady1414','m5u1431').replace('axd1414','m5u1431')
    log=lease.simulate(label,board,'snapshot1372_tb',tb,lease.PARTS,OUT=RTL)
    assert 'PASS m5u1431' in log
    print('PASS',label,flush=True)


def imur():
    dl=Path.home()/'Downloads'
    rom=dl/'test'/ROM_NAME
    raw=(dl/'9ac62bb9-100000-1b-Dragon Que.nsv').read_bytes()
    meta=verify_bank('1b',raw)
    assert meta['generation']==18 and meta['payload_crc32']=='124ab03d'
    cartridge=rom.read_bytes()
    assert crc32(cartridge)==ROM_CRC
    # This hardware slot stopped inside JSR, not at the Mesen NMI
    # boundary. The saved PC points at the last operand in the fixed bank.
    pc=int.from_bytes(raw[44:46],'little')
    bank=cartridge[-8192:]
    assert 0xe002<=pc<0xffff and bank[pc-0xe002]==0x20
    target=int.from_bytes(bank[pc-0xe001:pc-0xdfff],'little')
    assert 0xe000<=target<0x10000
    fetch=0x01000000 | target<<8 | bank[target-0xe000]
    def adapt(tb):
        for unit in ('nes_probe core(', 'nes_rom_early service('):
            tb=games.change(tb,unit,unit+".mu_small(1'b0),")
        return games.change(tb,'resume_fetch[0][23:8]!==checkpoint[1][15:0]',
                            f"resume_fetch[0]!==32'h{fetch:08x}").replace('NMI entry','JSR target')
    games.run('dqk',OUT=RTL,GAMES={'dqk':(TREE,ROM_CRC)},CARTS={TREE:games.CARTS['m5']},
              seed=lambda _:raw[36:],rom=lambda _:rom,buttons=0x40,adapt=adapt,record_trace=True)
    games.replay('dqk',RTL/TREE,RTL)
    games.checkpoint(RTL,'dqk')


def check(case):
    if case=='spi':
        spi_fps1414.run(RTL.name,family=TREE,base=OUT)
    elif case in ('dirty','steady'):
        for phase in (1,2):
            for old in (True,False):ownership(phase,old,case=='steady')
    elif case=='imur':imur()
    elif case=='small':
        games.play(RTL,'dq337')
        games.checkpoint(RTL,'dq337')
    else:raise ValueError(case)


if __name__=='__main__':
    failures=[]
    for case in sys.argv[1:] or ['dirty','steady','spi','imur','small']:
        print('BEGIN',case,flush=True)
        try:
            check(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            failures.append(case)
    if failures:raise SystemExit(str(failures))
