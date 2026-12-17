# SPDX-License-Identifier: MIT
"""Continue the same ARM context with 69 direct inputs derived from the full captures.
Cross-check the last six against recorded FPGA blocks. No timing credit."""
from pathlib import Path
import json,tempfile,sys
import arm_nes_rows1238 as arm
from test_nes_runtime1246 import Live,VIDEO,P,RECEIVER
import test_nes_runtime1246 as lab

def direct_blocks(g,b):
    # Drop the 29*33 map cells. Keep raster, palette, objects and raw groups.
    gen=(g-904).to_bytes(2,"big")
    assert len(b)==17 and b[0][:4]==b"\xe0\0"+gen and b[0][4:8]==bytes.fromhex("2234741e")
    records=[b[0][:4]+bytes.fromhex("2237000000000000")]
    t=b"".join(b[12:15])
    for i in range(27):
        assert t[:4]==bytes.fromhex("f907")+gen
        records.append(bytes([225,(i+1)*8])+t[2:12])
        t=t[12:]
    records.append(bytes.fromhex("e005")+gen+bytes.fromhex("2238")+b[0][6:12])
    while t:
        n=12 if t[0]>=224 else 11
        assert t[2:4]==gen and len(t)>=n
        records.append(t[:n])
        t=t[n:]
    assert records[-1][:2]==bytes.fromhex("e004") and b[15][-12:-10]==bytes.fromhex("e001")
    def fence(v):
        return v[:-4]+(int.from_bytes(v[-4:-2],"big")-957).to_bytes(2,"big")+v[-2:]
    records[-1]=fence(records[-1])
    blocks=[]
    pending=b""
    for record in records:
        pending+=record
        if len(pending)>244 or record[:2]==bytes.fromhex("e004"):
            blocks.append(pending)
            pending=b""
    assert not pending
    blocks.extend([fence(b[15]),b[16]])
    assert len(blocks) in (5,6)
    assert all(0<len(p)<=256 for p in blocks)
    return blocks

def run(out,immediate,link="link08",feedback=None):
    a=Live(out/link/"candidate/image.elf")
    a.feedback=iter(bytes.fromhex(l) for l in (feedback or out/"bus02/feedback.txt").read_text().splitlines())
    status=lab.response
    samples=[]
    def response(flags,*args):
        if args and args[0]==97:
            samples.append(flags)
            if len(samples)==2:flags=10
        return status(flags,*args)
    lab.response=response
    assert a.boot() and a.play(905) and a.play(906)
    assert a.i==98 and next(a.feedback,None) is None
    a.feedback=None
    with tempfile.TemporaryDirectory() as td:
        words=arm.chain.split(arm.source("normal"),Path(td),6)[1]
    log=[]
    import run_nes_input_arm1192 as host
    normal=a.status
    def gap():
        if a.index==1 and not a.gap:
            a.gap=True
            body=bytes([214,0])+a.token.to_bytes(2,"big")+bytes(2)
            return bytes(1)+body+bytes([host.crc(body,8)])
        return normal()
    if not immediate:a.status=gap
    a.uc.mem_map(0x40000000,4096) # TIM2 disabled. Only the separate pin replay times IRQ.
    clock=0
    d1={}
    for g,i,t in map(str.split,lab.D1.read_text().splitlines()):
        d1.setdefault(int(g),[]).append(bytes.fromhex(t))
    for g in range(907,976):
        gen=g-904
        a.gen=gen+904;a.index=0;a.prepared=False;a.retired=True
        a.blocks=direct_blocks(g,d1[g])
        if g in words:
            raw=arm.expanded([w for _,w in words[g]])
            live=arm.r.prev.old.blocks([w[:2]+gen.to_bytes(2,"big")+w[4:] for w in raw])
            # The older captures differ in the raw strip. Prefer actual
            # FPGA rows, including the original E004/E001 length checks.
            assert live[:-2]==a.blocks[:-2] and live[-1]==a.blocks[-1]
            a.blocks=live
        a.gap=False; base=a.i
        for step in range(40):
            a.uc.mem_write(0xe0001004,clock.to_bytes(4,"little"))
            ok=a.invoke("nes_runtime165_step",a.ctx)
            assert ok,(g,step,a.index,a.i,a.events,bytes(a.uc.mem_read(a.ctx+1404,8)).hex())
            clock+=25000 if a.index==1 and step else 600
            if a.index==len(a.blocks):break
        assert a.index==len(a.blocks) and a.i==base+(gen>3),(g,a.i,base,a.index)
        expect=(P/f"nes-delta231/test07/frame{g}.metadata").read_bytes()[5152:5173]
        data=bytes(a.uc.mem_read(VIDEO+13856,21))
        assert data==expect,(g,data.hex(),expect.hex())
        if gen>3:
            q=a.writes[-1]
            assert q[16:]==prev and q[2:4]==(gen-3).to_bytes(2,"little") and q[4:8]==(gen-1).to_bytes(4,"little")
            assert q[8:10]==(gen-1).to_bytes(2,"little")
        log.append([g,a.i,data.hex()])
        prev=data
    print("PASS",immediate,len(log),log[-1],a.token)
    assert a.exit()==65536 and a.cart==lab.MENU
    (out/f"continuation{int(immediate)}.json").write_text(json.dumps(log))

if __name__=="__main__":
    for ready in (True,False):run(P/"nes-window1248",ready)
