# SPDX-License-Identifier: MIT
"""Separate the ARM release clock from the CPU poll. Never publish before both."""
import binascii,json,math,re,sys,shutil,tempfile
from pathlib import Path
from chain_nes_epoch1250 import chain,replace
from profile_nes_overlap1251 import ROOT,W

HZ=21477272

def pressure(lead,root=ROOT):
    folder=root/"core02"
    log=(folder/f"game-{lead}.log").read_text()
    assert "PASS1223 game" in log and "DIFF1250" not in log and "** Fatal" not in log
    def row(label):
        [r]=[l for l in log.splitlines() if l.startswith("# "+label+" ")]
        return list(map(int,r.split()[2:]))
    _,release,last,_,_=row("FREE1250")
    done,peak,retries,clashes,wire=row("PRESSURE1251")
    assert release<=35102 and last<=release and row("PASS1250")[:2]==[304,304]
    data=[s.split() for s in (folder/f"game-{lead}.txt").read_text().splitlines() if s.startswith("SPI ")]
    bodies=[bytes.fromhex(r[-1]) for r in data if r[1]=="209"]
    expected=[bytes.fromhex(s[3:]) for s in (W/"spi01/rx.txt").read_text().splitlines() if s.startswith("d1 ")]
    assert len(bodies)==17 and bodies==expected[:17] and all(binascii.crc_hqx(b,65535)==0 for b in bodies)
    return dict(input_ticks=done,release=release,source_free=last,peak=peak,retries=retries,clashes=clashes,bytes=wire)

def clocked(script,parallel=True,start="assert(recoveryStart)"):
    # At reset the original driver is allowed to send a first BEGIN. The
    # legacy CPU still performs its normal 6000 read and all 6010 receipts.
    s=replace(script," if not due then due=(retiredAt[sent] or t)+lag[sent+1] end",
        """ if not due then
  if sent==0 then
   local origin="""+(start if parallel else "t")+"""
   assert(origin<=t)
   due=origin+lag[1]
   local audit=assert(io.open(ROOT..'/overlap.txt','w'))
   audit:write(origin," ",t," ",due,"\\n");audit:close()
  else due=assert(retiredAt[sent])+lag[sent+1] end
 end""")
    return s

def schedule(lead,variant,root=ROOT,profiles=ROOT):
    measured=pressure(lead,root)["input_ticks"]
    def pack(g,script):
        key="fast" if variant=="fast" else "ref"
        a=profiles/key
        costs=json.loads((a/str(g)/"cycles.json").read_text())
        lag=[math.ceil(HZ*((n+40)*8/2625000+ins*3/84000000)) for n,ins in costs]
        # Use the checked input duration from capture 970 for each page.
        # CPU work inside this interval is already in cycles.json.
        # Reserve one field of capture alignment plus five E0 transactions.
        trace=json.loads((a/f"trace{g}.json").read_text())
        for j in range(2):
            times=[t for frame,op,n,t in trace if frame==g+j]
            prefix=math.floor((times[-1]-times[0])*3*HZ/84000000)
            assert 0<prefix<measured
            row=0 if not j else len(lag)//2
            assert costs[row][0]==31
            lag[row]+=357368+measured-prefix+math.ceil(HZ*5*(20*8/2625000+0.000003))
        script,n=re.subn(r"local lag=\{[^}]+\}","local lag={"+",".join(map(str,lag))+"}",script)
        assert n==1
        return clocked(script,parallel=variant!="serial")
    return pack

if __name__=="__main__":
    dest=ROOT/sys.argv[1]
    dest.mkdir()
    for mode in sys.argv[3:]:
        assert mode in ("serial","overlap","fast")
        for lead in (6,24):
            with tempfile.TemporaryDirectory() as tmp:
                case=Path(tmp)/str(lead)
                try:chain(W/"cpu07",case,Path(sys.argv[2]),lead,schedule(lead,mode))
                finally:shutil.copytree(case,dest/f"{mode}-{lead}")
