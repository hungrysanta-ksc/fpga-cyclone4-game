# SPDX-License-Identifier: MIT
"""Compare OBJ requests from linked ARM planners. SPI/ROM/PPU time is not simulated."""
from unittest.mock import patch
import struct,json,sys
from stage_nes_slots1303 import ROOT,prior,LINK
from plan_cart1106 import Machine,ELFFile,blocks,fields,palette
from unicorn import Uc,UC_HOOK_CODE
from pixels_galaga1303 import raster,collect,Resident,tiles,np,pal

class Run:
    def __init__(self,link,mode):
        src=link/mode/'link/src'
        # Intercept only the test callbacks. No per-instruction timing claim.
        hook=Uc.hook_add
        def only(u,kind,callback,*args):
            assert kind==UC_HOOK_CODE
            return hook(u,kind,callback,None,0x0807ffd0,0x0807fff0)
        with patch.object(Uc,'hook_add',only):
            m=Machine(src,palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000))
        with (src/'obj-nes-100/sd2snes.elf').open('rb') as f:
            addr=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('nes_board_id')[0]['st_value']
        m.u.mem_write(addr,b'\xa7')
        self.m=m
        self.serial=0
        self.model=Resident()
        self.images=np.zeros((2,2,1024,8,8),np.uint8)
        self.counts=[]
    def step(self,gen,parts,expected):
        m=self.m
        self.serial+=1
        m.call('nes_native165_reset',[m.state])
        m.packets=blocks(parts,generation=gen)
        m.index=m.start_token=m.spi_calls=0
        m.prepared=False
        buf=0x20015000
        for i,b in enumerate(m.packets):
            m.index=i
            if m.state_value()==2:
                assert m.call('nes_native165_prepare',[m.state,1,m.spi|1,0])==1
            m.u.mem_write(buf,b)
            assert m.call('nes_native165_packet',[m.state,i,buf,len(b)])==1,(gen,i,m.state_value())
        assert m.state_value()==4
        assert m.call('nes_resident211_begin',[m.resident,1,1,gen,m.writer|1,0])==1
        m.plans=[]
        assert m.call('nes_native_video211_plan',[m.state,m.lut,m.video,m.resident])==1,gen
        res=m.layout['nes_resident211']
        bank=m.u.mem_read(m.resident+res['target'],1)[0]
        count=0
        for target,q in m.plans:
            g,slot,tag,kind,mask,*rest=struct.unpack_from('<3H2B16B',bytes.fromhex(q))
            assert g==gen and bank==target
            count+=kind==1
            bitmap=self.images[target,int(kind==1),slot]
            bitmap.fill(0)
            if kind!=2:
                assert rest==[i//2 for i in range(16)]
                for y in range(8):
                    if (mask>>y)&1:bitmap[y]=tiles[tag,y]
        assert count==self.model.plans(parts[2]),(gen,count)
        self.counts.append(count)
        self.picture(gen,bank,parts[5],expected)
        assert m.call('nes_resident211_commit',[m.resident,self.serial,gen,bank,1])==1
    def picture(self,gen,bank,p,expected):
        m=self.m
        def get(k,size):return m.u.mem_read(m.video+m.layout['nes_native_video165'][k],size)
        maps=np.frombuffer(get('map',4096),dtype='<u2')
        table=get('hdma',get('hdma_size',1)[0])
        assert table[-1]==0
        scroll=np.array([(h,v) for n,h,v in struct.iter_unpack('<BHH',table[:-1]) for _ in range(n)])
        assert scroll.shape==(224,2)
        x=(np.arange(256)+scroll[:,0,None])&511
        y=(np.arange(224)+scroll[:,1]+1)[:,None]&255
        cell=maps[(x>>8)*1024+(y>>3)*32+((x>>3)&31)]
        pix=self.images[bank,0,cell&1023,y&7,x&7]
        bg=np.where(pix==0,0,((cell>>10)&3)*4+pix)
        output=bg.copy()
        oam=get('oam',544)
        for i in reversed(range(get('objects',1)[0])):
            x,y,slot,attr=oam[4*i:4*i+4]
            if y>=249:y-=256
            for dy in range(8):
                if not 0<=y+dy<224:continue
                pattern=self.images[bank,1,slot,7-dy if attr&128 else dy]
                for dx,col in enumerate((pattern[::-1] if attr&64 else pattern)[:256-x]):
                    if col:
                        base=bg[y+dy,x+dx]
                        output[y+dy,x+dx]=base if base and (attr&48)!=48 else 16+((attr>>1)&3)*4+col
        diff=int(np.sum(pal[np.asarray(p)[output]]!=expected))
        assert not diff,(gen,diff)

def run(limit=600):
    parts=fields('galaga',OUT=ROOT,edition=1303)
    runs=[Run(prior.LINK,'debug'),Run(LINK,'debug'),Run(LINK,'release'),Run(LINK,'debug')]
    y,x=np.indices((28,33))
    x=(x-1)%32
    for index,(i,c,m,o,nt,p,ref) in enumerate(raster()):
        if index>=limit:break
        # This scene keeps the same scroll and 28 full tile rows throughout.
        attr=(nt[0,960+(y//4)*8+x//4]>>((y&2)*2+(x&2)))&3
        parts[0]=(nt[0,32*y+x].astype(int)+256+(attr<<14)).ravel().tolist()
        parts[5]=p.tolist()
        old=collect(c,m,o,False)[2]
        new=collect(c,m,o,True)[2]
        if len(old)<=128:
            parts[2]=old
            runs[0].step(i,parts,ref)
            parts[2]=new
            runs[1].step(i,parts,ref)
        parts[2]=new
        runs[2].step(i,parts,ref)
        runs[3].step(i,parts,ref)
        assert runs[2].counts[-1]==runs[3].counts[-1]
    r=[dict(frames=len(a.counts),obj_requests=sum(a.counts),peak=max(a.counts,default=0),pixels=57344*len(a.counts)) for a in runs]
    print(r)
    if limit==600:
        assert [x['frames'] for x in r]==[319,319,600,600]
        (ROOT/'linked.json').write_text(json.dumps(dict(before_common=r[0],after_common=r[1],after_all_release=r[2],after_all_debug=r[3]),indent=2))
if __name__=='__main__':run(*map(int,sys.argv[1:]))
