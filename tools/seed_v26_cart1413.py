# SPDX-License-Identifier: MIT
"""Seed VRC6b gameplay from an NMI and mapper writes, not a native slot."""
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

from test_cart1102 import seed as plain_seed


def seed(key, *, OUT):
    # The extra 1 KiB reference extension is for MMC5 only.
    source = Path(OUT)
    if not (source / 'state').is_file():
        slot = key if key.startswith('madara') and key[6:].isdigit() else 'madara2400'
        source = Path(__file__).resolve().parents[2] / 'probes/nes-window1413/ref' / slot
    raw = (source/'state').read_bytes()
    frame = int(raw.split(b' ', 1)[0])
    with TemporaryDirectory(prefix='v26-') as scratch:
        (Path(scratch)/'madara.trace').write_bytes(raw[:-1024] + b'\x89PNG')
        state = plain_seed('madara', OUT=Path(scratch))
    # Reconstruct the registers from the actual writes, swapping A0/A1.
    regs = {}
    enabled = after_ack = cycle = 0
    for f, addr, value in struct.iter_unpack('<HHB', (source/'events').read_bytes()):
        if f >= frame or addr < 0x8000:
            continue
        a = (addr & 0xf000) | ((addr & 1) << 1) | ((addr & 2) >> 1)
        regs[a] = value
        if a == 0xf001:
            after_ack, enabled, cycle = value & 1, value >> 1 & 1, value >> 2 & 1
        elif a == 0xf002:
            enabled = after_ack
    # Sub-frame IRQ and sound oscillator phases are unavailable. Begin
    # only from a disabled IRQ and compare replay after a fresh RTL SAVE.
    assert not enabled
    def put(index, value):
        # The stream starts with a size header. Register N is disk word N+1.
        struct.pack_into('<Q', state, 8*(index+1), value)
    ctl = (regs[0x8000] & 15) | (regs[0xc000] & 31) << 4 | regs[0xb003] << 9
    ctl |= regs[0xf000] << 17 | regs[0xf000] << 25 | 341 << 33
    ctl |= after_ack << 43 | cycle << 44 | (regs.get(0x9003, 0) & 7) << 46
    put(32, ctl)
    put(33, sum(regs[base+i] << (8*(4*j+i))
                for j, base in enumerate((0xd000, 0xe000)) for i in range(4)))
    for j, base in enumerate((0x9000, 0xa000, 0xb000)):
        period = regs[base+1] | (regs[base+2] & 15) << 8
        put(34+j, regs[base] | period << 8 | period << 20 | (regs[base+2] >> 7) << 44)
    return state


def adapt(tb):
    # This board uses a shared byte shifter in the checkpoint walker.
    return (tb.replace('.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),', '')
            .replace(' nes_probe core(', ''' bit push;
 logic [7:0] restore_byte;
 always @(negedge clk)begin
   push=rnw && reply_delay>=2 && reply_delay<=9;
   if(push)restore_byte=get[8*(9-reply_delay)+:8];
 end
 nes_probe core(.state_push(push),.state_byte(restore_byte),''')
            .replace('reply_delay=1+(idx%7);', 'reply_delay=10+(idx%7);')
            .replace('.stream_read(get)', '.stream_read(put)')
            .replace('if(saves!=WORDS', '''for (int tile=0; tile<8; tile++)
   if(core.core.multi_mapper.cartridge.pages[tile]!==checkpoint[34][tile*8+:8])
    $fatal(1,"VRC6 CHR save %d actual=%h expected=%h",tile,
        checkpoint[34][tile*8+:8],core.core.multi_mapper.cartridge.pages[tile]);
  if(saves!=WORDS''')
            .replace('if(loads!=WORDS)', '''for (int tile=0; tile<8; tile++)
   if(core.core.multi_mapper.cartridge.pages[tile]!==checkpoint[34][tile*8+:8])
    $fatal(1,"VRC6 CHR restore %d actual=%h expected=%h",tile,
        core.core.multi_mapper.cartridge.pages[tile],checkpoint[34][tile*8+:8]);
  if(loads!=WORDS)'''))


def unit(board, output):
    """Run inside the project's FLOAT wrapper, serially with the other jobs."""
    from replay_cart1088 import BIN
    src = Path(board).resolve() / 'cart_nrom.sv'
    test = Path(__file__).resolve().with_name('v26_cart1413.sv')
    with TemporaryDirectory(prefix='v26-unit-') as work:
        for tool, args in [
                ('vlib', ['work']), ('vlog', ['-sv', src, test]),
                ('vsim', ['-c', 'v26_cart1413', '-do', 'onerror {quit -code 1}; run -all; quit -f'])]:
            log = Path(output) / f'v26unit-{tool}.log'
            with log.open('wb') as fp:
                result = subprocess.run([BIN/(tool+'.exe'), *args], cwd=work,
                                        stdout=fp, stderr=subprocess.STDOUT, timeout=180)
            text = log.read_text(errors='replace')
            assert not result.returncode and '** Error' not in text and '** Fatal' not in text, text[-700:]
        assert 'PASS VRC6b 2048 pages' in text
