# SPDX-License-Identifier: MIT
"""Pack the actual cold stream from nes_native_export203 using SPI165 fields."""
from launch_nes_arm1266 import Launch,install,Path,sys,lab,UC_HOOK_CODE,REGS,zlib,ROM,emit,SimpleNamespace

def check_rows(file):
    """Compare serialized color indices against the live PPU bus, without ARM tables."""
    scan={}
    raw_section=False
    unpacked=bytearray()
    lines=file.read_text().splitlines()
    for s in lines:
        if s.startswith("X "):
            _,y,slot,data=s.split()
            assert int(slot)==len(scan) and int(y)<224 and int(y) not in scan
            scan[int(y)]=bytes.fromhex(data)
            assert len(scan[int(y)])==256
        if not s.startswith("R "):continue
        raw=int(s.split()[-1],16)
        if raw>>93==7 and (raw>>64&8191)==4:raw_section=True
        if not raw_section or raw>>93!=7 or not (raw>>76&1):continue
        assert (raw>>64&4095)==len(unpacked)
        v=raw&((1<<64)-1)
        n=v>>60
        if n:
            assert n<=10
            unpacked.extend((v>>shift)&63 for shift in reversed(range(0,6*n,6)))
        else:
            assert 10<=v>>6<=256
            unpacked.extend([v&63]*(v>>6))
    assert b"".join(scan.values())==unpacked
    return list(scan)

def compare(file,out):
    # Reconstruct the cold history from observed slot writes. Every other
    # cell is zero in a fresh bank. Compare both pages before any join.
    from hashlib import sha256
    cells={}
    for line in file.read_text().splitlines():
        if line.startswith("M "):
            _,clock,address,value,tag=line.split()
            i=int(address)
            assert 0<=i<2048 and i not in cells
            cells[i]=int(value)
    assert cells and len(cells)%33==0
    expected=b"".join(cells.get(i,0).to_bytes(2,"little") for i in range(2048))
    wire=bytearray()
    count=0
    for row in (out/"arrivals.tsv").read_text().splitlines():
        head,tile=row.split("\t")
        p=bytes.fromhex(head)
        count+=1
        assert int.from_bytes(p[8:10],"little")==1
        if p[:2]==b"\2\2":
            assert int.from_bytes(p[10:12],"little")==len(wire)
            assert int.from_bytes(p[12:14],"little")==len(p)-16
            wire.extend(p[16:])
    assert len(wire)==4096 and p[0]==3
    diff=[i for i,(a,b) in enumerate(zip(wire,expected)) if a!=b]
    return dict(cells=len(cells),packets=count,bytes=len(wire),mismatches=len(diff),
                first=diff[:8],fpga=sha256(expected).hexdigest(),arm=sha256(wire).hexdigest(),
                hdma_etc=int.from_bytes(p[26:28],"little"),patches=int.from_bytes(p[38:40],"little"))

def source(file):
    block=bytearray()
    k=i=None
    for line in file.read_text().splitlines():
        if not line.startswith("R "):continue
        raw=int(line.split()[-1],16)
        k=raw>>93
        i=raw>>64&8191
        g=raw>>77&65535
        assert g==1
        block.extend((k*8192+i).to_bytes(2,"big")+g.to_bytes(2,"big"))
        block.extend(raw.to_bytes(12,"big")[-(8,1,7,5,7,1,2,8)[k]:])
        if len(block)>244 or (k==7 and 0<i<=4):
            yield bytes(block)
            block.clear()
    assert not block and k==7 and i==1
    yield bytes.fromhex("e00300010000000000000000")

class Complete(Exception):pass

class Boot(Launch):
    def transfer(self,u,pc,size,data):
        op=u.mem_read(u.reg_read(REGS[1]),1)[0]
        lab.Live.transfer(self,u,pc,size,data)
        if op==224 and self.acks and self.acks[-1][0]:
            raise Complete
    def first(self,trace,out):
        self.capture=True
        if getattr(self,"spoil_obj",False):
            def bad(u,pc,n,unused):
                # The linker can specialize packet1244's first argument.
                ptr=next(u.reg_read(r) for r in REGS[:3] if 0x20000000<=u.reg_read(r)<0x20010000 and
                         u.mem_read(u.reg_read(r),1)==b"\x03")
                u.mem_write(ptr+168,b"\x01")
            def packet(u,pc,n,unused):
                if self.i==39:bad(u,pc,n,unused)
            p=self.sym(next(k for k in self.symbols if k.startswith("packet1244")))&~1
            self.uc.hook_add(UC_HOOK_CODE,packet,None,begin=p,end=p)
        self.statuses=[0]
        for key in ("native_transfer165","native_service165"):
            at=self.sym(key)&~1
            self.uc.hook_add(UC_HOOK_CODE,self.transfer if key=="native_transfer165" else self.device,
                             key,begin=at,end=at)
        self.gen=905
        self.next_input()
        self.blocks=list(source(trace))
        rows=check_rows(trace)
        from launch_nes_arm1266 import UC_ARM_REG_LR,json
        plan=[]
        def entry(u,pc,size,data):
            ptr=u.reg_read(REGS[2])
            end=u.reg_read(UC_ARM_REG_LR)&~1
            def result(u,pc,size,data):
                plan.append(dict(ok=u.reg_read(REGS[0]),error=u.mem_read(ptr+15902,1)[0]))
            u.hook_add(UC_HOOK_CODE,result,None,begin=end,end=end)
        p=self.sym("nes_native_video211_plan")&~1
        self.uc.hook_add(UC_HOOK_CODE,entry,None,begin=p,end=p)
        try:self.invoke("native_session165",zlib.crc32(ROM))
        except Complete:pass
        print("first",self.i,self.token,self.index,len(self.blocks),self.uc.mem_read(self.ctx+1400,12).hex())
        out.mkdir()
        record=dict(rows=rows,blocks=list(map(len,self.blocks)),consumed=self.index,packets=self.i,
                    seal=bool(self.acks and self.acks[-1][0]),planner=plan)
        print(record)
        (out/"result.json").write_text(json.dumps(record))
        if getattr(self,"spoil_obj",False):
            assert not record["seal"] and self.i==39
            return
        if not self.i:
            assert not self.acks and plan==[dict(ok=0,error=3)] and "power02" in trace.parts
            return
        assert record["seal"]
        emit(out,SimpleNamespace(spi=[],writes=self.writes,acks=self.acks))
        record["compare"]=compare(trace,out)
        print(record["compare"])
        (out/"result.json").write_text(json.dumps(record))
        assert not record["compare"]["mismatches"]

def main(root,lead,mode,dest,dataset="power05"):
    a=Boot(root/"obj"/mode/"candidate/image.elf",root/("fit03" if dataset=="power05" else "fit02")/"inputs")
    a.fast=mode=="release"
    a.spoil_obj=dest.startswith("bad-")
    install(a,root/("verified03" if dataset=="power05" else "verified02"))
    a.begin(root.parent/f"nes-window1265/ui{lead}")
    if a.fast:assert a.invoke("retail_stage1054",a.sym("file_lfn"),0x20024000)
    assert a.run()==1 and a.checked==(0 if a.fast else len(ROM)-16)
    assert a.invoke("nes_rom_verified_start",0,len(a.rom)) and a.f==134
    assert a.invoke("nes_restore_boot_battery") and a.resume==[0,2,0]
    a.first(root/dataset/f"game-{lead}.txt",root/dest)

if __name__=="__main__":main(Path(sys.argv[1]),*sys.argv[2:])
