# SPDX-License-Identifier: MIT
"""ARM/SPI calendar after the previous sealed output frees its wire and CPU.

Absolute SNES master-clock inputs: start (old bus/CPU free), ack (old SNES
final ACK visible), capture (new capture complete). The board responses and
board service/tick callbacks are modeled; receiver, guard, wait634 and
retirement routines execute original linked Cortex-M4 instructions.
"""
import argparse
import binascii
import collections
import json
import math
import struct
import subprocess
from pathlib import Path
from stage_nes_borrow1192 import stage
from run_nes_input_arm1192 import (BASE,D1,ELF,RECEIVER,RETURN,SPI,Receiver,REGS,
                                   crc,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_PC)
from unicorn import UC_HOOK_MEM_READ

CLOCK = 21477272
ARM_HZ = 84000000
SOURCE_NS = 46.934
TICKS = SPI-16
SERVICE = SPI-8
SOURCE = Path(__file__).with_name('nes_borrow1192.c')


def compiler():
    return BASE/'.tools/arm-gnu-toolchain-13.3.rel1/arm-gnu-toolchain-13.3.rel1-mingw-w64-i686-arm-none-eabi/bin/arm-none-eabi-gcc.exe'


def wrapper(out, cpu, production=None):
    out.mkdir(parents=True,exist_ok=True)
    src=ELF.parent.parent
    image=out/'borrow.elf'
    from elftools.elf.elffile import ELFFile
    with (production or ELF).open('rb') as f:
        e=ELFFile(f)
        symbols={s.name:s['st_value'] for s in e.get_section_by_name('.symtab').iter_symbols()
                 if s['st_info']['bind'] in ('STB_GLOBAL','STB_WEAK') and s['st_value']}
        if production:
            current_file=None
            for sym in e.get_section_by_name('.symtab').iter_symbols():
                if sym['st_info']['type']=='STT_FILE':
                    current_file=sym.name
                if current_file=='nes_native_runtime165.c' and sym.name in ('guard','transfer','wait634'):
                    alias='wait634' if sym.name=='wait634' else 'runtime_'+sym.name
                    symbols[alias]=sym['st_value']|1
            assert 'runtime_guard' in symbols and 'runtime_transfer' in symbols and 'wait634' in symbols
    symbols.update(board_wire=SPI|1,board_ticks=TICKS|1,board_service=SERVICE|1)
    layout=out/'borrow.ld'
    imports=[f'PROVIDE({n} = 0x{v:x});' for n,v in symbols.items() if n.isidentifier()]
    layout.write_text('SECTIONS { . = 0x08050000; .text : { *(.text*) *(.rodata*) } }\n'+'\n'.join(imports))
    stage(src,out/'runtime1192.c')
    command=[str(compiler()),'-mcpu=cortex-m4','-mthumb','-Os','-Wall','-Werror','-nostdlib',
             '-ffunction-sections','-fdata-sections','-fno-builtin','-I',str(out.resolve()),'-I',str(src),
             str(SOURCE),'-Wl,--gc-sections,-u,setup1192,-e,receive1192','-Wl,-T,'+str(layout),
             '-o',str(image)]
    if production: command.insert(1,'-DLINKED1192')
    result=subprocess.run(command,capture_output=True)
    if result.returncode: raise RuntimeError(result.stderr.decode(errors='replace'))
    return image


class Oracle(Receiver):
    def __init__(self,out,blocks_path,build=True,production=None):
        super().__init__(production or ELF)
        from elftools.elf.elffile import ELFFile
        image=wrapper(out,self,production) if build else out/'borrow.elf'
        with image.open('rb') as f:
            e=ELFFile(f)
            for sec in e.iter_sections():
                if sec.name=='.text': self.uc.mem_write(sec['sh_addr'],sec.data())
            self.symbols.update({s.name:s['st_value'] for s in e.get_section_by_name('.symtab').iter_symbols()
                                 if s.name in ('setup1192','receive1192')})
        self.old_plans=collections.Counter()
        plan_events=BASE/'probes/nes-row1188/arm01/events.json'
        for gen,_,op,_,_ in json.loads(plan_events.read_text()):
            if op=='E9': self.old_plans[gen+904]+=1
        self.data=collections.defaultdict(list)
        for line in D1.read_text().splitlines():
            g,i,data=line.split(); self.data[int(g)].append(bytes.fromhex(data))
        self.gaps=collections.defaultdict(list)
        for line in Path(blocks_path).read_text().splitlines():
            z=list(map(int,line.split()))
            self.gaps[z[0]].append(math.ceil((z[5]-z[4])*SOURCE_NS*CLOCK/1e9))
        for name,addr in [('board_ticks',TICKS),('board_service',SERVICE)]:
            self.uc.mem_write(addr,b'\x70\x47')
            def api(uc,at,size,userdata):
                accepted = not (at==SERVICE and self.spoil=='stop' and self.index>=3)
                uc.reg_write(UC_ARM_REG_R0,int(accepted))
                uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
            from unicorn import UC_HOOK_CODE
            self.uc.hook_add(UC_HOOK_CODE,api,begin=addr,end=addr)
        def cycle(uc,access,address,size,value,user):
            uc.mem_write(address,struct.pack('<I',((self.insns*3)+self.bus_cycles)&0xffffffff))
        self.uc.hook_add(UC_HOOK_MEM_READ,cycle,begin=0xe0001004,end=0xe0001007)
        self.uc.mem_write(self.symbols['nes_cost471_available'],struct.pack('<I',1))

    def now(self):
        return self.start+((self.insns*3+self.bus_cycles)*CLOCK+ARM_HZ-1)//ARM_HZ

    def status(self):
        ready=(self.index<len(self.blocks) and self.now()>=self.ready and
               (self.index<len(self.blocks)-1 or self.prepared))
        length=len(self.blocks[self.index]) if ready else 0
        flags=int(ready) | (2 if self.index==len(self.blocks)-1 and not self.prepared else 0)
        body=b'\xd6'+bytes([flags])+struct.pack('>HH',self.token,length)
        return b'\0'+body+bytes([crc(body,8)])

    def transfer(self,uc,addr,size,userdata):
        _,txptr,rxptr,n=(uc.reg_read(r) for r in REGS)
        tx=bytes(uc.mem_read(txptr,n))
        op=tx[0]
        begin=self.now()
        last=self.index
        if op in (0xe0,0xe1,0xea,0xe8):
            resp=bytearray(n)
            if op==0xe0:
                assert n==20
                first=self.groups and self.fence_end is None
                done=begin >= (self.op3 if first else self.old_ack)
                sent=1 if first or not self.groups else 2
                status=1 if sent==1 else 0
                resp[1]=0xf7;resp[2]=2 if done else 1
                resp[4]=sent;resp[6]=sent-int(not done)
                if done:
                    resp[7:19]=bytes([status,3 if sent==1 else 7,0,0,self.old_gen&255,self.old_gen>>8,
                                      0,0,self.old_gen&255,self.old_gen>>8,0x65,0x9a])
                    if self.spoil=='identity': resp[15]^=1
                resp[19]=crc(resp[1:19],8)
            elif op==0xe1:
                assert self.groups and self.op3_e0 and n==19 and tx[1]==7
                assert int.from_bytes(tx[-2:],'big')==binascii.crc_hqx(tx[:-2],65535)
            elif op==0xea:
                assert n==7 and tx[1:3]==self.old_gen.to_bytes(2,'little') and tx[4]==self.old_tiles and crc(tx[:5],8)==tx[5]
                assert self.e0 is not None
            else:
                assert n==20 and self.ea is not None
                resp[1:4]=bytes([0xd7,4,1]);resp[19]=crc(resp[1:19],8) ^ int(self.spoil=='rearm_crc')
            uc.mem_write(rxptr,bytes(resp))
            uc.reg_write(UC_ARM_REG_R0,1);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        else:
            if op==0xd1: assert self.now()>=self.ready
            if op==0xd3: assert self.rearm is not None
            super().transfer(uc,addr,size,userdata)
        # Match rows1189 SPI setup=200 ns, hold=200 ns, SS high=2 us,
        # SPI half-period=192 ns; round up to whole ARM cycles.
        self.bus_cycles+=math.ceil((2400+n*3072)*ARM_HZ/1e9)
        end=self.now()
        self.trace.append([f'{op:02X}',begin,end,last,n])
        if op==0xe0:
            if self.groups and self.fence_end is None:
                if begin>=self.op3: self.op3_e0=end
            elif begin>=self.old_ack:
                self.e0=end
        if op==0xe1:
            self.fence_end=end
            # SNES needs the same elapsed service after the descriptor arrives.
            self.old_ack=self.op7+max(0,end-self.op3_end)
        if op==0xea: self.ea=end
        if op==0xe8: self.rearm=end;self.retired=True
        if op==0xd2:
            if self.index==len(self.blocks)-1: self.end_d2=end
            elif self.index==len(self.blocks): self.commit_d2=end
            else: self.ready=end+self.gap[self.index]
        if op==0xd3:
            self.d3=end
            # Last RTL gap measured from END D2 includes the 8B D3 command.
            d3_span=end-begin
            self.ready=end+max(0,self.gap[-1]-d3_span)

    def expected_blocks(self,req):
        return 17

    def first_ready(self,req):
        return int(req['capture']) + self.gap[0]

    def first_token(self,req):
        return (req['gen']-905)*17

    def request(self,req):
        self.gen=req['gen']
        final_only=req.get('final_only',False)
        self.blocks=[] if final_only else self.data[self.gen]
        self.gap=[0] if final_only else self.gaps[self.gen]
        if not final_only: assert len(self.blocks)==len(self.gap)==self.expected_blocks(req),(self.gen,len(self.gap))
        self.groups=req.get('reservations',[])
        self.op3_e0=self.fence_end=None
        if self.groups:
            assert len(self.groups)==2
            (self.op3,self.op3_end),(self.op7,self.op7_end)=self.groups
            assert self.op3<=self.op3_end<=self.op7<=self.op7_end
        self.token=self.first_token(req)
        self.index=0;self.prepared=self.retired=False
        self.start=int(req['start']);self.old_ack=int(req['ack'])
        self.old_gen=self.gen-905;self.old_tiles=req.get('old_tiles',self.old_plans[self.gen-1])
        self.ready=self.first_ready(req)
        self.e0=self.ea=self.rearm=self.d3=None
        self.end_d2=self.commit_d2=None
        self.trace=[];self.bus_cycles=0;self.spoil=req.get('fault')
        self.call('nes_native165_reset',[RECEIVER])
        self.call('setup1192',[self.old_gen,self.old_tiles,int(req['borrow'])])
        success=self.call('receive1192',[int(bool(self.groups)),int(final_only)])
        if self.spoil:
            assert success==0 and self.d3 is None
        else:
            assert success and self.index==len(self.blocks),(req,self.trace[-8:],self.index,self.events[-5:])
            assert self.old_ack<=self.e0<=self.ea<=self.rearm<=self.now()
            if not final_only: assert self.rearm<=self.d3<=self.commit_d2<=self.now()
        res=dict(gen=self.gen,e0=self.e0,ea=self.ea,rearm=self.rearm,first_ready=self.first_ready(req),
                 end_d2=self.end_d2,commit_d2=self.commit_d2,commit=self.now() if success and not final_only else None,exit_clock=self.now(),insns=self.insns,
                 early_blocks=sum(op=='D2' and e<=self.old_ack for op,b,e,i,n in self.trace),
                 before_retire=sum(op=='D2' and self.ea is not None and e<=self.ea for op,b,e,i,n in self.trace),
                 effective_ack=self.old_ack,op3_e0=self.op3_e0,op7_end=self.fence_end,
                 prior_polls=sum(op=='E0' for op,*_ in self.trace),
                 cmds=len(self.trace),first_input=next((b for op,b,*_ in self.trace if op=='D1'),None),
                 counts=dict(collections.Counter(row[0] for row in self.trace)))
        return res

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('ready',type=Path);p.add_argument('request')
    a=p.parse_args()
    oracle=Oracle(a.out,a.ready)
    print(json.dumps(oracle.request(json.loads(a.request))))
