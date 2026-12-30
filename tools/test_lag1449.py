# SPDX-License-Identifier: MIT
"""Replay LAG through linked ARM: compare two full banks with delayed output.

The peer advances once per SPI transaction. These are ordering and traffic
measurements, not elapsed cycles, VBlank or FPS. No E0 may substitute for DMA.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import replay_cart1446 as bench
from replay_cart1446 import cpu
from prepare_cart1448 import MODES, PRIOR
from prepare_cart1449 import ARM, BASE, OUT
from check_nes_hybrid1275 import REGS,W

DEST=OUT/'lag-tests'


def ladder():
    from ladder_lag1449 import ROOT,COUNT
    with patch.object(bench,'OUT',ROOT):
        return [bench.frame(f'lag{i:02d}') for i in range(COUNT)]


def reentry():
    from ladder_lag1449 import ROOT,RETURN_COUNT
    with patch.object(bench,'OUT',ROOT/'return'):
        frames=[bench.frame(f'lag{i:02d}') for i in range(RETURN_COUNT)]
    # Warm both physical banks with the first view. The two following
    # changes come from consecutive captures after the Mesen ladder trip.
    return [frames[0],*frames]


def directed():
    with patch.object(bench,'OUT',PRIOR):
        original=bench.frame('laga-new')
    parts,pattern,_=original
    assert len(parts[0])==28*33 and not parts[3] and not parts[7]
    used={cell&16383 for cell in parts[0]}
    # Keep the real mask, sprites, palette, raster and CHR bytes. Model new
    # background cells using other nonempty tiles from this same room.
    tags=[k for k in range(256,512) if k not in used and any(pattern[16*k:16*k+16])]
    yield original
    yield original
    for i,n in enumerate((7,7,12,4,7)):
        alt=parts[:]
        alt[0]=parts[0][:]
        for row in range(4,14):
            for x in (10,11):
                j=33*row+x
                alt[0][j]=(alt[0][j]&0xc000)|tags[12*i+((row-4)*2+x-10)%n]
        yield alt,pattern,None
    yield original
    yield original


def mixed():
    # Real NPC changes plus the directed BG stress. The original room
    # captures in ladder() always retain the unmodified pin comparisons.
    real=ladder()
    stress=list(directed())
    assert 3<=len(real)<=len(stress)
    sequence=real[:2]
    for (src,pattern,_),(p,ref,_) in zip(real[2:],stress[2:]):
        assert pattern==ref and len(src[0])==len(p[0])
        sequence.append(([p[0],*src[1:]],pattern,None))
    return sequence


class Schedule(cpu.Trial):
    board=0xc7

    def start(self):
        self.fence=False
        self.stop_after=0
        self.loans=0
        self.probes=[]
        super().start()
        self.markers=[]
        self.acks=0
        exchange=self.peer.exchange
        def trace(tx,t):
            op=tx[0]
            if op==0xe1:self.peer.delay=self.credit
            rx=exchange(tx,t)
            if op==0xe1:
                if tx[1]==3:
                    assert not self.fence
                    self.fence=True
                    self.loans=0
                    self.probes=[]
                    due,body=self.peer.pending[-1]
                    self.peer.pending[-1]=max(t+self.hold,due),body
                    name='seal'
                elif tx[1]==7:name='tile'
                elif tx[2]==2:name='map'
                else:name='begin' if tx[1]==1 else 'tail'
            elif op==0xe0:
                used=int.from_bytes(rx[3:5],'big')-int.from_bytes(rx[5:7],'big')
                assert 0<=used<=4
                # Match B210_COMPLEX. Earlier queued transfers still count
                # as queue probes even after the SEAL command was sent.
                name='display_e0' if self.fence and used<=1 else 'queue_e0'
                if self.fence:self.probes.append(self.loans)
                if self.fence and not used:
                    assert rx[7:9]==b'\x01\x03' and int.from_bytes(rx[15:17],'little')==self.peer.generation
                    self.fence=False
                    self.acks+=1
            elif op==0xe9:name='request'
            elif op==0xe8:name='e8'
            elif op==0xea:
                assert not self.fence and self.acks==self.peer.generation
                name='ea'
            else:return rx
            self.markers.append((t,name,len(tx)))
            return rx
        self.peer.exchange=trace

    def transfer(self,uc,addr,size,userdata):
        if self.fence:
            op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
            assert op!=0xd3
            if op==0xd2:self.loans+=1
        super().transfer(uc,addr,size,userdata)
        if self.fence and self.stop_after and self.loans==self.stop_after:
            uc.mem_write(W-8,b'\0')
            self.cut='rejected'

    def play_frame(self,g):
        self.markers=[]
        start=len(self.trace)
        t=self.t
        ok=super().play_frame(g)
        if not ok:return False
        assert self.acks==g and self.peer.retired==self.peer.sent and self.peer.max_used<=4
        tx=self.trace[start:]
        events=self.markers
        num=Counter(event for _,event,_ in events)
        seq=[(at-t,name) for at,name,_ in events if name in ('request','tile','map','seal','ea')]
        slots=cpu.video.decode(tx)
        def first(event):return next((at for at,name in seq if name==event),None)
        before=first('tile')
        assert before and first('request')<before<first('seal')<first('ea')
        assert self.probes and max(self.probes)<=40
        self.rows.append(dict(frame=g,order=seq,loans=self.probes[:14],queue_e0=num['queue_e0'],display_e0=num['display_e0'],
                              e8=num['e8'],tile_bytes=sum(32 if k[0] else 16 for k in slots),
                              map_before_tile=sum(1 for at,e in seq if e=='map' and at<before),
                              map_while_tiles=sum(1 for at,e in seq if e=='map' and first('request')<at<before),
                              e1_bytes=sum(len(q) for q in tx if q[0]==225),
                              request=first('request'),tile=before,seal=first('seal'),ea=first('ea'),
                              map_wire_while_tiles=sum(size for at,e,size in events if e=='map' and first('request')<at-t<before),
                              reuse=sum(q[:2]==b'\xe1\x09' for q in tx),
                              queue_to_tile=sum(e=='queue_e0' and at-t<before for at,e,size in events),
                              e0_bytes=20*(num['queue_e0']+num['display_e0'])))
        return True


def dirty(frames):
    yield 255
    for (_,a,_),(_,b,_) in zip(frames,frames[1:]):
        assert len(a)==len(b)==8192
        yield sum(1<<k for k in range(8) if a[k*1024:(k+1)*1024]!=b[k*1024:(k+1)*1024])


def tail_guards(m,frames):
    # Changing a tail sprite or palette invalidates reuse on both banks
    # until each bank has observed the same new display content.
    def change(frame,tail=False):
        parts,pattern,_=frame
        p=parts[:]
        if tail:
            assert len(parts[2])>32
            p[2]=parts[2][:-4]
        else:
            p[5]=parts[5][:]
            p[5][1]^=1
        return p,pattern,None
    check=frames[:3]+[change(frames[3],True),change(frames[4]),*frames[2:5]]
    row=run(m,check,9,68)
    assert not any(r['reuse'] for r in row['frames'][3:7])
    return dict(guard_pixels=row['pixels_cgram'],reuse=[r['reuse'] for r in row['frames']])


def background(parts,pattern,bank,scroll):
    """Compare source BG to uploaded tiles after HDMA, even behind sprites."""
    from struct import unpack_from
    assert not parts[3] and not parts[7]  # no special BG or raw lines in these fixtures
    colors=bytearray()
    tiles,page=bank
    for y,(h,vofs) in enumerate(bench.scroll_rows(scroll)):
        source_y=parts[1][y]
        raster=parts[4][y]
        fine=(raster>>30)&7
        # Coarse scroll may be rebased by whole tiles on the destination ring.
        sy=(y+vofs)&255
        assert h&7==fine and sy&7==source_y&7,('phase',y,h,sy,fine,source_y)
        assert (raster>>36)&8
        for x in range(0 if (raster>>36)&2 else 8,256):
            u=x+fine
            w=parts[0][33*(source_y>>3)+(u>>3)]
            addr=16*(w&0x3fff)+(source_y&7)
            bit=7-(u&7)
            ref=((pattern[addr]>>bit)&1)+2*((pattern[addr+8]>>bit)&1)
            if ref:ref+=4*((w>>14)&3)
            sx=(x+h)&511
            at=2048*(sx>>8)+64*(sy>>3)+2*((sx>>3)&31)
            dst=unpack_from('<H',page,at)[0]
            tile=tiles[0,dst&1023]
            bit=7-(sx&7)
            color=((tile[sy&7]>>bit)&1)+2*((tile[8+(sy&7)]>>bit)&1)
            if color:color+=4*((dst>>10)&3)
            assert ref==color,('background',y,x,ref,color)
            colors.append(color)
    return colors


def map_guard(parts,pattern,bank,scroll,ref):
    """A matching +1-tile rebase passes. The same map without that HDMA fails."""
    from struct import pack_into,unpack_from
    old=bank[1]
    page=bytearray(4096)
    for x in range(64):
        a=2048*(x>>5)+2*(x&31)
        nx=(x+1)%64
        b=2048*(nx>>5)+2*(nx&31)
        for row in range(0,2048,64):
            page[b+row:b+row+2]=old[a+row:a+row+2]
    hdma=bytearray(scroll)
    for off in range(0,len(hdma),5):
        if not hdma[off]:break
        pack_into('<H',hdma,off+1,(unpack_from('<H',scroll,off+1)[0]+8)&511)
    changed=(bank[0],page)
    assert page!=old and background(parts,pattern,changed,hdma)==ref
    try:
        background(parts,pattern,changed,scroll)
    except (AssertionError,KeyError):
        return
    raise AssertionError('stale scroll unexpectedly passed')


def logical_output(parts,pattern,bank,scroll,oam,count,px,guard):
    bg=background(parts,pattern,bank,scroll)
    if guard:map_guard(parts,pattern,bank,scroll,bg)
    # OAM positions, priority, masks, inactive bytes and high table must
    # match. Replace only a visible object's physical slot by its 2bpp rows.
    sprites=bytearray(oam)
    for i in range(count):
        at=4*i+2
        sprites.extend(bank[0][1,oam[at]])
        sprites[at]=0
    return sha256(bg+sprites+px).hexdigest()


def run(m,frames,credit,hold):
    m.credit=credit
    m.hold=hold
    m.rows=[]
    checks=[]
    picture=cpu.picture
    def validate(parts,bank,scroll,oam,count):
        px=picture(parts,bank,scroll,oam,count)
        if getattr(m,'equivalent',False):
            pattern=frames[len(checks)][1]
            guard=not checks and not m.guarded
            checks.append(logical_output(parts,pattern,bank,scroll,oam,count,px,guard))
            m.guarded=True
            m.rows[len(checks)-1]['layout']=sha256(bank[1]+scroll+oam).hexdigest()
        else:
            checks.append(sha256(bank[1]+scroll+oam+px).hexdigest())
        return px
    upload=cpu.video.upload
    tails=[None,None]
    def check_target(tx,bank,oam,cgram,pattern):
        index=len(checks)
        reuse=[q for q in tx if q[:2]==b'\xe1\x09']
        if reuse:
            q,=reuse
            assert index>=2 and int.from_bytes(q[-6:-2],'little')==index-1
            assert q[2]==4 and len(q)==135
            assert not any(r[0]==225 and r[2] in (3,4) and r[1]!=9 for r in tx)
        scroll=upload(tx,bank,oam,cgram,pattern)
        value=bytes(oam[112:]+cgram)
        if reuse:assert tails[0]==tails[1]==value
        tails[index%2]=value
        return scroll
    with patch.object(cpu,'picture',validate),patch.object(cpu.video,'upload',check_target):
        data=cpu.play(m,m.board,frames,mark_unchanged=False,dirty_pages=list(dirty(frames)))
    assert len(m.rows)==len(checks)==len(frames)
    assert m.calls.count(224)==sum(r['queue_e0']+r['display_e0'] for r in m.rows)+1
    for row,metrics in zip(m.rows,data['trace'],strict=True):
        row['map_bytes']=metrics[0]
        row['rows']=metrics[4]
    sums={k:sum(r[k] for r in m.rows[2:]) for k in
        ('queue_e0','display_e0','e8','reuse','queue_to_tile','map_wire_while_tiles','e0_bytes','map_before_tile','map_while_tiles','tile_bytes','map_bytes','e1_bytes')}
    return dict(credit=credit,hold=hold,warm=sums,frames=m.rows.copy(),pixels_cgram=data['pixels_sha256'],outputs=checks)


def guards(m):
    blocks=m.source
    def boot():
        m.restart(blocks)
        m.uc.mem_write(m.symbols['nes_board_id'],bytes([m.board]))
        assert m.play_frame(1) and m.play_frame(2)
        return list(m.trace)
    for fault in ('stop','identity','loan22'):
        cold=boot()
        if fault=='loan22':m.stop_after=22
        else:m.cut=fault
        assert not m.play_frame(3) and m.cut=='rejected'
        if fault=='loan22':assert m.loans==22
        assert boot()==cold
        assert m.play_frame(3)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--reference',action='store_true')
    ap.add_argument('--equivalent',action='store_true',
                    help='Compare per-line BG and OAM content regardless of physical slot numbers')
    ap.add_argument('--second',type=Path,help='Also compare this second candidate to 1448')
    choices=ap.add_mutually_exclusive_group()
    choices.add_argument('--ladder',action='store_true')
    choices.add_argument('--mixed',action='store_true')
    choices.add_argument('--reentry',action='store_true')
    ap.add_argument('--board',type=lambda x:int(x,0),default=0xc7)
    ap.add_argument('--candidate',type=Path,default=ARM)
    args=ap.parse_args()
    frames=ladder() if args.ladder else mixed() if args.mixed else reentry() if args.reentry else list(directed())
    report={}
    tail={}
    links={}
    oracle=None
    versions=[('1448',BASE),('repeat' if args.reference else 'candidate',BASE if args.reference else args.candidate)]
    if args.second:versions.append(('second',args.second))
    for version,arm in versions:
        report[version]={}
        for mode in MODES:
            elf=arm/mode/'link/src/obj-nes-100/sd2snes.elf'
            links[version+'-'+mode]=sha256(elf.read_bytes()).hexdigest()
            m=Schedule(arm,mode,cpu.layout(arm,mode))
            m.board=args.board
            m.equivalent=args.equivalent
            m.guarded=False
            profiles=[]
            for credit,hold in ((2,2),(9,68),(19,120)):
                row=run(m,frames,credit,hold)
                profiles.append(row)
                print(version,mode,credit,row['warm'],flush=True)
                if oracle is None:oracle=row
                assert oracle['pixels_cgram']==row['pixels_cgram'] and oracle['outputs']==row['outputs']
            guards(m)
            if not (args.ladder or args.mixed or args.reentry):tail[version,mode]=tail_guards(m,frames)
            assert sha256(elf.read_bytes()).hexdigest()==links[version+'-'+mode]
            report[version][mode]=profiles
        assert report[version]['debug']==report[version]['release']
    if tail:
        assert len({row['guard_pixels'] for row in tail.values()})==1
        assert all(tail[k,'debug']==tail[k,'release'] for k in report)
    if args.reference:assert report['1448']==report['repeat']
    DEST.mkdir(parents=True,exist_ok=True)
    name='reference' if args.reference else 'comparison'
    if not args.reference and args.candidate.name!='trial':name=args.candidate.name+'-'+name
    if args.ladder:name='ladder-'+name
    if args.mixed:name='mixed-'+name
    if args.reentry:name='reentry-'+name
    if args.board!=0xc7:name=f'{args.board:02x}-'+name
    extra={}
    if args.second:
        name=args.second.name+'-vs-'+name
        extra['second_profile']=args.second.name
    if args.equivalent:
        name='equivalent-'+name
        extra['line_checks']=len(frames)*224
        extra['pin_frames']=sum(pins is not None for _,_,pins in frames)
        extra['rebase_guard']=True
        extra['changed_layouts']={key:[r['frame'] for r,ref in zip(
            cases['debug'][0]['frames'],oracle['frames'],strict=True) if r['layout']!=ref['layout']]
            for key,cases in report.items()}
    scene='sequential restored room captures' if args.ladder else 'real slot + directed tile changes'
    if args.mixed:scene='real sprites plus directed BG changes'
    if args.reentry:scene='post-ladder captures, first view repeated to warm both banks'
    (DEST/(name+'.json')).write_text(json.dumps(dict(source=scene,board=f'{args.board:02x}',
        units='SPI transaction ordinals, not timing or FPS',guards=['STOP','identity','STOP at D2 loan 22','both banks cold restart'],
        links=links,profile='1448' if args.reference else args.candidate.name,
        tail_guards={k:v for (k,m),v in tail.items() if m=='debug'},versions=report,**extra),indent=1)+'\n')
    print('PASS: both modes, queue, ACK, STOP, restored banks, map/OAM/scroll/pixel/CGRAM')

if __name__=='__main__':main()
