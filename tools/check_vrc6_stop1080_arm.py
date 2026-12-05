"""Run the final ARM RUN→STOP handler on the VRC6 loader's two tested replies."""
import argparse
from pathlib import Path
from check_ff3_sd1043 import (crc8, fat16, UC_HOOK_CODE, UC_ARM_REG_LR,
                              UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
from check_ff12_slot1066 import RAM
from quickload_fix1080 import PRIOR
from replay_vrc6_slot1079 import mounted


def exercise(mode, accept, root=PRIOR, *, board=0x8d, crc=0x871fd397, status=None):
    arm = mounted(mode, fat16(), root)
    arm.rom(crc)
    arm.u.mem_write(arm.sym['nes_board_id'],bytes([board]))
    events = []

    def peripheral(u, pc, size, name):
        result = 1
        if name.startswith('native_session165'):
            # Foreground has acknowledged LOAD slot 1; no frame count required.
            u.mem_write(arm.sym['ff3_next_slot'], b'\1')
        elif name == 'nes_checkpoint112':
            string = bytes(u.mem_read(u.reg_read(UC_ARM_REG_R0), 32)).split(b'\0')[0].decode()
            events.append(string)
        elif name == 'nes_cf86_fail094':
            events.append('FAIL_STOP')
            result = 0
        elif name == 'nes_rom_spi_transfer':
            wire = bytes(u.mem_read(u.reg_read(UC_ARM_REG_R1), 8))
            op = wire[0]
            reply = bytearray(8)
            if op == 0x64:
                assert wire[:6] == bytes.fromhex('6406000001fe')
                assert wire[6:] == bytes([crc8(wire[:6]), 0xa5])
                events.append('STOP_1')
            elif op == 0x65:
                reply[1:7] = status if status is not None else bytes.fromhex('8d8200060000' if accept else '8d0803060000')
                events.append('STATUS')
            elif op == 0x70:
                reply[1:3] = b'\xe5\1'
            elif op == 0x73:
                reply[1], reply[7] = 0xe6, 3
            else:
                assert op in (0x76, 0x77), hex(op)
            u.mem_write(u.reg_read(UC_ARM_REG_R2), bytes(reply))
        u.reg_write(UC_ARM_REG_R0, result)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    native = next(n for n in arm.sym if n.startswith('native_session165'))
    for n in (native, 'nes_rom_verified_start', 'nes_restore_boot_battery', 'nes_cf86_check094',
              'nes_display_leave146', 'nes_rom_spi_transfer', 'nes_cf86_fail094', 'nes_checkpoint112'):
        address = arm.sym[n] & ~1
        arm.u.hook_add(UC_HOOK_CODE, peripheral, n, address, address)
    result = arm.call('run136', RAM+256, 0x60000, RAM+512, crc)
    assert bool(result) == accept, events
    assert events == ['DISPLAY_NEXT', 'STOP_1', 'STATUS', 'DISPLAY_STOPPED' if accept else 'FAIL_STOP'], events
    print(mode, events)
    return events


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=PRIOR)
    root = cli.parse_args().root
    for variant in ('debug', 'release'):
        for accepted in (False, True):
            exercise(variant, accepted, root)
