"""Cross-check capture records, Cortex-M4 plans and the 1093 E9 reader."""
import json,sys,re,binascii
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_PC
from prepare_exrom1094 import ROOT,OUT,PRIOR,GAMES


class Machine:
    def __init__(self):
        self.sym={t[2]:int(t[0],16) for l in (OUT/"wide.sym").read_text().splitlines() if len(t:=l.split())==3}
        assert self.sym["crc7update"]%4==0
        u=self.u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
        u.mem_map(0x8000000,0x20000)
        u.mem_map(0x20000000,0x20000)
        u.mem_write(0x8000000,(OUT/"wide.bin").read_bytes())
        u.mem_write(0x20000000,(OUT/"sram.bin").read_bytes())
        self.size=self.step(0)

    def step(self,mode,b=0,c=0):
        u=self.u
        for r,v in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_SP,UC_ARM_REG_LR),
                       (mode,b,c,0x2001fff0,0x8010001)):
            u.reg_write(r,v)
        u.emu_start(self.sym["step"]|1,0x8010000,count=2500000)
        assert u.reg_read(UC_ARM_REG_PC)==0x8010000
        return u.reg_read(UC_ARM_REG_R0)

    def receive(self,packets,token=0):
        for i,p in enumerate(packets):
            self.u.mem_write(self.sym["packet"],p)
            e=self.step(1,(token+i)&65535,len(p))
            if e:return e
        return 0

    def plan(self):
        e=self.step(2)
        assert e==0,e
        n=int.from_bytes(self.u.mem_read(self.sym["used"],4),"little")
        w=bytes(self.u.mem_read(self.sym["wire"],n))
        out=[]
        while w:
            assert w[0] in (3,7,8,18) and len(w)>w[0]
            out.append(w[1:1+w[0]])
            w=w[1+w[0]:]
        assert out[0][0]==0x82
        return out[1:]


def packets(records,gen):
    # Mirror the ordinary 96-bit mailbox serializer. COMMIT supplied separately
    # to the ARM test after the prepared-state handshake fixture.
    buf=b""
    for v in records:
        k=v>>93;i=v>>64&8191
        assert (v>>77)&65535==1
        w=(2,1,7,5,7,1,2,8)[k]
        b=((k<<13)|i).to_bytes(2,"big")+gen.to_bytes(2,"big")+(v&((1<<(8*w))-1)).to_bytes(w,"big")
        buf+=b
        if len(buf)>244 or (k==7 and 0<i<0x800):
            yield buf
            buf=b""
    assert not buf


def read_spi(game):
    assert "PASS SPI165" in (OUT/f"{game}-spi.log").read_text()
    blocks=[]
    trace=bytearray()
    last_status=None
    popped=prepared=wire=0
    for line in (OUT/f"{game}.spi").read_text().splitlines():
        n,request,response=line.split()
        tx,rx=bytes.fromhex(request),bytes.fromhex(response)
        assert len(tx)==len(rx)==int(n)
        wire+=int(n)
        # RTL driver polls once again even when the preceding D0 has already
        # confirmed a ready block. The firmware caches that same response.
        if tx[0]!=0xd0 or last_status!=rx:
            trace+=len(tx).to_bytes(2,"little")+tx+rx
        last_status=rx if tx[0]==0xd0 else None
        if tx[0]==0xd1:
            assert popped==len(blocks)
            assert binascii.crc_hqx(rx[1:-2],65535)==int.from_bytes(rx[-2:],"big")
            blocks.append(rx[1:-2])
        elif tx[0]==0xd2:
            assert popped+1==len(blocks) and int.from_bytes(tx[2:4],"big")==popped
            popped+=1
        elif tx[0]==0xd3:
            assert popped==len(blocks) and blocks[-1][:4]==bytes.fromhex("e0010001")
            assert tx[2:5]==bytes.fromhex("000101")
            prepared+=1
        else:assert tx[0]==0xd0
    assert popped==len(blocks) and prepared==1 and blocks[-1][:4]==bytes.fromhex("e0030001")
    return blocks,wire,bytes(trace)


def case(game):
    observed=[(int(a),int(b,16)) for a,b in (l.split() for l in (PRIOR/(game+".tiles")).read_text().splitlines())]
    bg=[t for k,t in observed if not k]+[0x3fff,0x7fff,0xbfff,0xffff]
    obj=[t for k,t in observed if k]+[0x3fff,0xffff]
    records=[int(l,16) for l in (OUT/(game+".records")).read_text().splitlines()]
    assert "PASS capture" in (OUT/(game+"-capture.log")).read_text()
    m=Machine()
    blocks,wire,trace=read_spi(game)
    assert blocks==list(packets(records,1))
    assert len(trace)<=12288
    m.u.mem_write(m.sym["trace"],trace)
    e=m.step(6,0,len(trace))
    assert not e,(game,e,int.from_bytes(m.u.mem_read(m.sym["cursor"],4),"little"))
    via_spi=m.plan()
    m.step(0)
    corrupted=bytearray(trace)
    corrupted[18+2+len(blocks[0])+3+1]^=1
    m.u.mem_write(m.sym["trace"],bytes(corrupted))
    assert m.step(6,0,len(trace))==123
    m.step(0)
    token=0
    for gen in range(1,5):
        data=records.copy()
        if gen==4:
            # Same short ID, same destination bank as gen2, different physical page.
            pos=next(i for i,t in enumerate(bg) if (t^0x4000) not in bg+obj and i!=32)
            for j in range(pos,924,len(bg)):
                if j!=32:data[1+j//3]^=1<<(36-18*(j%3)+14)
        p=blocks if gen==1 else list(packets(data,gen))
        e=m.receive(p,token)
        assert not e,(game,e)
        token+=len(p)
        cmds=m.plan()
        if gen==1:
            assert cmds==via_spi
            nc=m.step(4)
            assert nc==len(set(bg+obj))
            slots={}
            lines=[]
            for cmd in cmds:
                k=cmd[0]&1
                assert cmd[0] in (0,128,129)
                off=4 if cmd[0]==0 else 3
                slot=int.from_bytes(cmd[off:off+2],"little")
                tag=int.from_bytes(cmd[off+2:off+4],"little")
                assert (k,slot) not in slots
                slots[k,slot]=tag
                mixed=cmd[0]==0
                if mixed:assert cmd[1]==1 and cmd[16:]==b"\xff\xff" and tag==0x3fff
                if k:assert cmd[7]==255
                lines.append(f"{k} {tag:x} {slot} {int(mixed)} {len(cmd)} "+cmd.hex(" "))
            assert sum(c[0]==0 for c in cmds)==1
            assert set(observed)<=set((k,t) for (k,s),t in slots.items())
            assert set(obj)=={t for (k,s),t in slots.items() if k}
            for i in range(924):
                g,x=divmod(i,33)
                word=m.step(5,g*32+(x&31)+(1024 if x==32 else 0))
                expected=0x3fff if i==32 else bg[i%len(bg)]
                assert slots[0,word&1023]==expected and (word>>10)&3==x&3,(i,word,expected)
            path=OUT/(game+".plans")
            payload="\n".join(lines)+"\n"
            if "--report" in sys.argv:
                assert path.read_text()==payload and (OUT/f"{game}-reader1.log").stat().st_mtime>=path.stat().st_mtime
            else:path.write_text(payload)
        if gen==3:assert all(c[0]==0 or c[5:7]==b"\xff\xff" for c in cmds),cmds[:2]
        if gen==4:
            assert any(c[0]==128 and int.from_bytes(c[5:7],"little")==bg[pos]^0x4000 for c in cmds)
        hits=m.step(3,0,1)
        assert hits<400
        if gen==3:warm=hits
    # Negative cases use a new receiver after every failed transaction.
    p=blocks
    bad=records.copy();bad[1]^=1<<54
    overflow=records.copy()
    for j in range(171):
        overflow[1+j]=(overflow[1+j]>>54<<54)|((3*j)<<36)|((3*j+1)<<18)|(3*j+2)
    for stream,code in ((list(packets(bad,1)),136),(list(packets(overflow,1)),134),
                        (p[:1]+p[:1],118),(p[:1]+[p[1][:-1]],120)):
        m.step(0)
        if code==118:
            assert not m.receive(stream[:1])
            result=m.receive(stream[1:])
        else:result=m.receive(stream)
        assert result==code,(code,result)
    m.step(0);assert not m.receive(p[:1])
    m.step(0);assert not m.receive(p)
    m.plan();assert m.step(3,0,0)==400
    return dict(observed=len(observed),unique_physical=nc,planned=len(lines),map_cells=924,spi_bytes=wire,
                warm_hits=warm,packets=len(p),bytes=sum(map(len,p)),frame_bytes=m.size)


def reader():
    s=(ROOT/"tests/nes-functional/exrom1093_tb.sv").read_text()
    s=s.replace("exrom1093_tb","exrom1094_reader_tb").replace("16'h201","16'h1")
    s=s.replace("16'hc000:want","16'hffff:want").replace("out_slot!==1","out_slot!==expected_slot")
    s=s.replace("integer count,","integer expected_slot,amount,count,")
    s=s[:s.index("   len=mixed")]+"""   len=amount;
   for(int j=0;j<len;j++)if($fscanf(fd,"%h",buf8[j])!=1)$fatal;
"""+s[s.index("   for(int i=0;i<len;i++)"):]
    s=s.replace('"%d %h",obj,want','"%d %h %d %d %d",obj,want,expected_slot,mixed,amount').replace("==2)check_tile","==5)check_tile")
    s=s[:s.index("   obj=0;want=")]+"""   $display("PASS ARM commands=%0d",tiles);$finish;
 end
"""+s[s.index(" initial begin #7000000"):]
    if "--report" in sys.argv:assert (OUT/"reader.sv").read_text()==s
    else:(OUT/"reader.sv").write_text(s)


if __name__=="__main__":
    reader()
    results={g:case(g) for g in GAMES}
    print(results)
    if "--report" in sys.argv:
        profiles=(OUT/"profiles.txt").read_text().splitlines()
        for i in range(len(profiles)):
            assert "PASS common" in (OUT/f"common{i}.log").read_text()
        for game,r in results.items():
            for phase in [1,2]:
                log=(OUT/f"{game}-reader{phase}.log").read_text()
                assert int(re.search(r"PASS ARM commands=(\d+)",log)[1])==r["planned"]
        report=dict(edition=1094,source=1092,reader=1093,profiles=profiles,delay_stop_cases_per_group=35,
                    controlled_geometry=results,reader_phases=2,full_link=False,spi_rtl=True,
                    physical=False,full_fit=False)
        (ROOT/"analysis/nes-cart1094.json").write_text(json.dumps(report,indent=2)+"\n")
