# SPDX-License-Identifier: MIT
"""Execute receiver and planner in one Cortex-M4 address space at COMMIT."""
import argparse,binascii,bisect,collections,json,shutil,subprocess
from pathlib import Path
from nes_input_oracle1194 import EarlyOracle
from nes_input_oracle1192 import compiler,BASE
from run_nes_input_arm1192 import RECEIVER,UC_HOOK_CODE,REGS
from probe_nes_planner285 import wire
from elftools.elf.elffile import ELFFile
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR

PROBES=BASE/'probes'
TOOLS=Path(__file__).resolve().parent
def build(src,out,recovery=False):
    out.mkdir(parents=True)
    for path in src.iterdir():
        if path.suffix in ('.h','.inc','.c','.s','.a'):
            shutil.copy2(path,out)
    header=(PROBES/'nes-cart1160/debug/link/src/nes_native165.h').read_text()
    decl=header.split('struct nes_native165 {',1)[1].split('\n};',1)[0]
    (out/'input_layout1200.h').write_text('struct live_input {'+decl+'\n};\n')
    shutil.copyfile(TOOLS/'nes_bridge1200.c',out/'nes_bridge1200.c')
    (out/'layout.ld').write_text('SECTIONS { . = 0x08100000; .text : { *(.text*) *(.rodata*) } . = 0x21000000; .data : { *(.data*) } .bss : { *(.bss*) *(COMMON) } }')
    args=['-mcpu=cortex-m4','-mthumb','-Os','-fno-builtin','-nostdlib','-ffunction-sections','-fdata-sections','-DNES_ROW_CARRY1188','-Wl,--gc-sections,-e,output1200,-u,reset285,-u,load285,-u,cancel1187','-Wl,-T,layout.ld',*sorted(p.name for p in out.glob('*.c')),'stubs.s','libgcc.a','-o','output.elf']
    if recovery:args.insert(0,'-DNES_RECOVERY1200')
    subprocess.run([compiler(),*args],cwd=out,check=True)

def attach(arm,src,out):
    with (out/'output.elf').open('rb') as f:
        elf=ELFFile(f)
        for addr in (0x08100000,0x21000000):arm.uc.mem_map(addr,0x10000)
        for seg in elf.iter_segments():
            if seg['p_type']=='PT_LOAD':arm.uc.mem_write(seg['p_vaddr'],seg.data())
        symbols={s.name:s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
        functions=sorted((s['st_value']&~1,s.name) for s in elf.get_section_by_name('.symtab').iter_symbols()
                         if s['st_info']['type']=='STT_FUNC' and s['st_size'])
    starts=[addr for addr,_ in functions]
    hot=collections.Counter()
    # Count output Thumb instructions with the same block decoder. The input
    # receiver excludes the probe service region above SPI from its counter.
    from unicorn import UC_HOOK_BLOCK
    def count(uc,addr,size,_):
        key=(addr,size)
        if key not in arm.code_cache:
            data=uc.mem_read(addr,size);pos=n=0
            while pos<size:
                n+=1;pos+=4 if data[pos+1]>>3>=29 else 2
            arm.code_cache[key]=n
        arm.insns+=arm.code_cache[key]
        if getattr(arm,'gen',0)==975 and not events:
            hot[functions[bisect.bisect_right(starts,addr)-1][1]]+=arm.code_cache[key]
    arm.uc.hook_add(UC_HOOK_BLOCK,count,begin=0x08100000,end=0x0810ffff)
    def word(name):return int.from_bytes(arm.uc.mem_read(symbols[name],4),'little')
    events=[];payload=bytearray()
    def transaction(uc,addr,size,_):
        if addr==symbols['trace259']&~1:
            if uc.reg_read(REGS[0])!=2:return
            n=word('batch_size285')+8;op='E9'
        else:
            n=uc.reg_read(REGS[1]);p=bytes(uc.mem_read(uc.reg_read(REGS[0]),n))
            assert p[0]==225 and binascii.crc_hqx(p[:-2],65535)==int.from_bytes(p[-2:],'big')
            payload.extend(p);op='E1';uc.reg_write(REGS[0],1)
        start=arm.now();arm.bus_cycles+=13+256*n
        events.append([op,n,start,arm.now(),arm.insns])
    for name in ('trace259','io259'):
        at=symbols[name]&~1;arm.uc.hook_add(UC_HOOK_CODE,transaction,begin=at,end=at)
    for name in ('reset285','load285','begin285','begin1187','plan285','seal1187','commit285','ack1187','cancel1187'):
        arm.symbols[name]=symbols[name]
    arm.start=arm.bus_cycles=0;arm.call('reset285',[]);arm.call('cancel1187',[])
    arm.uc.mem_write(symbols['palette285'],(PROBES/'nes-delta231/test07/palette.bin').read_bytes())
    for g in (1,2):
        _,packet=wire(904+g);arm.uc.mem_write(0x20028000,packet)
        assert arm.call('load285',[0x20028000,len(packet)]) and arm.call('begin285',[])
        arm.call('begin1187',[g]);assert arm.call('plan285',[4]) and arm.call('seal1187',[])==2
        if g==1:assert arm.call('commit285',[]);arm.call('ack1187',[])
    boundary=[];marks={}
    for name in ('commit285','ack1187','begin285','begin1187','plan285'):
        pc=symbols[name]&~1
        def mark(uc,addr,size,_,label=name):marks[label]=arm.now()
        arm.uc.hook_add(UC_HOOK_CODE,mark,begin=pc,end=pc)
    pending=[]
    def finished(uc,addr,size,_):
        if not pending or pending[-1]!=addr:return
        pending.pop()
        marks['result']=uc.reg_read(REGS[0])
        assert marks['result'] in (1,2),('output rejected',arm.gen,word('error285'))
        marks['complete']=arm.now()
    return_sites=set()
    def handoff(uc,addr,size,_):
        assert uc.reg_read(REGS[0])==RECEIVER
        if arm.index!=len(arm.blocks) or arm.commit_d2 is None:return
        resume=uc.reg_read(UC_ARM_REG_LR)&~1
        pending.append(resume)
        if resume not in return_sites:
            arm.uc.hook_add(UC_HOOK_CODE,finished,begin=resume,end=resume)
            return_sites.add(resume)
        boundary.append(arm.now());uc.reg_write(REGS[1],arm.gen-904)
        uc.reg_write(UC_ARM_REG_PC,symbols['output1200']|1)
    at=arm.symbols['nes_native165_consumed']&~1
    arm.uc.hook_add(UC_HOOK_CODE,handoff,begin=at,end=at)
    wire_ref=(src/'warm-wire.bin').read_bytes();offset=0
    plan_ref=(src/'plans.bin').read_bytes();pos=0
    for _ in range(2):pos+=2+int.from_bytes(plan_ref[pos:pos+2],'little')
    video=(src/'videos.bin').read_bytes()
    video_size=len(video)//71
    assert len(video)==video_size*71
    last_full=False
    receive=arm.request
    def request(req):
        nonlocal offset,pos,last_full
        payload.clear();events.clear();boundary.clear();marks.clear()
        expect_full=req.get('previous_cold',False) and not last_full
        if expect_full:arm.call('cancel1187',[])
        reply=receive(req)
        if req.get('fault'):
            assert not events and not boundary and reply['commit_d2'] is None
            # Exercise the actual sender's cancellation and the dispatch code
            # used to select the existing full update on the next generation.
            arm.call('cancel1187',[]);arm.call('begin1187',[req['gen']-904])
            assert arm.call('seal1187',[])==2 and not payload
            reply['full_required']=True
            return reply
        if req.get('final_only'):
            assert not events and not boundary and reply['e0']<=reply['ea']<=reply['rearm']
            # The final checked retirement has no successor planner call.
            assert arm.call('commit285',[])
            arm.call('ack1187',[])
            reply['last_history_retired']=True
            return reply
        g=req['gen']
        assert len(boundary)==1 and events,(g,boundary,events,word('error285'))
        last_full=marks['result']==2
        assert expect_full==last_full
        if last_full:
            assert not payload and not any(e[0]=='E1' for e in events)
            while offset<len(wire_ref) and int.from_bytes(wire_ref[offset+9:offset+11],'little')==g-904:
                offset+=19+wire_ref[offset+13]
        else:
            assert payload and wire_ref[offset:offset+len(payload)]==payload,g
            offset+=len(payload)
        size=word('output_size285');expected=int.from_bytes(plan_ref[pos:pos+2],'little')
        assert expected==size and bytes(arm.uc.mem_read(symbols['output285'],size))==plan_ref[pos+2:pos+2+size],g
        pos+=2+size
        v=(g-905)*video_size
        assert bytes(arm.uc.mem_read(symbols['video285'],video_size))==video[v:v+video_size],('video',g)
        if g==975:assert pos==len(plan_ref) and offset==len(wire_ref)
        assert not pending and 'complete' in marks
        if g==975:reply['pre_first_functions']=dict(hot.most_common())
        reply.update(full_required=last_full,output_marks=dict(marks),planner_start=boundary[0],output_events=list(events),first_output=events[0][2])
        return reply
    arm.request=request

def run(src,out):
    build(src,out)
    directory=PROBES/'nes-input1195'
    rtl=PROBES/'nes-tail1199-rtl01'
    arm=EarlyOracle(directory/'linked-arm01',PROBES/'nes-board1194/late08/blocks0.txt',build=False,production=directory/'link01/candidate/image.elf',capture_profile=rtl/'capture-ready0.txt')
    attach(arm,src,out)
    with (out/'schedule.jsonl').open('w') as log:
        for row in (PROBES/'nes-consumer1196/phase1/arm-timeline.jsonl').read_text().splitlines()[:-1]:
            req=json.loads(row)['request']
            reply=arm.request(req)
            log.write(json.dumps(dict(gen=req['gen'],commit=reply['planner_start'],end=reply['exit_clock'],events=reply['output_events'],marks=reply['output_marks'],functions=reply.get('pre_first_functions',{})))+'\n');log.flush()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src',type=Path);parser.add_argument('out',type=Path)
    a=parser.parse_args();run(a.src.resolve(),a.out.resolve())
