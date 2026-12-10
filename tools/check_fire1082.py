"""Check the user's chapter 1 slot using the linked ARM and the captured SH2 pixels."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
from check_ff12_slot1066 import boot, fat16, install, load
from check_ff3_backdrop1046 import captured, check
from check_tenchi1071 import inspect_plans
from prepare_sh21082 import BASE, OUT
from test_fire1081 import ROM


def restore(slot):
    def machine(root, mode, card):
        m = boot(root, mode, card, ROM.name)
        m.rom(0x885f3408)
        m.u.mem_write(m.sym['nes_board_id'], bytes([0x8e]))
        m.u.mem_write(m.sym['nes_cart_bytes'], struct.pack('<I',0xa0000))
        m.state = bytearray(17168)
        m.battery = bytearray(8192)
        return m

    data = slot.read_bytes()
    card = fat16()
    install(machine(BASE,'release',card),data,slot.name)
    results = {}
    for mode in ('debug','release'):
        old = machine(BASE,mode,card[:])
        assert not load(old,72) and old.early==[1]
        ref = machine(BASE,mode,card[:])
        assert load(ref,0) and bytes(ref.state)==data[36:] and not ref.flags
        writable = card[:]
        new = machine(OUT,mode,writable)
        assert load(new,72) and new.early==[0]*72 and bytes(new.state)==data[36:] and not new.flags
        # Save a distinguishable next generation in the other journal bank.
        new.state[-8]^=1
        next_image=bytes(new.state)
        assert new.call('nes_menu_state_io',1,0,live=True)==1
        again=machine(OUT,mode,writable)
        assert load(again,0) and bytes(again.state)==next_image
        dead = machine(OUT,mode,card[:])
        assert not load(dead,1025) and dead.early==[0]*1024 and not dead.writes
        results[mode]=dict(words=len(new.state)//8, old_early_pause_failed=True,
            validated_status_polls=len(new.early),timeout_polls=len(dead.early),next_bank_reopened=True,
            sha256=hashlib.sha256(data[36:]).hexdigest())
    (OUT/'slot-links.json').write_text(json.dumps(results,indent=2)+'\n')


def pictures(bus=False, *, out=OUT, prefix='dialogue', release=None):
    log=out/('full-vsim.log' if bus else 'slot-vsim.log')
    rows=log.read_text(errors='replace')
    assert 'PASS SH2 physical slot' in rows
    # Mesen NesDefaultVideoFilter, default 2C02 palette. Compare RGB values
    # directly so a swapped pair of equally shaped colors fails the test.
    rgb_palette=[bytes.fromhex(rgb) for rgb in (
        '666666 002a88 1412a7 3b00a4 5c007e 6e0040 6c0600 561d00 333500 0b4800 005200 004f08 00404d 000000 000000 000000 '
        'adadad 155fd9 4240ff 7527fe a01acc b71e7b b53120 994e00 6b6d00 388700 0c9300 008f32 007c8d 000000 000000 000000 '
        'fffeff 64b0ff 9290ff c676ff f36aff fe6ecc fe8170 ea9e22 bcbe00 88d800 5ce430 45e082 48cdde 4f4f4f 000000 000000 '
        'fffeff c0dfff d3d2ff e8c8ff fbc2ff fec4ea feccc5 f7d8a5 e4e594 cfef96 bdf4ab b3f3cc b5ebf2 b8b8b8 000000 000000'
    ).split()]
    refs={}
    for i in range(1,9):
        ppm=(out/f'{prefix}-{i}.ppm').read_bytes().split(b'\n',3)[3]
        assert len(ppm)==256*240*3
        refs[i]=ppm[8*256*3:232*256*3]
    rom=ROM.read_bytes()[16+524288:]
    results={}
    for f,geometry in captured(log):
        source=bytes.fromhex(re.search(rf'^# SOURCE {f} ([0-9a-f]+)$',rows,re.M)[1])
        ram=bytes.fromhex(re.search(rf'^# RAM {f} ([0-9a-f]+)$',rows,re.M)[1])
        assert len(source)==57344 and len(ram)==4096 and len(rom)==131072
        physical=rom+ram
        images=bytearray(0x40000)
        images[:len(physical)]=physical
        for lo in range(33):
            for hi in range(33):
                a=(0x3000+lo*64+hi)*16
                images[a:a+8]=physical[4096*lo+0xfd0:4096*lo+0xfd8]
                images[a+8:a+16]=physical[4096*hi+0xfd8:4096*hi+0xfe0]
        reference=b''.join(rgb_palette[p] for p in source)
        diff={i:sum(reference[j:j+3]!=pixels[j:j+3] for j in range(0,len(reference),3))
              for i,pixels in refs.items()}
        row=results[f]={'nearest_reference_field':min(diff,key=diff.get),'reference_mismatches':min(diff.values())}
        assert row['reference_mismatches']==0, diff
        print('reference',f,row,flush=True)
        for mode in ('debug','release'):
            root=release if mode=='release' and release is not None else out
            row[mode]=check(root/mode/'link/src',[],[(f,geometry)],board=0x8e,inspect_frame=inspect_plans({f:source},images))[f]
            print('reconstruction',f,mode,row[mode]['reconstructed_mismatches'],flush=True)
        assert all(row[m]['reconstructed_mismatches']==0 for m in ('debug','release'))
    assert len(results)==2
    (out/('bus-pixels.json' if bus else 'slot-pixels.json')).write_text(json.dumps(results,indent=2)+'\n')


def menu():
    from package_exrom1072 import debug_crc
    from check_nes_retail_return1054 import run
    raw=ROM.read_bytes()
    assert debug_crc(raw,OUT,0x8e)==1
    result=run(0x8e,OUT,1,raw=raw,image='/sd2snes/nes-m165.bi3')
    assert result['menu_released'] and result['stage_blocks']==1280
    result['firmware_sha256']={m:hashlib.sha256((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()).hexdigest()
                               for m in ('debug','release')}
    (OUT/'menu.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['restore','pictures','menu'])
    parser.add_argument('slot',type=Path,nargs='?')
    parser.add_argument('--bus',action='store_true')
    args=parser.parse_args()
    if args.action=='restore':
        restore(args.slot)
    elif args.action=='pictures':
        pictures(args.bus)
    else:
        menu()
