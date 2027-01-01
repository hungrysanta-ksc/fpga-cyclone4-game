# SPDX-License-Identifier: MIT
"""Replay the actual RTL SPI73 packets through the linked debug startup."""
from boot_fps1481 import BASE,OUT,TRIAL,KEYS
from targets_cart1457 import Machine,fat16,route
from nes_library1458 import rom
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_LR,UC_ARM_REG_PC
import json,re,sys

def packets(folder):
    log=(folder/'simulation.log').read_text(errors='replace')
    assert 'PASS STATUS MENU DMA RESET' in log and 'TRACE 018001d0018001' in log
    rx=[bytes.fromhex(x) for x in re.findall(r'STATUS stage=.. rx=([0-9a-f]{14})',log)]
    assert len(rx)==6
    return rx

def startup(src,board,rx,resume):
    m=Machine(src,fat16())
    calls=[]
    def hook(u,pc,size,name):
        ret=1
        if name=='nes_rom_spi_transfer':
            tx=bytes(u.mem_read(u.reg_read(UC_ARM_REG_R1),8))
            assert tx[0] in (0x70,0x73) and not any(tx[1:])
            if tx[0]==0x70:
                body=bytes.fromhex('e5000000000001')
            else:
                body=rx[min(calls.count(0x73)+1,3)]
            calls.append(tx[0])
            u.mem_write(u.reg_read(UC_ARM_REG_R2),bytes(1)+body)
        else:
            calls.append(name)
            if name=='nes_cf86_fail094':ret=0
        u.reg_write(UC_ARM_REG_R0,ret)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    for name in ['boot214_signals','nes_rom_spi_transfer','nes_cf86_fail094','nes_menu_state_resume']:
        address=m.sym[name]&~1
        m.u.hook_add(UC_HOOK_CODE,hook,name,address,address)
    for key,val in [('nes_board_id',board),('native_first165',1),('rendezvous1404',resume)]:
        m.u.mem_write(m.sym[key],bytes([val]))
    ok=m.call('native_boot172.constprop.0')
    return dict(ready=bool(ok),guard=calls.count('nes_cf86_fail094'),
                resume=calls.count('nes_menu_state_resume'),queries=calls.count(0x73))

def run(trial):
    summary={}
    for key,board,crc in [('mn4',0x98,0xdbb3bc30),('m36',0x7c,0xa86bdda9)]:
        raw=rom(crc).read_bytes()
        for edition,root in [(1480,BASE/'edge'),(1481,OUT/TRIAL)]:
            src=root/'debug/link/src'
            assert route(src,raw)==(board,key)
            rx=packets(OUT/trial/f'{edition}-{key}')
            result=startup(src,board,rx,int(key=='mn4'))
            print(edition,key,result,flush=True)
            if edition==1480:
                assert result==dict(ready=False,guard=1,resume=0,queries=1)
            else:
                assert result==dict(ready=True,guard=0,resume=int(key=='mn4'),queries=3)
                assert startup(BASE/'edge/debug/link/src',board,rx,int(key=='mn4'))==result
                for byte in [0,6]:
                    bad=rx.copy()
                    data=bytearray(rx[1]);data[byte]^=1;bad[1]=bytes(data)
                    assert startup(src,board,bad,0)==dict(ready=False,guard=1,resume=0,queries=1)
            summary[f'{edition}-{key}']=dict(result,spi73=[s.hex() for s in rx])
    (OUT/'startup.json').write_text(json.dumps(summary,indent=2))

def replay():
    import shutil
    from unittest.mock import patch
    import check_fps1480 as test
    import check_review1468 as review
    with patch.object(test,'OUT',OUT):
        for key in KEYS:
            # Same pinned inputs and 1480 release output as the unchanged retail image.
            for prev,next_trial in [('old','old'),('edge',TRIAL)]:
                shutil.copyfile(BASE/f'{prev}-{key}-release.json',OUT/f'{next_trial}-{key}-release.json')
            test.check(key,TRIAL,'debug')
    with patch.object(review,'OUT',OUT):
        review.check(TRIAL,'debug')

if __name__=='__main__':
    if sys.argv[1]=='replay':replay()
    else:run(sys.argv[1])
