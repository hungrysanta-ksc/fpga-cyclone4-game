# SPDX-License-Identifier: MIT
"""Execute the linked source receiver and its wire/CRC/token checks on Cortex-M4."""
import argparse
import binascii
import collections
import json
import struct
import sys
from pathlib import Path

from nes_delta231 import BASE, sha
sys.path.insert(0, str(BASE / '.tools/arm259-python'))
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_BLOCK, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
                               UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_XPSR)
from probe_nes_arm264 import crc

ELF = BASE / 'probes/nes-cart1160/debug/link/src/obj-nes-100/sd2snes.elf'
D1 = BASE / 'probes/nes-input1191/series03/d1.hex'
SPI = 0x0807ffd0
RETURN = 0x0807ffe0
RECEIVER = 0x20020000
REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)


class Receiver:
    def __init__(self, elf_path=ELF):
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for base, size in ((0x08000000, 0x80000), (0x20000000, 0x40000),
                           (0xe0000000, 0x10000)):
            self.uc.mem_map(base, size)
        with elf_path.open('rb') as handle:
            elf = ELFFile(handle)
            self.symbols = {s.name: s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
            for seg in elf.iter_segments():
                if seg['p_type'] == 'PT_LOAD' and seg['p_filesz']:
                    self.uc.mem_write(seg['p_vaddr'], seg.data())
        self.uc.mem_write(SPI, b'\x70\x47')
        self.uc.mem_write(RETURN, b'\x00\xbf')
        self.code_cache = {}
        if not getattr(self,"unmetered",False):self.uc.hook_add(UC_HOOK_BLOCK, self.count)
        self.uc.hook_add(UC_HOOK_CODE, self.transfer, begin=SPI, end=SPI)
        self.uc.hook_add(UC_HOOK_CODE, lambda uc,*_: uc.emu_stop(), begin=RETURN, end=RETURN)
        self.token = self.index = 0
        self.spoil = None

    def count(self, uc, addr, size, userdata):
        if addr >= SPI:
            return
        key = (addr, size)
        count = self.code_cache.get(key)
        if count is None:
            buf = uc.mem_read(addr, size)
            pos = count = 0
            while pos < size:
                count += 1
                pos += 4 if buf[pos+1] >> 3 >= 29 else 2
            self.code_cache[key] = count
        self.insns += count

    def call(self, name, args):
        self.insns = 0
        self.events = []
        for reg, val in zip(REGS, args):
            self.uc.reg_write(reg, val)
        self.uc.reg_write(UC_ARM_REG_SP, 0x2003f000)
        self.uc.reg_write(UC_ARM_REG_LR, RETURN | 1)
        self.uc.reg_write(UC_ARM_REG_XPSR, 1 << 24)
        self.uc.emu_start(self.symbols[name] | 1, RETURN+2, count=4000000)
        assert self.uc.reg_read(UC_ARM_REG_PC) == RETURN, name
        return self.uc.reg_read(UC_ARM_REG_R0)

    def status(self):
        ready = self.index < len(self.blocks) and (self.index != len(self.blocks)-1 or self.prepared)
        length = len(self.blocks[self.index]) if ready else 0
        flags = int(ready) | (2 if self.index == len(self.blocks)-1 and not self.prepared else 0)
        body = bytes([0xd6, flags]) + struct.pack('>HH', self.token, length)
        return b'\0' + body + bytes([crc(body,8)])

    def transfer(self, uc, addr, size, userdata):
        _, txptr, rxptr, n = (uc.reg_read(r) for r in REGS)
        raw = bytes(uc.mem_read(txptr, n))
        op = raw[0]
        self.events.append(dict(op=f'{op:02X}', n=n, i=self.insns))
        if op == 0xd1:
            body = self.blocks[self.index]
            assert n == len(body) + 3
            check = binascii.crc_hqx(body, 65535)
            if self.spoil == 'crc':
                check ^= 1
            rx = b'\0'+body+check.to_bytes(2,'big')
        else:
            assert n == 8 and crc(raw[:6], 8) == raw[6] and raw[7] == 165
            rx = self.status()
            if op == 0xd2:
                assert int.from_bytes(raw[1:4], 'big') == self.token
                self.token = (self.token + (2 if self.spoil=='token' else 1)) & 65535
                self.index += 1
            elif op == 0xd3:
                assert self.index == len(self.blocks)-1 and not self.prepared and self.retired
                assert int.from_bytes(raw[1:4], 'big') == self.gen - 904 and raw[4] == 1
                self.prepared = True
            else:
                assert op == 0xd0
        uc.mem_write(rxptr, rx)
        uc.reg_write(UC_ARM_REG_R0, 1)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def poll(self):
        return self.call('nes_native165_poll', [RECEIVER, SPI|1, 0])

    def measure(self, gen, blocks):
        self.gen = gen
        self.index = 0
        self.blocks = blocks
        self.prepared = self.retired = False
        result = []
        def emit(kind, index, payload):
            result.append(dict(kind=kind,index=index,payload_B=payload,events=self.events,end_i=self.insns))
        for i, body in enumerate(blocks[:-1]):
            assert self.poll() == 1 and self.index == i+1, (gen, i, self.events)
            emit('data', i, len(body))
        # The preceding checked display/EA is an external scheduling barrier.
        self.retired = True
        assert self.call('nes_native165_prepare', [RECEIVER,1,SPI|1,0]) == 1, (gen, self.events)
        emit('prepare', len(blocks)-1, 0)
        assert self.poll() == 1 and self.index == len(blocks), (gen, self.events)
        emit('commit',len(blocks),len(blocks[-1]))
        self.call('nes_native165_consumed', [RECEIVER])
        return dict(blocks=result,consume_i=self.insns)

def run(out):
    stream = collections.defaultdict(list)
    for line in D1.read_text().splitlines():
        g, i, data = line.split()
        assert int(i)==len(stream[int(g)])
        stream[int(g)].append(bytes.fromhex(data))
    arm = Receiver()
    arm.call('nes_native165_reset', [RECEIVER])
    frames = {g:arm.measure(g, blocks) for g,blocks in stream.items()}
    guards = {}
    for fault in ('crc','token'):
        a = Receiver()
        a.blocks = stream[905]
        a.prepared = a.retired = False
        a.spoil = fault
        assert a.poll() == 0
        guards[fault] = [e['op'] for e in a.events]
    out.mkdir(parents=True, exist_ok=True)
    (out/'input.json').write_text(json.dumps(dict(elf_sha256=sha(ELF),d1_sha256=sha(D1),frames=frames,guards=guards)))
    print('Checked',len(frames),'frames,',sum(map(len,stream.values())),'D1 blocks;',guards)

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    run(p.parse_args().out)
