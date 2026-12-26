# SPDX-License-Identifier: MIT
"""ARM with recorded MXR grant windows, varying SPI divisor and entry phase.
The two-transaction queue peer is independent of the 65816 timing experiment."""
from verify_fps1371 import BASE,OUT,SRC,SEQS,source,layout,sys,json
from measure_fps1370 import ClockPeer,REGS,Timed,Replay,schedule,ms,PERIOD
class Link(Timed):
    def transfer(self,u,pc,size,user):
        n=u.reg_read(REGS[3])
        op=u.mem_read(u.reg_read(REGS[1]),1)[0]
        p=self.peer
        if not isinstance(p,ClockPeer):return Replay.transfer(self,u,pc,size,user)
        p.now+=round((self.insns-self.prior)*22*2/84)
        self.prior=self.insns
        p.start=p.now
        p.cost=round((45.3+8000*n/self.khz)*22)
        p.now+=p.cost
        if op==211:p.commit=p.now
        Replay.transfer(self,u,pc,size,user)
def trial(root,keys,khz,phase):
    t=Link(root,'debug',layout(root,'debug'))
    t.khz=khz
    t.restart(source(keys))
    p=t.peer=ClockPeer([],0,0)
    rows=[]
    for i,key in enumerate(keys,1):
        _,p.slots=schedule(SRC,key)
        p.edges=[s for s,_ in p.slots]
        p.first=None
        p.now=phase
        p.stats.clear()
        p.empty=0
        p.commit=None
        assert t.play_frame(i) and p.sent==p.retired and not p.pending
        assert p.commit<=p.first<=p.seal
        st=p.stats
        rows.append(dict(key=key,commit_to_first_e9_ms=ms(p.first-p.commit),e9_to_seal_ms=ms(p.seal-p.first),
             commit_to_seal_ms=ms(p.seal-p.commit),rom=st['rom'],ram=st['ram'],grant_wait_ms=ms(st['wait']),
             rom_response_ms=ms(st['reply']),e8=st['e8'],busy_e8=p.empty,busy_spi_ms=ms(st['poll_busy'])))
    return rows
if __name__=='__main__':
    arm=OUT/sys.argv[1]
    result=dict(scope='Measured MXR grants repeated per sample. Simulated 2 CPI, 45.3us setup plus wire, 2-transfer credit. Costs overlap. No physical FPS.')
    for name,keys in SEQS.items():
        data=result[name]={}
        for pos in (0,PERIOD//2):
            group=data[pos]={}
            for tag,path,rate in [('1370',BASE,2625),('slow1371',arm,2625),('1371',arm,5250)]:
                group[tag]=r=trial(path,keys,rate,pos)
                print(name,pos,tag,r[2],flush=True)
            for a,b in zip(group['1370'],group['1371']):
                assert a['ram']==b['ram'] and a['rom']>=b['rom']
    (arm/'grants.json').write_text(json.dumps(result,indent=2)+'\n')
