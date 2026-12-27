# SPDX-License-Identifier: MIT
"""Compare the linked STM32 fpga_rompgm GPIO sequence with the legacy mini image."""
import argparse
import hashlib
import json

from run_nes_input_arm1192 import BASE, RETURN, Receiver, sha
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0,
                               UC_ARM_REG_SP, UC_ARM_REG_XPSR)


OLD = BASE / 'probes/nes-window1429/wrap'
OUT = BASE / 'probes/nes-window1430'
MINI = OLD / 'release/link/verilog/sd2snes_mini/fpga_mini.bi3'
MINI_HASH = '9ae79c3028391063338d42ae16b19acf48d0d80858939b015ef6481f55cbefe9'
SERIAL_HASH = '0e4bf2c41c90b39fcea896a71af41a5094de835343a1780e8c98c00247642fe8'
GPIO_A, GPIO_B = 0x40020000, 0x40020400
BSRR = 0x18
# Peripheral bit-band aliases of PB7 and PA15 in the GPIO input registers.
INIT_B, DONE = 0x4240821c, 0x4240023c


def reference():
    """Mirror the old caller's EOF rule: the last token is never clocked out."""
    source = MINI.read_bytes()
    assert len(source) == 54754 and sha(MINI) == MINI_HASH
    out = bytearray()
    i = 0
    while i < len(source):
        token = value = source[i]
        i += 1
        count = 1
        if token in (0x5b, 0x77, 0x9b):
            value = source[i]
            i += 1
            if token != 0x9b:
                n = 2 if token == 0x77 else 1
                count = int.from_bytes(source[i:i+n], 'little')
                i += n
                assert count and i <= len(source)
        if i < len(source):
            out.extend(bytes([value]) * count)
    assert len(out) == 153544 and hashlib.sha256(out).hexdigest() == SERIAL_HASH
    return out


class Pins(Receiver):
    unmetered = True

    def __init__(self, elf, expected, attempts):
        super().__init__(elf)
        self.expected, self.attempts = expected, attempts
        self.streams, self.levels, self.polls = [], [], []
        self.uart = bytearray()
        self.phase = 'init'
        self.bits = 0
        self.postinit = 0
        u = self.uc
        u.mem_map(GPIO_A, 0x1000)
        u.mem_map(0x42400000, 0x9000)
        for name in ('SPI_OFFLOAD', 'gbc_spi_pacing'):
            u.mem_write(self.symbols[name], b'\xff')
        u.hook_add(UC_HOOK_MEM_WRITE, self.prog, begin=GPIO_A+BSRR, end=GPIO_A+BSRR)
        u.hook_add(UC_HOOK_MEM_WRITE, self.clock, begin=GPIO_B+BSRR, end=GPIO_B+BSRR)
        for addr in (INIT_B, DONE):
            u.hook_add(UC_HOOK_MEM_READ, self.poll_pin, begin=addr, end=addr)
        for name in ('uart_putc', 'delay_ms', 'printf', 'puts', 'led_panic', 'fpga_postinit'):
            addr = self.symbols[name] & ~1
            u.hook_add(UC_HOOK_CODE, self.service, name, begin=addr, end=addr)

    def word(self, addr):
        return int.from_bytes(self.uc.mem_read(addr, 4), 'little')

    def prog(self, u, access, addr, size, value, _):
        assert size == 4 and value in (0x20000, 0x20002)
        high = (value >> 1) & 1
        assert high == len(self.levels) % 2
        self.levels.append(high)
        assert self.phase == ('reset' if high else 'idle')
        assert (self.word(GPIO_A) >> 2) & 3 == 1  # PA1 output
        assert (self.word(GPIO_B) >> 16) & 15 == 5  # PB8 and PB9 outputs
        assert len(self.streams) < self.attempts
        u.mem_write(INIT_B, high.to_bytes(4, 'little'))
        u.mem_write(DONE, bytes(4))
        self.phase = 'data' if high else 'reset'
        if high:
            self.stream = bytearray()
            self.bits = self.byte = 0

    def poll_pin(self, u, access, addr, size, value, _):
        assert size == 4
        self.polls.append(('INIT_B' if addr == INIT_B else 'DONE', self.word(addr)))

    def clock(self, u, access, addr, size, value, _):
        # Each PB8 write is followed by a PB9 rising edge and a falling edge.
        # OUT_BIT sets and resets PB8 together for high. Set takes priority.
        assert size == 4
        if self.phase == 'data':
            assert value in (0x01000000, 0x01000100), (self.bits, value)
            self.din = (value >> 8) & 1
            self.phase = 'rise'
        elif self.phase == 'rise':
            assert value == 0x200, (self.bits, value)
            self.byte |= self.din << (self.bits & 7)
            self.bits += 1
            if not self.bits & 7:
                self.stream.append(self.byte)
                self.byte = 0
            self.phase = 'fall'
        else:
            assert value == 0x02000000 and self.phase in ('init', 'fall')
            self.phase = 'idle' if self.phase == 'init' else 'data'

    def service(self, u, addr, size, name):
        arg = u.reg_read(UC_ARM_REG_R0)
        if name == 'fpga_postinit':
            assert len(self.streams) == self.attempts and self.word(DONE) == 1
            self.postinit += 1
            return  # Execute the real postinit and check the resulting GPIO direction.
        if name == 'led_panic':
            raise AssertionError(('led_panic', arg, self.phase, self.bits))
        if name == 'uart_putc':
            self.uart.append(arg)
        if name == 'delay_ms':
            assert arg == 1 and self.phase == 'data'
            assert self.bits == len(self.expected) * 8, self.bits
            assert self.stream == self.expected, 'serial bytes differ from 1429'
            success = len(self.streams) + 1 == self.attempts
            self.streams.append(dict(bytes=len(self.stream), rising_edges=self.bits,
                                     sha256=hashlib.sha256(self.stream).hexdigest(),
                                     done=int(success)))
            u.mem_write(DONE, int(success).to_bytes(4, 'little'))
            self.phase = 'idle'
        u.reg_write(UC_ARM_REG_R0, 0)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    def run(self):
        u = self.uc
        u.reg_write(UC_ARM_REG_SP, 0x20010000)
        u.reg_write(UC_ARM_REG_LR, RETURN | 1)
        u.reg_write(UC_ARM_REG_XPSR, 1 << 24)
        u.emu_start(self.symbols['fpga_rompgm'] | 1, RETURN+2, count=60000000*self.attempts)
        assert u.reg_read(UC_ARM_REG_PC) == RETURN and u.reg_read(UC_ARM_REG_SP) == 0x20010000
        assert self.phase == 'idle' and self.postinit == 1
        assert self.levels == [0, 1] * self.attempts and self.uart == b'Ppc' * self.attempts
        expected = [('INIT_B', 1), ('DONE', 0), ('DONE', 0)] * (self.attempts-1)
        expected += [('INIT_B', 1), ('DONE', 0), ('DONE', 1), ('DONE', 1)]
        assert self.polls == expected, self.polls
        assert (self.word(GPIO_B) >> 16) & 15 == 4  # PB8 back to input
        assert u.mem_read(self.word(self.symbols['fpga_config']), 4) == b'rom\0'
        for name in ('SPI_OFFLOAD', 'gbc_spi_pacing'):
            assert u.mem_read(self.symbols[name], 1) == b'\0'
        return dict(streams=self.streams, prog_b=self.levels, reads=self.polls,
                    uart=self.uart.decode(), postinit=self.postinit, din_input=True,
                    fpga_config='rom', spi_offload=0, gbc_spi_pacing=0)


def main(trial):
    base = OLD if trial == 'base' else OUT / trial
    result = OUT / 'pins-base.json' if trial == 'base' else base / 'pins.json'
    expected = reference()
    modes = {}
    for mode in ('debug', 'release'):
        elf = base / mode / 'link/src/obj-nes-100/sd2snes.elf'
        linked = dict(elf_sha256=sha(elf))
        for case, attempts in [('normal', 1), ('retry', 2)]:
            linked[case] = Pins(elf, expected, attempts).run()
            print(trial, mode, case, attempts, 'x', len(expected), 'PASS', flush=True)
        modes[mode] = linked
    report = dict(trial=trial, mini_sha256=MINI_HASH, modes=modes, physical=False,
                  method='Unicorn fpga_rompgm, PB8 sampled LSB first on PB9 rising edges',
                  modeled=['INIT_B', 'DONE', 'UART', 'printf/puts', 'delay_ms', 'static ticks'])
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial', choices=['base', 'pack', 'shared', 'relative', 'motion'])
    main(parser.parse_args().trial)
