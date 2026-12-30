# SPDX-License-Identifier: MIT
"""Run both linked menu selectors and port real old-format saves through scratch FAT volumes."""
from unittest.mock import patch
from struct import unpack_from
from zlib import crc32
from pathlib import Path
import json
import sys
import traceback

from boards1458 import ARM, PREV, MODES, OUT, NAMES
import targets_cart1457 as routes
import saves1458_slots as files
import saves1458_test as banks


def targets():
    with patch.multiple(routes,ARM=ARM,OUT=OUT):
        routes.main()
    before=json.loads((PREV/'targets.json').read_bytes())
    active=json.loads((OUT/'targets.json').read_bytes())
    assert active==before and set(active['boards'])==NAMES
    print('PASS menu',active['accepted'],active['unsupported'])


def archived():
    subjects=[('32e1c19b','nes7'),('4be84aa7','test'),('e0b5fb0c','nes8'),('5106b981','nes9'),
              ('a1e48d00','nes9'),('c55017c6','nes7'),('bc1f179e','nes6'),('f0bb7202','test')]
    bad=[]
    for mode in MODES:
        found={}
        for key,folder in subjects:
            try:
                found[key]=files.run(mode,key,folder)
                print('PASS',mode,key,found[key]['payload'],flush=True)
            except Exception:
                traceback.print_exc()
                bad.append((key,mode))
        (OUT/'saves'/f'{mode}-archived.json').write_text(json.dumps(found,indent=2)+'\n')
    assert not bad,bad


def battery():
    # Mount a byte-for-byte copy of the supplied DQ4 SRAM as the old 0b.
    data=(Path.home()/'Downloads/9ac62bb9-100000-0b-Dragon Que.nsv').read_bytes()
    assert unpack_from('<7I',data)==(0x5353454e,1,banks.GAME,1048576,0,8192,4)
    assert unpack_from('<II',data,28)==(crc32(data[36:]),crc32(data[:32]))
    title=banks.ORIGINAL
    for mode in MODES:
        disk=banks.fat16()
        def transfer(root,write=False,alter=False):
            m=banks.Bank(root/mode,disk,banks.GAME,title)
            body=bytearray(data[36:])
            if alter:
                body[-1]^=1
            if write:
                m.battery[:]=body
            assert m.call('nes_menu_state_io',0,int(not write),live=True)==1
            if not write:
                assert not m.writes and m.battery==body
            assert m.call('nes_menu_state_resume')==1
        transfer(PREV/'candidate',True,True)
        transfer(PREV/'candidate',True)
        old=banks.directory(disk)
        pos=old[banks.legacy(0,'b',True)]
        assert disk[pos+36:pos+len(data)]==data[36:]
        disk[pos:pos+36]=data[:36]
        transfer(ARM)
        transfer(ARM,True,True)
        transfer(ARM,True)
        transfer(ARM)
        new=banks.directory(disk)
        for side,seq in [('a',5),('b',6)]:
            path=banks.expect(Path(title).name,0,side)
            assert unpack_from('<I',disk,new[path]+24)[0]==seq
        assert disk[pos:pos+len(data)]==data and len(new)==len(old)+2
        disk[new[path]+36]^=1
        transfer(ARM,alter=True)
        row=dict(legacy_generation=4,bytes=len(data)-36,latest=6,damaged_latest_recovered=5)
        (OUT/'saves'/f'{mode}-battery.json').write_text(json.dumps(row,indent=2)+'\n')
        print('PASS',mode,'battery',flush=True)


def akuma():
    rom='Akumajou Densetsu.nes'
    d=Path.home()/'Downloads'
    assert (d/rom).read_bytes()==(d/'test'/rom).read_bytes()
    for mode in MODES:
        row=files.run(mode,'871fd397','test')
        assert row['previous']==4 and row['latest']==5 and row['payload']==21264
        (OUT/'saves'/f'{mode}-akuma.json').write_text(json.dumps(row,indent=2)+'\n')
        print(mode,row,flush=True)


if __name__=='__main__':
    for task in sys.argv[1:] or ['targets','archived','battery','akuma']:
        {'targets':targets,'archived':archived,'battery':battery,'akuma':akuma}[task]()
