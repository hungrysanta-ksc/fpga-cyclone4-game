# SPDX-License-Identifier: MIT
"""Independent ARM pixel and SPI retirement checks for M36, with no hardware log assumed."""
from copy import deepcopy
from zlib import crc32
import json

from slots_cart1426 import OUT, PRIOR, CARTS, CRC, rom, state
from arm_cart1426 import ARM
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields, Machine, palette, blocks, execute
from wire_galaga1304 import Trial, Delayed
from check_cart_state1059 import state as sd_roundtrip

MODES = ('debug','release')


class Deferred(Delayed):
    def __init__(self,delay):
        super().__init__()
        self.delay=delay

    def exchange(self,tx,t):
        data=super().exchange(tx,t)
        if tx[0]==0xe9 or (tx[0]==0xe1 and tx[1]==7):
            self.ready_at=t+self.delay
        return data


def pixel_check(letter, parts):
    key='slot'+letter
    raw=state(letter)
    sample=rom('astro').read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(OUT/(key+'-pins.txt')).read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    plans={}
    for mode in MODES:
        battery=bool(sample[6]&2)
        assert sd_roundtrip(0x7c,CRC['astro'],len(sample)-16,len(raw),root=ARM,mode=mode,gameplay=raw,
                            has_battery=battery,header_battery=battery,check_lengths=True)==raw
        hook=inspect_plans({key:pixels},sample[16+524288:],explicit_alt=True)
        v=execute(ARM,mode,key,parts,CARTS=CARTS,GAMES={key:('m36',CRC['astro'])},inspect_frame=hook)
        assert v['valid'] and v['reconstructed_pixels']==57344 and not v['reconstructed_mismatches'],v
        plans[mode]=v
    assert plans['debug']==plans['release']
    return dict(slot_crc32=f'{crc32(raw):08x}',objects=len(parts[2]),raw_rows=len(parts[7])//256,plans=plans)


def run(mode, samples, delay):
    layout=Machine(ARM/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    m=Trial(ARM,mode,layout)
    m.restart([blocks(data,generation=i) for i,data in enumerate(samples,1)])
    m.peer=Deferred(delay)
    m.uc.mem_write(m.symbols['nes_board_id'],b'\x7c')
    for i in range(1,len(samples)+1):
        assert m.play_frame(i)
    assert m.calls.count(0xea)==len(samples)
    return dict(retired=m.calls.count(0xea),e8=m.calls.count(0xe8),empty=m.peer.empty)


def verify():
    parts={key:fields(key,OUT=PRIOR/'intro/overlay',edition=1425)
           for key in ('astro1200','dx1200','astrosplit','dxsplit')}
    for key in ('resumea74','dx1298'):
        parts[key]=fields(key,OUT=OUT.parent/'traffic',edition=1426)
    slots={}
    for letter in 'ab':
        key='slot'+letter
        parts[key]=fields(key,OUT=OUT,edition=1426)
        slots[letter]=pixel_check(letter,parts[key])
        print(letter,slots[letter],flush=True)
    for n in (127,128):
        dense=deepcopy(parts['slota'])
        dense[2]=[]
        for i in range(n):
            owner=i//2
            tag=8704+i
            x=(owner%8)*8
            y=(i//16)*16+(i&1)*8
            dense[2].append((tag&8191)|(y<<13)|(x<<22)|((owner&7)<<32)|(255<<38)|((owner>>3)<<46)|((tag>>13)<<49))
        parts['dense'+str(n)]=dense
    # Each sequence stresses queue turnover. Mixed sources are intentional
    # hostile inputs, not a movie of the user's path.
    keys='slota resumea74 slotb astro1200 astrosplit slota slota dx1200 dx1298 dxsplit slotb dense127 dense128 slota'.split()
    samples=[parts[k] for k in keys]
    trials={d:{mode:run(mode,samples,d) for mode in MODES} for d in (0,8,31)}
    print('retire',trials,flush=True)
    (OUT/'stress.json').write_text(json.dumps(dict(slots=slots,keys=keys,delays=trials),indent=2))


if __name__=='__main__':
    verify()
