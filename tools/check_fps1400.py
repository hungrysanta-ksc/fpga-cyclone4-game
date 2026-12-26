# SPDX-License-Identifier: MIT
"""Ensure all dummy clocks are still zero driven by the linked sender."""
from replay_fps1400 import OUT, BASE, flow, Timed, prev, scene, patch, sys, json

def check(root):
    report={}
    for mode in ('debug','release'):
        for end in (1470,849,1583):
            seq,slots,d=scene(end)
            runs=[]
            for fw in (BASE,root):
                tx=[]
                class Sender(Timed):
                    def transfer(self,u,pc,size,user):
                        addr=u.reg_read(flow.REGS[1])
                        n=u.reg_read(flow.REGS[3])
                        if u.mem_read(addr,1)[0]==209:
                            assert 4<=n<=259 and 0x20000000<=addr<=(0x20040000 if fw==BASE else 0x20010000)-n,(hex(addr),n,fw.name)
                            assert not any(u.mem_read(addr+1,n-1))
                            tx.append((addr,n))
                        super().transfer(u,pc,size,user)
                with patch.object(flow,'Track',Sender),patch.object(flow,'ClockPeer',prev.Probe):
                    flow.run(fw,mode,seq,16000,10000,slots,d)
                runs.append(tx)
            lengths=[n for a,n in runs[1]]
            assert len(lengths)>=17 and lengths==[n for a,n in runs[0]]
            addresses=set(a for a,n in runs[1])
            assert len(addresses)==1 and not min(addresses)%4
            report[f'{mode}/{end}']=dict(address=hex(min(addresses)),blocks=len(lengths),max_len=max(lengths))
    print(report)
    (root/'sender.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':check(OUT/sys.argv[1])
