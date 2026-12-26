# SPDX-License-Identifier: MIT
"""Linked ARM + measured ROM grant slots. Synthetic credits and SPI timing, not display FPS."""
from prepare_fps1370 import *
from session_fps1368 import Replay,Machine,palette,blocks,fields,execute,inspect_plans,rom,CARTS,GAMES,sha
from wire_galaga1304 import Delayed,REGS
from capture_fps1370 import state
from bisect import bisect_left
from collections import Counter
import re,json,struct

PERIOD=341*262*4
HZ=22000 # cycles / ms
def ms(n): return round(n/HZ,4)
def schedule(root,key):
    log=(root/(key+'-vsim.log')).read_text(errors='replace')
    n,a,b,c=map(int,re.search(r'FILL clocks=(\d+) grants=(\d+) replies=(\d+) visible=(\d+)',log).groups())
    assert '# PASS pin capture' in log and 'Errors: 0' in log and 340000<n<PERIOD
    pairs=[tuple(map(int,row.split())) for row in (root/(key+'-slots.txt')).read_text().splitlines()]
    assert len(pairs)==b and b<=a<=b+1 and pairs==sorted(pairs)
    assert all(0<e-s<=7 for s,e in pairs)
    return dict(cycles=n,grants=a,replies=b,active=c),pairs

def compare_pins(ref,cur):
    a,b=ref.read_bytes().splitlines(),cur.read_bytes().splitlines()
    assert len(a)==len(b)>76000
    changed=0
    for x,y in zip(a,b):
        if x==y:continue
        r,s=x.split(),y.split()
        assert r[0]==s[0] and r[2:]==s[2:]
        p,q=int(r[1],16),int(s[1],16)
        assert not p>>274&1 and p^q==1<<273
        changed+=1
    return dict(samples=len(a),idle_valid_differences=changed)

def reconstruct(key,root,mode,src):
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(src/(key+'-pins.txt')).read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    parts=fields(key,OUT=src,edition=1117)
    pattern=bytearray(rom('kuro').read_bytes()[16+2**19:]*2)
    pattern[:4096]=state(key)[784:4880]
    r=execute(root,mode,'kuro',parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=inspect_plans({'kuro':pixels},pattern,explicit_alt=True))
    assert r['valid'] and r['reconstructed_pixels']==57344 and not r['reconstructed_mismatches'],r
    return r

def requests(payload):
    # Decode the actual compact or full E9, including alternate low-plane tags.
    data=payload[4:-4]
    for _ in range(payload[3]):
        op=data[0]
        kind=op&3
        ext=not op&128
        alt=data[1] if ext else 0
        length=16+alt.bit_count()*2 if ext else (3 if kind>=2 else 7+kind)
        d,data=data[:length],data[length:]
        if kind==3:continue
        if kind==2:
            yield [None]*16
            continue
        tag=int.from_bytes(d[5+ext:7+ext],'little')
        mask=d[7+ext] if kind else 255
        j=16
        tags=[]
        for row in range(8):
            low=tag
            if alt>>row&1:
                low=int.from_bytes(d[j:j+2],'little')
                j+=2
            tags.extend([low,tag] if mask>>row&1 else [None,None])
        yield tags+[None]*(16*kind)
    assert not data

class ClockPeer(Delayed):
    def __init__(self,slots,offset,slow):
        super().__init__()
        self.slots=slots
        self.edges=[s for s,_ in slots]
        self.now=offset
        self.first=None
        self.ready={}
        self.stats=Counter()
        self.slow=slow
    def grant(self,at):
        frame,pos=divmod(at,PERIOD)
        i=bisect_left(self.edges,pos)
        if i==len(self.edges):frame+=1;i=0
        s,e=self.slots[i]
        self.stats['wait']+=frame*PERIOD+s-at
        self.stats['reply']+=e-s
        self.stats['rom']+=1
        return frame*PERIOD+e
    def exchange(self,tx,t):
        self.advance(t)
        if tx[0]==0xe8:
            self.stats['e8']+=1
            busy=self.jobs and self.start<self.ready[self.jobs[0][3]]
            self.ready_at=t+1 if busy else 0
            if busy:
                self.stats['poll_busy']+=self.cost
                self.now+=self.slow
        rx=super().exchange(tx,t)
        if tx[0]==0xe9:
            if self.first is None:self.first=self.start
            at=self.now
            tiles=iter(requests(tx))
            for _,_,n,token in self.jobs:
                while n:
                    tags=next(tiles)
                    n-=len(tags)
                    for tag in tags:
                        if tag is not None:
                            if tag>=256:at=self.grant(at)
                            else:at+=1;self.stats['ram']+=1
                        at+=3
                    at+=32 # mailbox + modeled tile staging
                self.ready[token]=at
            assert not list(tiles)
        if tx[0]==0xe1 and tx[1]==3:self.seal=self.start
        return rx

class Timed(Replay):
    unmetered=False
    def call(self,name,args):
        self.prior=0
        return super().call(name,args)
    def transfer(self,u,pc,size,user):
        n=u.reg_read(REGS[3])
        op=u.mem_read(u.reg_read(REGS[1]),1)[0]
        p=self.peer
        if not isinstance(p,ClockPeer):return super().transfer(u,pc,size,user)
        p.now+=round((self.insns-self.prior)*22*2/84)
        self.prior=self.insns
        p.start=p.now
        # Run 1 measured 20 B 106.25 us, 8 B 70.58 us. Longer messages use
        # the observed SPI byte rate. Assume 2 ARM clocks/instruction outside calls.
        p.cost=round((45.3+3.04762*n)*22)
        p.now+=p.cost
        super().transfer(u,pc,size,user)
def trial(arm,mode,folder,key,slots,slow=0,offset=0):
    layout=Machine(arm/(mode+'/link/src'),palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    t=Timed(arm,mode,layout)
    t.restart([blocks(fields(key,OUT=folder,edition=1117),generation=1)])
    p=t.peer=ClockPeer(slots,offset,slow)
    assert t.play_frame(1) and p.sent==p.retired
    st=p.stats
    return dict(rom=st['rom'],ram=st['ram'],grant_wait_ms=ms(st['wait']),rom_response_ms=ms(st['reply']),
                e8=st['e8'],busy_e8=p.empty,busy_spi_ms=ms(st['poll_busy']),e9_to_seal_ms=ms(p.seal-p.first),
                output=sha(b''.join(tx for tx in t.trace if tx[0]==0xe9)))
if __name__=='__main__':
    root=OUT/sys.argv[1]
    for k in ['u3030','u1470']:
        for link in ('wide1','baseline1','wide2','baseline2'):
            if not (root/link/f'{k}-slots.txt').exists():continue
            desc,slots=schedule(root/link,k)
            print(k,link,desc,trial(OUT/sys.argv[2],'debug',root/'wide1',k,slots),flush=True)
