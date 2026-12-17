# SPDX-License-Identifier: MIT
"""Closed-loop Mesen sink and linked Cortex-M4. Timings are model clocks, not hardware FPS."""
import argparse, csv, json, math, os, subprocess, struct, tempfile
from pathlib import Path
from collections import defaultdict
from hashlib import sha256
from types import SimpleNamespace
from binascii import crc_hqx
from wire_nes_hybrid1275 import (Run, Peer, Receiver, REGS, UC_ARM_REG_R0, UC_ARM_REG_PC,
    UC_ARM_REG_LR, crc, Machine, palette, D1, OLD)
from stage_nes_hybrid1275 import BOARD, OUT
from play_cart1104 import rom
from driver_nes_handoff1231 import profile
from nes_transfer512_rpc import Pipe, K
from test_nes_raw506_joint import MASTER, ARM_HZ, PERIOD, Link

BASE=OUT.parent/'nes-window1276'
MESEN=Path('C:/works/emucap/adapters/mesen2/work/mesen/bin/win-x64/Release/Mesen.exe')
RATIO=MASTER/ARM_HZ
LINE=341*4

def u16(b,i):
    return int.from_bytes(b[i:i+2],'little')

class Bus(Peer):
    def advance(self,now):
        # Match the two 2 KiB banks. Short M4B descriptors consume the
        # paired plane on each low-plane reply. Long plans read both.
        while self.todo or self.flight:
            if self.flight:
                q,payload,done=self.flight
                if done>now:return
                gen,slot,_,kind,_=struct.unpack('<HHHBB',q)
                kind=int(kind==1)
                slot*=len(payload)
                if self.open and (self.open['kind']!=kind or
                        self.open['slot']+len(self.open['data'])!=slot or
                        len(self.open['data'])+len(payload)>2048):
                    self.publish()
                if not self.open:
                    if len(self.jobs)==2:return
                    self.open=dict(kind=kind,slot=slot,gen=gen,data=b'')
                self.open['data']+=payload
                self.flight=None
                self.producer_clock=max(self.producer_clock,done)+math.ceil((2*len(payload)+8)*RATIO)
            if not self.todo:return
            q,arrived,short=self.todo[0]
            gen,slot,_,kind,mask=struct.unpack('<HHHBB',q)
            if arrived>now:return
            self.todo.pop(0)
            if kind==3:
                if self.open:self.publish()
                self.end=True
                continue
            size=32 if kind==1 else 16
            payload=self.tilebytes[gen,int(kind==1),slot*size]
            t=max(arrived,self.producer_clock)
            if kind!=2:
                for _ in range(mask.bit_count()*(1 if short else 2)):
                    t=self.next_rom(t)
                    self.rom_reads+=1
            self.flight=(q,payload,t+size*4)

    publish=Link.publish
    def next_rom(self,t):
        if self.free:return t+7
        return self.calendar.select(t-self.a.rom_phase)[1]+self.a.rom_phase

    def __init__(self,folder,phase,chrdata,stop=0):
        super().__init__(0)
        self.stop=stop
        self.progress_enabled=False
        self.progress=False
        self.free=False
        self.a=SimpleNamespace(rom_phase=phase,rom_stride=48)
        from test_nes_service509_schedule import Calendar
        from zipfile import ZipFile
        with ZipFile(OUT.parent/'nes-service509/archive01/evidence.zip') as z:
            for name in ('result.json','fill1/anchors.tsv','fill1/rom.tsv'):
                z.extract('rom03/'+name,folder)
        self.calendar=Calendar(folder/'rom03')
        self.chr=chrdata
        self.open=self.flight=None
        self.todo=[]
        self.tilebytes={}
        self.max_banks=self.rom_reads=self.producer_clock=0
        self.cmd,self.reply=Pipe(True),Pipe(False)
        self.seq=0
        self.future=[]
        self.history=[]
        self.digest=sha256()
        self.generation=1
        self.temp=tempfile.TemporaryDirectory(prefix='joint1276-')
        work=Path(self.temp.name)
        lua=Path(__file__).with_name('nes_joint1276.lua').read_text(encoding='utf-8-sig')
        lua=lua.replace('@STOP@',str(stop)).replace('@CMD@',json.dumps(self.cmd.name)).replace('@RESP@',json.dumps(self.reply.name))
        (work/'bus.lua').write_text(lua,encoding='utf-8')
        game=bytearray((OUT.parent/'nes-ff3-1050/client/sink165.sfc').read_bytes())
        program=bytes.fromhex((BOARD/'sink-program.hex').read_text())
        game[:len(program)]=program
        (work/'client.sfc').write_bytes(game)
        self.log=(folder/'mesen.log').open('wb')
        self.fp=(folder/'cpu.csv').open('w',newline='')
        self.writer=csv.writer(self.fp)
        self.process=subprocess.Popen([str(MESEN),'--testRunner',str(work/'bus.lua'),str(work/'client.sfc'),
            '--timeout=1800','--doNotSaveSettings','--enableStdout','--snes.disableFrameSkipping=true',
            '--debug.scriptWindow.allowIoOsAccess=true','--debug.scriptWindow.scriptTimeout=90'],
            stdout=self.log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'))

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait()
        for pipe in (self.cmd,self.reply):K.CloseHandle(pipe.handle)
        self.log.close()
        self.fp.close()
        self.temp.cleanup()

    def rpc(self,t,op='SYNC',b=b'',data=b''):
        self.seq+=1
        self.cmd.write(f'{self.seq} {math.ceil(t)} {op} {b.hex()} {data.hex()}\n'.encode())
        seq,now,events=self.reply.read(self.process)
        assert int(seq)==self.seq and int(now)>=math.ceil(t)
        for event in filter(None,events.split(';')):
            clock,frame,line,k,arg=event.split(',')
            self.future.append((int(clock),int(frame),int(line),k,arg))
        while self.future and self.future[0][0]<=t:
            clock,frame,line,k,arg=self.future.pop(0)
            self.advance(clock)
            self.writer.writerow([self.generation,clock,frame,line,k,arg])
            self.history.append((clock,frame,line,k,arg))
            if k=='progress' and not self.pending and self.retired:self.progress=True
            if k=='consume':
                assert self.jobs.pop(0)['token']==int(arg)
                self.producer_clock=max(self.producer_clock,clock)
            if k=='ack':
                _,p=self.pending.pop(0)
                self.retired+=1
                self.last=bytes.fromhex(arg)
                status=0xe4 if self.generation==self.stop and p[0]==3 else int(p[0]==3)
                assert self.last==bytes([status,p[0]])+p[2:10]+b'\x65\x9a',(self.generation,clock,arg,p[:16].hex())
        self.advance(t)

    def plan(self,tx,t):
        body=tx[4:-4]
        assert len(body)==u16(tx,1) and crc_hqx(body,65535)==int.from_bytes(tx[-4:-2],'big')
        assert tx[-1]==165 and tx[-2]==crc(tx[:-2],8) and not self.end
        for record in range(tx[3]):
            code=body[0]
            # nes_plan_batch206.shape_ok rejects END unless remaining == 1.
            assert code!=131 or record+1==tx[3],('nonfinal END', self.generation, tx.hex())
            kind=code&3
            assert code in (0,1,128,129,130,131)
            at=1 if code>=128 else 2
            gen=u16(body,at)
            assert gen==self.generation
            slot=u16(body,at+2) if kind<2 else 0
            tag=u16(body,at+4) if kind<2 else 0
            mask=body[at+6] if kind==1 or code<128 else 255
            rows=[i//2 for i in range(16)]
            tags=[tag]*8
            n=3 if kind>=2 else 7+kind
            if code<128:
                n=16
                bits=int.from_bytes(body[9:15],'little')
                rows=[bits>>(3*i)&7 for i in range(16)]
                for y in range(8):
                    if body[1]>>y&1:
                        tags[y]=u16(body,n)
                        n+=2
            q=struct.pack('<HHHBB',gen,slot,tag,kind,mask)
            if kind!=3:
                out=bytearray(32 if kind==1 else 16)
                if kind!=2:
                    for i,row in enumerate(rows):
                        y=i//2
                        if mask>>y&1:out[i]=self.chr[16*(tag if i&1 else tags[y])+row+8*(i&1)]
                self.tilebytes[gen,int(kind==1),slot*len(out)]=bytes(out)
            self.todo.append((q,t,code>=128))
            body=body[n:]
        assert not body
        self.accepted+=1
        self.advance(t)

    def exchange(self,tx,t):
        op=tx[0]
        if self.pending or op==0xe1 or (op==0xe0 and self.progress_enabled):self.rpc(t)
        else:self.advance(t)
        if op==0xe9:
            self.plan(tx,t)
            return bytes(len(tx))
        if op==0xe8:return Link.response(self,tx)
        if op==0xe0 and self.progress_enabled and self.progress and not self.pending:
            rx=bytearray(super().exchange(tx,t))
            assert rx[2]==2
            rx[2]|=8
            rx[19]=crc(rx[1:19],8)
            return bytes(rx)
        if op!=0xe1:return super().exchange(tx,t)
        self.progress=False
        b=tx[1:-2]
        assert crc_hqx(tx[:-2],65535)==int.from_bytes(tx[-2:],'big')
        if b[0]==1:
            assert self.sent==self.retired
            self.start_seq=self.sent
            self.active_gen=u16(b,8)
        assert self.generation==self.active_gen==u16(b,8)
        assert u16(b,2)==self.sent-self.start_seq and self.sent-self.retired<4
        payload=b''
        if b[0]==7:
            d=self.jobs[0]
            payload=d['data']
            assert (d['kind'],d['slot'],len(payload),d['token'])==(b[1],u16(b,10),u16(b,14),int.from_bytes(b[16:20],'little'))
        self.digest.update(len(b).to_bytes(2,'little')+b+payload)
        self.sent+=1
        self.pending.append((t,b))
        self.rpc(t,'PUSH',b,payload)
        return bytes(len(tx))

class Timed(Run):
    unmetered=False

    def monitor(self,peer,driver,stream,phase):
        self.peer=peer
        self.driver=driver
        self.clock=phase+8*PERIOD+240*LINE
        self.start=self.clock
        self.stream=stream
        self.phase=phase
        self.ins_total=0
        self.spi=[]
        self.repeated=defaultdict(int)
        self.prev_response={}
        self.source(1,self.start)
        self.start_session(early=True)

    def source(self,g,t):
        self.gen=g+904
        self.ready=t
        self.index=0
        self.blocks=self.stream.get(self.gen,[])
        self.prepared=False
        self.retired=True

    def call(self,name,args):
        res=super().call(name,args)
        if hasattr(self,'clock'):
            self.ins_total+=self.insns
            self.clock+=self.insns*3*RATIO
        return res

    def status(self):
        if self.now<self.ready:
            body=b'\xd6\0'+struct.pack('>HH',self.token,0)
            return b'\0'+body+bytes([crc(body,8)])
        return super().status()

    def transfer(self,uc,addr,size,userdata):
        _,ptr,dst,n=(uc.reg_read(r) for r in REGS)
        tx=bytes(uc.mem_read(ptr,n))
        op=tx[0]
        a,b,c,d,*baud=self.driver.get(op,self.driver[208 if op<224 else 225])
        self.now=self.clock+(3*self.insns+a+b)*RATIO
        end=self.now+n*8*MASTER/(baud[0] if baud else 2625000)
        self.clock+=(a+b+c+d)*RATIO+end-self.now
        self.spi.append([self.peer.generation,round(self.now),round(end),op,n,tx[1] if op==225 else 0])
        if op<224:
            assert op in (208,209,210,211)
            if op!=208:assert self.now>=self.ready
            elif self.now<self.ready and self.peer.generation>3:self.repeated["D0_empty"]+=1
            Receiver.transfer(self,uc,addr,size,userdata)
            if op==210 and self.index==len(self.blocks):
                start=self.phase+(math.floor((end-self.phase)/PERIOD)+1)*PERIOD
                self.source(self.gen-903,start+240*LINE)
            return
        rx=self.peer.exchange(tx,self.now if op in (224,232) else end)
        if op in (224,232):
            key=(self.peer.generation,op)
            if key[0]>3 and self.prev_response.get(key)==rx:self.repeated[f"{op:02X}_same"]+=1
            self.prev_response[key]=bytes(rx)
        if dst:uc.mem_write(dst,rx)
        uc.reg_write(UC_ARM_REG_R0,1)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))

    def frame(self,g):
        peer=self.peer
        peer.generation=g
        peer.rearmed=False
        self.fast=False
        first=len(self.spi)
        event=len(peer.history)
        prev=self.ins_total
        for i in range(3000):
            ok=self.call('nes_runtime165_step',[self.runtime])
            if not ok and peer.stop==g:
                assert self.fast and not peer.rearmed
                assert peer.last[:2]==b'\xe4\x03' and not peer.pending
                assert any(x[3]=='stop' for x in peer.history[event:])
                assert not any(x[3:] == ('brightness','15') for x in peer.history[event:])
                return None
            assert ok,(g,i,self.index,self.spi[-6:],peer.history[-3:])
            if peer.rearmed:break
        assert peer.rearmed and not peer.pending and peer.active_gen==g,(g,self.spi[-4:])
        cpu=peer.history[event:]
        ack=next(x for x in cpu if x[3]=='ack' and x[4].startswith('0103'))
        seals=[x for x in cpu if x[3:] == ('head','3')]
        assert len(seals)==1
        publish=[x for x in cpu if x[3:]==('brightness','15')]
        assert len(publish)==1 and publish[0][0]<ack[0]
        dma=[x for x in cpu if x[3]=='dma']
        ends=[x for x in cpu if x[3]=='enddma']
        assert len(dma)==len(ends) and ends[-1][0]<publish[0][0]
        spi=self.spi[first:]
        ppu=[x[4] for x in cpu if x[3]=='ppu']
        assert len(ppu)==1
        return dict(frame=g+904,ppu=ppu[0],fast=self.fast,ins=self.ins_total-prev,spi=sum(x[4] for x in spi),
            e1=sum(x[4] for x in spi if x[3]==225),seal=seals[0][0],dma=sum(int(x[4])%65536 for x in cpu if x[3]=='dma'),
            first_dma=dma[0][0],last_dma=ends[-1][0],pub=publish[0][0],pub_line=publish[0][2],
            ack=ack[0],vb=publish[0][1],line=ack[2],ea=spi[-1][2])

def run(folder,root,mode,lead,count,free=False,title=False,driver=profile,version=None):
    folder.mkdir(parents=True)
    stream=defaultdict(list)
    for line in D1.read_text().splitlines():
        f,i,d=line.split()
        stream[int(f)].append(bytes.fromhex(d))
    assert sorted(stream)==list(range(905,976))
    if title:
        from plan_cart1106 import fields,blocks
        from replay_nes_hybrid1275 import SAMPLES
        stream.clear()
        for n in SAMPLES:
            src=fields('smb3',OUT=OUT/'game02'/str(n),edition=1275)
            for _ in range(3):
                stream[len(stream)+905]=blocks(src,generation=len(stream)+1)
        count=len(stream)
    layout=Machine(OLD/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    arm=Timed(root,mode,layout)
    costs=driver(root/mode/'link/src/obj-nes-100/sd2snes.elf')
    phase=-(lead+15)*LINE
    peer=Bus(folder,phase,rom('smb3').read_bytes()[0x40010:])
    peer.free=free
    peer.progress_enabled=version in (1277,1278)
    frames=[]
    try:
        arm.monitor(peer,costs,stream,phase)
        with (folder/'records.jsonl').open('w') as fp:
            for g in range(1,count+1):
                item=arm.frame(g)
                print(json.dumps(item),file=fp,flush=True)
                peer.fp.flush()
                frames.append(item)
                if g<=3 or g%10==0:print(item,flush=True)
        peer.rpc(arm.clock,'END')
        assert peer.process.wait(timeout=15)==0
    finally:
        with (folder/'spi.csv').open('w',newline='') as fp:csv.writer(fp).writerows(arm.spi)
        peer.close()
    (folder/'run.json').write_text(json.dumps(dict(driver=costs,repeated=arm.repeated,free=free,title=title,mode=mode,lead=lead,
        version=version or (1160 if root==OLD else 1275),stream_hash=peer.digest.hexdigest(),rom_reads=peer.rom_reads,packets=peer.sent,frames=frames),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('job')
    p.add_argument('version',choices=['1160','1275'])
    p.add_argument('lead',type=int,choices=[6,24])
    p.add_argument('--mode',default='debug')
    p.add_argument('--count',type=int,default=71)
    p.add_argument('--free',action='store_true')
    p.add_argument('--title',action='store_true')
    a=p.parse_args()
    run(BASE/a.job,OLD if a.version=='1160' else OUT/'arm02',a.mode,a.lead,a.count,a.free,a.title)
