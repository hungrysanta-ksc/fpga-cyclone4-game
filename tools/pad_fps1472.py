# SPDX-License-Identifier: MIT
"""Use actual menu bytes from each installed receiver, with fixture mailbox only."""
from rtl_fps1472 import OUT,BASE
from board_fps1471 import REMAIN,REVIEW
from package_fps1470 import REWORK,KEYS
from prepare_cart1467 import client,read
from targets_cart1457 import route
from nes_library1458 import rom
from check_ff3_menu_cpu import run_case
from test_menu1092 import MESEN
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import json,sys

def source(k):
    if k in REMAIN+['vrc6','sh2u']:
        fit=BASE/('vrc6/hitfit' if k=='vrc6' else 'sh2u/retimed' if k=='sh2u' else k+'/fit')
    elif k in KEYS+['v47']:fit=BASE.parent/'nes-window1470'/REWORK.get(k,(k+'/fit',))[0]
    elif k in ('v26','mxr'):fit=REVIEW/k/'fit'
    elif k in ('cool','m5u'):fit=BASE.parent/'nes-window1466'/k/'fit'
    else:fit=BASE.parent/'nes-window1467'/k/'fit'
    return fit/'inputs'

def audit(k):
    f=source(k)
    t=read(client(k))
    assert read(f)==t,k
    assert t.count(bytes.fromhex('48894040d009a900008f123c7e6860af123c7e1a2903008f123c7e890200d00a68482940400a030183016860'))==1
    assert t.count(b'\x68\x20'+(0x8000+t.index(bytes.fromhex('48894040'))).to_bytes(2,'little')+b'\x8d\x02\x60')==1
    pad=(f/'nes_game_pad150.sv').read_text()
    assert 'snes_buttons[13],snes_buttons[15],snes_buttons[7]' in pad
    v=(f/'rtl/nes.v').read_text()
    svc=(f/'nes_rom_service.sv').read_text()
    slot=next(l for l in v.splitlines() if 'assign native_fill_slot=' in l)
    return dict(client=sha256(t).hexdigest(),slot=slot,local_cpu="cpumem_addr[21:18]==4'he" in svc,
                pad=sha256(pad.encode()).hexdigest())

def test(k):
    root=OUT/'turbo'/k
    root.mkdir(exist_ok=True,parents=True)
    t=read(client(k))
    image=bytearray(t+b'\xff'*(32768-len(t)))
    image[0x7fc0:0x7fe0]=b'FIRE TEST'.ljust(21,b' ')+bytes.fromhex('20 00 05 00 01 00 00 00 00 ff ff')
    image[0x7ffc:0x7ffe]=b'\x00\x80'
    (root/'sink165.sfc').write_bytes(image)
    (root/'menu-labels.json').write_text('{"input":0,"ordinary":0}')
    raw=run_case(root,MESEN,'turbo',shoulders=True)
    (root/'result.log').write_bytes(raw)
    return next(l for l in raw.decode(errors='replace').splitlines() if l.startswith('PASS '))

if __name__=='__main__':
    data={}
    for k in sorted(set(json.loads((BASE/'trial/selectors.json').read_bytes()).values())):
        data[k]=audit(k)
    assert len(data)==42
    examples={v['client']:k for k,v in data.items()}
    print(len(examples),flush=True)
    if 'test' in sys.argv:
        with ThreadPoolExecutor(3) as pool:
            results=dict(zip(examples,pool.map(test,examples.values())))
        for v in data.values():v['turbo']=results[v['client']]
    for crc in (0x680b27f3,0x7aabbb0c,0x7c1cf5fe):
        chip,key=route(BASE/'trial/release/link/src',rom(crc).read_bytes())
        data[key].setdefault('tested_rom',[]).append([chip,hex(crc)])
    (OUT/'boards.json').write_text(json.dumps(data,indent=2))
