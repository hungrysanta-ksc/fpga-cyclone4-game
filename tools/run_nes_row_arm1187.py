# SPDX-License-Identifier: MIT
"""Cross-check the actual M4 planner's E1 transactions against the native run."""
import argparse
import json
import bisect
import re
import collections
import binascii
from pathlib import Path
import probe_nes_planner285 as m4
from unicorn import UC_HOOK_CODE,UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_PC,UC_ARM_REG_LR
from measure_nes_aperture1164 import ROOT


def run(source,out,carry=False,early_e1=False,fast_crc=False,word_map=False,tail_profile=False,raw_planes=False):
    out.mkdir()
    p=ROOT/"tools/nes_row_emit1187.c"
    defines=(["NES_ROW_FLUSH1198"] if early_e1 else [])+(["NES_ROW_CRC1198"] if fast_crc else [])+(["NES_ROW_WORD1198"] if word_map else [])
    if raw_planes:defines.append('NES_RAW1199')
    m4.build(out,extension=p,carry1188=carry,defines=defines,debug=tail_profile,roots=("begin1187","seal1187","ack1187","cancel1187"))
    arm=m4.Planner(out/"planner.elf",None)
    arm.uc.hook_del(arm.instruction_hook)
    stream=bytearray()
    events=[]
    milestones=[]
    videos=bytearray();plans=bytearray()
    insns=0
    g=0
    # Count decoded Thumb instructions in the executed translation blocks.
    # This is an instruction budget, including predicated instructions.
    listing=(out/"objdump.log").read_text()
    addrs=sorted(int(v,16) for v in re.findall(r"^\s*([0-9a-f]+):\s+[0-9a-f]{4}\s",listing,re.M))
    table={}
    last_word=collections.Counter();last_change=collections.Counter();profiles=[]
    functions=[(int(at,16),name) for at,name in re.findall(r'^([0-9a-f]+) <([^>]+)>:',listing,re.M)]
    starts=[f[0] for f in functions]
    old=(ROOT.parent/'probes/nes-delta231/test07/frame973.metadata').read_bytes()
    new=(ROOT.parent/'probes/nes-delta231/test07/frame975.metadata').read_bytes()
    changed={a for a in range(4096) if old[a]!=new[a]}
    def profile(kind):
        if not tail_profile or g!=71:return
        result={'kind':kind,'instructions':insns}
        for name,counts in (('after_last_word',last_word),('after_last_change',last_change)):
            owners=collections.Counter()
            for pc,count in counts.items():owners[functions[bisect.bisect_right(starts,pc)-1][1]]+=count
            result[name]={'instructions':sum(counts.values()),'functions':dict(owners.most_common()),'blocks':counts.most_common(40)}
        profiles.append(result)
    def block(uc,address,size,user):
        nonlocal insns
        if address not in table:
            table[address]=(size,bisect.bisect_left(addrs,address+size)-bisect.bisect_left(addrs,address))
        old,count=table[address]
        if old!=size:count=bisect.bisect_left(addrs,address+size)-bisect.bisect_left(addrs,address)
        insns+=count
        if tail_profile and g==71:
            last_word[address]+=count;last_change[address]+=count
    def batch(uc,address,size,user):
        if uc.reg_read(UC_ARM_REG_R0)==2:
            profile('E9')
            events.append([g,insns,"E9",arm.word("batch_size285")+8,uc.reg_read(UC_ARM_REG_R1)])
    ip=arm.symbols["trace259"]&~1
    arm.uc.hook_add(UC_HOOK_CODE,batch,begin=ip,end=ip)
    arm.uc.hook_add(UC_HOOK_BLOCK,block,begin=0x08000000,end=0x0800ffef)
    def io(uc,address,size,user):
        at=uc.reg_read(UC_ARM_REG_R0);n=uc.reg_read(UC_ARM_REG_R1)
        events.append([g,insns,"E1",n,0])
        profile('E1')
        stream.extend(uc.mem_read(at,n))
        uc.reg_write(UC_ARM_REG_R0,1);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    ip=arm.symbols["io259"]&~1
    arm.uc.hook_add(UC_HOOK_CODE,io,begin=ip,end=ip)
    def slot(uc,address,size,user):
        at=uc.reg_read(UC_ARM_REG_R0);word=uc.reg_read(UC_ARM_REG_R1)
        milestones.append([g,insns,"slot",at,word])
        if tail_profile and g==71:
            last_word.clear()
            if at in changed or at+1 in changed:last_change.clear()
    ip=arm.symbols["slot1187"]&~1
    arm.uc.hook_add(UC_HOOK_CODE,slot,begin=ip,end=ip)
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x0800fff0,end=0x0800fff1)
    arm.call("reset285",[]);arm.call("cancel1187",[])
    d=ROOT.parent/"probes/nes-delta231/test07"
    arm.uc.mem_write(arm.symbols["palette285"],(d/"palette.bin").read_bytes())
    packets=collections.defaultdict(bytes)
    src=(source/"wire.bin").read_bytes()
    while src:
        n=19+src[13];packets[int.from_bytes(src[9:11],"little")]+=src[:n];src=src[n:]
    for g in range(1,72):
        _,rec=m4.wire(904+g)
        arm.uc.mem_write(0x20028000,rec);assert arm.call("load285",[0x20028000,len(rec)])==1
        assert arm.call("begin285",[])==1
        insns=0
        arm.call("begin1187",[g]);before=len(stream)
        assert arm.call("plan285",[4])==1
        assert arm.call("seal1187",[])==(2 if g<=2 else 1)
        actual=bytes(stream[before:]);expected=b"" if g<=2 else packets[g]
        if not early_e1:
            assert actual==expected,g
        else:
            def decode(data):
                present=bool(data);payload=bytearray();ordinal=0;closed=False
                while data:
                    size=19+data[13];packet=data[:size];data=data[size:]
                    assert len(packet)==size and not closed
                    assert binascii.crc_hqx(packet[:-2],65535)==int.from_bytes(packet[-2:],"big")
                    assert int.from_bytes(packet[9:11],"little")==g
                    assert int.from_bytes(packet[11:13],"little")==ordinal
                    assert packet[13]%3==0
                    ordinal+=packet[13]//3;payload.extend(packet[17:-2]);closed=bool(packet[16])
                assert closed==present
                return payload
            assert decode(actual)==decode(expected),g
        milestones.append([g,insns,"seal_done",len(actual),0])
        videos.extend(arm.uc.mem_read(arm.symbols['video285'],arm.call('layout285',[4])))
        size=arm.word('output_size285');plans.extend(size.to_bytes(2,'little'))
        plans.extend(arm.uc.mem_read(arm.symbols['output285'],size))
        assert arm.call("commit285",[])==1
        arm.call("ack1187",[])
    (out/"events.json").write_text(json.dumps(events))
    (out/"warm-wire.bin").write_bytes(stream)
    (out/"milestones.json").write_text(json.dumps(milestones))
    (out/'videos.bin').write_bytes(videos);(out/'plans.bin').write_bytes(plans)
    if tail_profile:(out/'tail-profile.json').write_text(json.dumps(profiles,indent=2))
    arm.call("cancel1187",[]);arm.call("begin1187",[72])
    assert arm.call("seal1187",[])==2,"STOP must require full update"
    print("M4 slot callbacks and inherited changes checked on 69 warm generations:",len(stream),"wire bytes")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--carry",action="store_true")
    p.add_argument("--early-e1",action="store_true")
    p.add_argument("--fast-crc",action="store_true")
    p.add_argument("--word-map",action="store_true")
    p.add_argument("--tail-profile",action="store_true")
    p.add_argument("--raw-planes",action="store_true")
    a=p.parse_args();run(a.source,a.out,a.carry,a.early_e1,a.fast_crc,a.word_map,a.tail_profile,a.raw_planes)
