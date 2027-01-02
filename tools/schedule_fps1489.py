# SPDX-License-Identifier: MIT
"""Run the actual ARM receive loop against paced final receipts. No FPS model."""
from check_fps1489 import q,patch,unpack,fold,frames,OUT,PRIOR
from wire_galaga1304 import REGS,crc
from struct import unpack_from
import json

class Meter(q.c.Trial):
    def start(self):
        self.rows=[]
        self.step=0
        self.post=False
        self.saved={}
        self.first_pop={}
        self.sizes=[]
        super().start()
    def call(self,name,*a,**kw):
        if name=='nes_runtime165_step':self.step+=1
        return super().call(name,*a,**kw)
    def transfer(self,uc,addr,size,userdata):
        _,tp,rp,n=(uc.reg_read(r) for r in REGS)
        tx=bytes(uc.mem_read(tp,n))
        op=tx[0]
        if op==0xd3:
            assert not self.post
            self.saved[self.cursor]=self.step-self.first_pop[self.cursor]
            self.sizes.append([0,None])
        super().transfer(uc,addr,size,userdata)
        if self.sizes and self.sizes[-1][1] is None:
            self.sizes[-1][0]+=n
            if op==0xe8 and uc.mem_read(rp+3,1)[0]==2 and not uc.mem_read(rp+6,1)[0]:
                self.sizes[-1][1]=self.t
        if op==0xd2:
            if self.index==len(self.blocks)-1:self.first_pop[self.cursor]=self.step
            if self.index<=3:
                sample=(self.cursor,10+self.cursor,127 if self.cursor==3 else 50+self.cursor)
                reply=bytearray(uc.mem_read(rp,8))
                reply[5]=(reply[5]&1)|(sample[self.index-1]<<1)
                reply[7]=crc(reply[1:7],8)
                uc.mem_write(rp,bytes(reply))
            if self.post:self.rows[-1]['blocks']+=1
        if op==0xe1 and tx[1]==3:
            assert not self.post
            self.post=True
            due,b=self.peer.pending[-1]
            self.peer.pending[-1]=(max(due,self.t+self.lag),b)
            self.rows.append(dict(blocks=0,polls=[]))
        if self.post and op==0xe0:
            row=self.rows[-1]
            row['polls'].append(row['blocks'])
            if self.peer.sent==self.peer.retired:self.post=False
        if op==0xea:assert not self.post

def compare(lag):
    root=OUT/'fixed'
    mode='debug'
    f=frames('mixed')[:10]
    report=[]
    for folder in (PRIOR,OUT):
        root=folder/'fixed'
        t=Meter(root,mode,q.c.layout(root,mode))
        t.lag=lag
        with patch.object(q.c,'unpack_raw_rows',unpack),patch.object(q.c,'picture',fold),patch.object(q.c.video,'upload',q.b.masked):
            data=q.c.play(t,162,f,False,dirty_pages=[255]*len(f))
        print(folder.name,lag,t.saved,t.rows[2:-1],flush=True)
        assert len(t.rows)==len(f) and not t.post
        assert all(x[1] for x in t.sizes) and len(t.sizes)==len(f)
        for row in t.rows[2:-1]:
            assert row['polls'][0]==(17 if folder==PRIOR else 3)
            if folder==OUT:
                assert row['blocks']<=25
                assert all(0<=b-a<=2 for a,b in zip(row['polls'],row['polls'][1:]))
        report.append(dict(frames=t.rows,steps=list(t.saved.values()),max_credit=t.peer.max_used,end_check_bytes=[x[0] for x in t.sizes]))
        if folder==PRIOR:
            ref=data['pixels_sha256']
            continue
        assert data['pixels_sha256']==ref
        buf=t.uc.mem_read(t.symbols['ptrcache'],7616)
        a=unpack_from('<18I',buf,392)
        agg=[x+y for x,y in zip(a[:9],a[9:])]
        n=len(f)
        print('metrics',agg,flush=True)
        assert agg[:7]==[n,n,n,n-1,55,155,502],agg
        from measure_fps1489 import phases
        ts=phases(buf,n)
        assert ts['groups']['normal']['start_offer']['valid']==n-1
        assert agg[8]&65535==sum(v['blocks'] for v in t.rows)
        assert agg[8]>>16==sum(len(v['polls'])-1 for v in t.rows)
        assert t.saved[1]==1 and max(t.saved.values())<=1
        if lag==2:assert not any(list(t.saved.values())[1:])
    return report
def guards():
    f=frames('mixed')[:5]
    result=[]
    for mode in ('debug','release'):
        for fault in ('stop','identity'):
            root=OUT/'fixed'
            t=q.c.Trial(root,mode,q.c.layout(root,mode))
            t.restart([q.c.video.blocks(p,generation=i+1) for i,(p,_,_) in enumerate(f)])
            t.uc.mem_write(t.symbols['nes_board_id'],bytes([162]))
            for i in (1,2):assert t.play_frame(i)
            t.cut=fault
            assert not t.play_frame(3) and not t.peer.rearmed and t.cut=='rejected'
            result.append([mode,fault])
    return result

if __name__=='__main__':
    tests={str(lag):compare(lag) for lag in (2,85)}
    tests['guards']=guards()
    (OUT/'schedule.json').write_text(json.dumps(tests,indent=2))
