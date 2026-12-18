# SPDX-License-Identifier: MIT
"""Corrupt an E8 checksum and interrupt input borrowed after empty E8."""
from wire_galaga1304 import Trial,REGS,W,pictures,Machine,palette,baseline,blocks,root,link,json
from itertools import islice

class Fault(Trial):
    def transfer(self,uc,addr,size,userdata):
        op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        rx=uc.reg_read(REGS[2])
        borrowed=op==0xd1 and self.in_lend
        super().transfer(uc,addr,size,userdata)
        if self.cut=='e8_crc' and op==0xe8 and self.in_lend:
            uc.mem_write(rx+19,bytes([uc.mem_read(rx+19,1)[0]^1]))
        elif self.cut=='lend_stop' and borrowed:
            uc.mem_write(W-8,b'\0')
        elif self.cut=='lend_crc' and borrowed:
            uc.mem_write(rx+1,bytes([uc.mem_read(rx+1,1)[0]^1]))
        else:return
        self.cut='rejected'

def main():
    layout=Machine(baseline.LINK/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    src=[blocks(p,generation=g) for g,(_,p,_) in enumerate(islice(pictures(),1,45,2),1)]
    results={}
    for ed in (1304,1305):
        for mode in ('debug','release'):
            t=Fault(link(ed),mode,layout)
            t.restart(src)
            for i in (1,2):assert t.play_frame(i)
            cold=t.trace.copy()
            case={}
            for key in ('e8_crc','lend_crc','lend_stop'):
                t.restart(src)
                for i in (1,2):assert t.play_frame(i)
                t.cut=key
                for gen in range(3,len(src)+1):
                    if not t.play_frame(gen):break
                assert t.cut=='rejected' and t.calls.count(234)==gen-1,(key,gen)
                case[key]=gen
                t.restart(src)
                for i in (1,2):assert t.play_frame(i)
                assert t.trace==cold
            print(ed,mode,case,flush=True)
            results[str(ed)+mode]=case
    (root(1304)/'fault.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main()
