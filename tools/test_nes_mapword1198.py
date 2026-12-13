# SPDX-License-Identifier: MIT
"""Check aligned/odd map callbacks against a byte oracle on the actual M4 ELF."""
import argparse
import binascii
import json
import random
from pathlib import Path
from probe_nes_planner285 import Planner
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_PC, UC_ARM_REG_LR


def run(elf):
    arm=Planner(elf,None)
    arm.uc.hook_del(arm.instruction_hook)
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x0800fff0,end=0x0800fff1)
    packets=[]
    reject=False
    def io(uc,address,size,user):
        at=uc.reg_read(UC_ARM_REG_R0);n=uc.reg_read(UC_ARM_REG_R1)
        packets.append(bytes(uc.mem_read(at,n)))
        uc.reg_write(UC_ARM_REG_R0,int(not reject));uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    pc=arm.symbols['io259']&~1
    arm.uc.hook_add(UC_HOOK_CODE,io,begin=pc,end=pc)
    arm.call('reset285',[])
    arm.uc.mem_write(arm.symbols['dirty285'],bytes(arm.call('layout285',[6])))
    rng=random.Random(1198);words=0
    for case in range(64):
        history=rng.randbytes(4096)
        arm.uc.mem_write(arm.symbols['history'],history*2)
        arm.uc.mem_write(arm.symbols['valid'],b'\1\1')
        arm.call('begin1187',[80+case]);packets.clear()
        addresses=[0,7,4094]+[32+j*128+(case%2) for j in range(16)]
        expected=bytearray();visited=bytearray(512)
        for at in addresses:
            value=int.from_bytes(history[at:at+2],'little') if words%4==0 else rng.randrange(65536)
            arm.call('slot1187',[at,value]);words+=1
            for lane in range(2):
                address=at+lane;byte=(value>>(8*lane))&255
                visited[address//8]|=1<<(address%8)
                if byte!=history[address]:expected+=address.to_bytes(2,'little')+bytes([byte])
        assert bytes(arm.uc.mem_read(arm.symbols['visited'],512))==visited
        assert arm.call('seal1187',[])==1
        payload=bytearray()
        for packet in packets:
            assert binascii.crc_hqx(packet[:-2],65535)==int.from_bytes(packet[-2:],'big')
            payload+=packet[17:-2]
        assert payload==expected and packets[-1][16]==1
    reject=True
    arm.call('begin1187',[200]);arm.call('slot1187',[0,history[0]^255])
    assert arm.call('seal1187',[])==0
    arm.call('cancel1187',[]);arm.call('begin1187',[201]);before=len(packets)
    assert arm.call('seal1187',[])==2 and len(packets)==before
    return dict(words=words,cases=64,odd_and_cross_visited_byte=True,failed_send_requires_full=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference',type=Path);parser.add_argument('candidate',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result={name:run(getattr(args,name)) for name in ('reference','candidate')}
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
