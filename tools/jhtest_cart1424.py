# SPDX-License-Identifier: MIT
"""Prepare register-accurate Mesen NMI seeds, then exercise real JH slots."""
from pathlib import Path
import struct
from jh_cart1424 import OUT
from test_cart1102 import seed


def registers(irem, events):
    prg = [0, 1, 14] if irem else [0] * 3
    chr_banks = [0] * 8
    mirror = reload = counter = width = 0
    enabled = False
    for _, a, v in struct.iter_unpack('<HHB', events):
        if a < 0x8000:
            continue
        if irem:
            if a in (0x8000, 0xa000, 0xc000):
                prg[(a-0x8000)//8192] = v & 15
            elif 0xb000 <= a <= 0xb007:
                chr_banks[a-0xb000] = v & 127
            elif a == 0x9001:
                mirror = int(v < 128)
            elif a == 0x9003:
                enabled = v >= 128
            elif a == 0x9004:
                counter = reload
            elif a == 0x9005:
                reload = (reload & 255) + 256*v
            elif a == 0x9006:
                reload = (reload & 65280) + v
        else:
            a &= 0xf003
            v &= 15
            if a in (0x8000, 0x8002, 0x9000):
                prg[(0x8000, 0x8002, 0x9000).index(a)] = v
            elif 0xa000 <= a <= 0xd003:
                n = 2*((a>>12)-10) + ((a>>1) & 1)
                shift = (a & 1)*4
                chr_banks[n] = ((chr_banks[n] & ~(15<<shift)) | (v<<shift)) & 127
            elif 0xe000 <= a <= 0xe003:
                shift = 4*(a & 3)
                reload = (reload & ~(15<<shift)) | (v<<shift)
            elif a == 0xf000:
                counter = reload
            elif a == 0xf001:
                enabled = bool(v & 1)
                width = (v>>1).bit_length()
            elif a == 0xf002:
                mirror = v & 3
        if enabled:
            # Sub-frame timing is absent. Accept only seeds in which a
            # subsequent reload establishes a known, stopped counter.
            counter = None
    assert not enabled and counter is not None, 'need a stopped and reloaded IRQ at the NMI'
    ctl = sum(v << (4*i) for i, v in enumerate(prg))
    ctl |= mirror<<12 | width<<14 | reload<<16 | counter<<32
    return ctl, int.from_bytes(bytes(chr_banks), 'little')


def setup(game, key, root, cap):
    assert game in ('sai', 'spartan')
    irem = game == 'spartan'
    state = seed(key, OUT=root)
    control, pages = registers(irem, (cap/'events').read_bytes())
    struct.pack_into('<QQ', state, 33*8, control, pages)

    def adapt(tb):
        assert tb.count('nes_probe core(') == 1
        tb = tb.replace('nes_probe core(', f"nes_probe core(.jh_small(1'b{int(irem)}),")
        for mark in ['if(loads!=WORDS)', 'if(saves!=WORDS']:
            assert tb.count(mark) == 1
            tb = tb.replace(mark, """if(core.core.multi_mapper.cartridge.control!==checkpoint[33])
     $fatal(1,"JH control mismatch %h %h",core.core.multi_mapper.cartridge.control,checkpoint[33]);
   for(int i=0;i<8;i++)
     if(core.core.multi_mapper.cartridge.pages[i]!==checkpoint[34][8*i+:7])
       $fatal(1,"JH CHR bank mismatch %0d",i);
   """ + mark)
        tb = tb.replace('reg tracking=0;', '''reg tracking=0;
 integer jh_irq=0,jh_prg=0,jh_chr=0;
 always @(posedge clk)if(tracking && core.core.cart_ce)begin
   if(core.core.mapper_irq)jh_irq++;
   if(core.core.prg_write && core.core.prg_addr[15])begin
     if(core.core.multi_mapper.cartridge.chr_port)jh_chr++;
     if(core.core.prg_addr==16'h8000)jh_prg++;
   end
 end''')
        return tb.replace('$display("PASS SAVE', '''$display("JH writes $8000=%0d CHR=%0d IRQ cycles=%0d",jh_prg,jh_chr,jh_irq);
 $display("PASS SAVE''')
    return key, state, adapt


def unit(trial='jh01'):
    from loader_cart1102 import run
    root = OUT/trial
    return run('jhtest', root/'jh', 'jhtest_cart1424',
               Path(__file__).with_suffix('.sv').read_text(), 'cart_nrom', OUT=root)


def boot(trial='jh01'):
    from diff_boards1355 import boot as validate

    def adapt(tb):
        return tb.replace('vrc_', 'jh_').replace("8'hd9", "8'he9")
    for i, name in enumerate(('sai', 'spartan')):
        validate(OUT/trial, name, tree='jh', carts={name: (0xc2+i, 17, 17, 1)},
                 begin=66+4*i, adapt=adapt)
