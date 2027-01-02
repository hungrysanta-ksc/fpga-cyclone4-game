# SPDX-License-Identifier: MIT
"""Re-render pinned frames and late attack OAM with the linked ARM planner."""
from arm_fps1489 import OUT,PRIOR,patch
from arm_fps1486 import OUT as CPU
import check_fps1486 as a
import check_fps1487 as b
from check_fps1486 import q,prev,frames,unpack,fold,run
import sys,json

def trace(root,m,f,chip):
    with patch.object(q.b,'fold',fold),patch.object(q.c,'unpack_raw_rows',unpack):
        data,tx,cost=run(root,m,f,chip)
    bulk=[sum(p[:3]==bytes([225,7,1]) for p in row) for row in tx]
    obj=[v['obj_tiles'] for v in data['tiles']]
    return dict(n=len(f),pixels=data['pixels_sha256'],obj=sum(obj),bulk=sum(bulk),heavy=sum(v>10 for v in bulk),
        wire=sum(len(p) for row in tx for p in row),thumb=cost),tx

def workloads(t):
    report={}
    attack=prev.make_frames()
    for key,chip in [('late'+str(i),162) for i in range(0,200,50)]+[('mixed',162),('wave',162),('stress',162),('mn4',152),('m36',124)]:
        f=attack[int(key[4:]):int(key[4:])+50] if key.startswith('late') else frames(key)
        pair=[]
        for root,mode in [(PRIOR/'fixed','release'),(OUT/t,'release'),(OUT/t,'debug')]:
            if t!='fixed' and mode=='debug':continue
            data,tx=trace(root,mode,f,chip)
            if pair:assert pair[0]['pixels']==data['pixels']
            if mode=='debug':assert tx==prior and dict(pair[-1],thumb=0)==dict(data,thumb=0)
            print(key,root.parent.name,mode,*list(data.values())[2:],flush=True)
            pair.append(data)
            prior=tx
        report[key]=pair
        (OUT/(t+'-work.json')).write_text(json.dumps(report,indent=2))


def client_check():
    # Reuse the installed 1486 receiver for both senders. No MIF change.
    import client_fps1476 as c
    from shutil import copyfile
    dst=OUT/'cpu/active/v47'
    dst.mkdir(parents=True,exist_ok=True)
    copyfile(CPU/'v47/release/client/sink-program.hex',dst/'sink-program.hex')
    attack=prev.make_frames()
    result={}
    for label,f in [('wave',frames('wave')),('mixed',frames('mixed'))]+[('late'+str(i),attack[i:i+50]) for i in range(0,200,50)]:
        compare=[]
        for root in (PRIOR,OUT):
            name=label+root.name[-4:]
            base=q.c.Trial
            with patch.multiple(c,BASE=OUT/'cpu',OUT=OUT,sample=lambda key:(f,None),fold=fold),patch.object(q.c,
                  'Trial',lambda ignored,m,l:base(root/'fixed',m,q.c.layout(root/'fixed',m))):
                rows=c.check(name,'fixed')
            if compare:assert [x['rgb'] for x in prior]==[x['rgb'] for x in rows]
            prior=rows
            lines=(OUT/('client-'+name+'-fixed')/'events.csv').read_text().splitlines()
            sizes=[int(l.split(',')[2])%65536 for l in lines if ',dma,' in l]
            compare.append(dict(frames=len(f),dma=len(sizes),dma_bytes=sum(sizes),post_seal_bytes=sum(sum(x['dma']) for x in rows),
                begin_ack=sum(x['begin_ack'] for x in rows),seal_ack=sum(x['seal_ack'] for x in rows),
                latest=max(x['scanline'] for x in rows)))
        result[label]=compare
        (OUT/'clients.json').write_text(json.dumps(result,indent=2))

def boundaries():
    # Move the single exception across an actual full-height sprite.
    # Exercise top/bottom, aligned and unaligned starts, V-flip and
    # both sides of the touched bands, with cold, identical slot IDs.
    from copy import deepcopy
    sample=next(f for f in prev.make_frames() if any(
        (o>>38)&255==255 and 16<(o>>13&511)<200 for o in f[0][2]))
    word=next(o for o in sample[0][2] if (o>>38)&255==255 and 16<(o>>13&511)<200)
    count=0
    for offset in (0,1,7,8,15,16,215,216):
        suite=[]
        for flip in (0,128):
            for y in sorted({0,223,offset-1,offset,offset+7,offset+8} & set(range(224))):
                parts,pattern,pix=deepcopy(sample)
                parts[2]=[(word&~((511<<13)|(128<<30)))|(offset<<13)|(flip<<30)]
                # Rebuild original pixels independently using the tile planes.
                px=bytearray([parts[5][0]])*57344
                attr=(parts[2][0]>>30)&255
                tag=(word&8191)|((word>>49&1)<<13)
                x=word>>22&255
                for row in range(8):
                    a=16*tag+(7-row if flip else row)
                    for col in range(min(8,256-x)):
                        bit=col if attr&64 else 7-col
                        c=(pattern[a]>>bit&1)+2*(pattern[a+8]>>bit&1)
                        if c:px[(offset+row)*256+x+col]=parts[5][16+(attr&3)*4+c]
                raw=bytes(j%64 for j in range(256))
                parts[4][y]=1<<49
                parts[7]=list(raw)
                px[y*256:y*256+256]=raw
                suite.append((parts,pattern,bytes(px)))
        ref,tx=trace(PRIOR/'fixed','release',suite,162)
        got,tx2=trace(OUT/'fixed','release',suite,162)
        assert got['pixels']==ref['pixels'] and tx[:2]==tx2[:2]
        # Warm banks may skip ONLY the redundant blank. E9 batch, SPI
        # CRC, sequence and bulk tokens reflect that intentional deletion.
        def ordinary(row):
            return sorted([p[1:3]+p[5:-2] for p in row if p[0]==225 and p[1]!=7],key=lambda p:p[1])
        for a0,b0 in zip(tx,tx2,strict=True):
            assert ordinary(a0)==ordinary(b0),([p[:22].hex() for p in a0],[p[:22].hex() for p in b0])
            old=[p[1:3]+p[11:17] for p in a0 if p[:2]==bytes([225,7])]
            new=[p[1:3]+p[11:17] for p in b0 if p[:2]==bytes([225,7])]
            assert old==new or old==[bytes([7,0,0,0,4,0,16,0])]+new,(old,new)
        mirror,tx3=trace(OUT/'fixed','debug',suite,162)
        assert mirror['pixels']==got['pixels'] and tx2==tx3
        count+=len(suite)
        print('boundary',offset,count,flush=True)
    (OUT/'boundaries.json').write_text(json.dumps(dict(frames=count)))

def tests(test):
    with patch.object(q.c,'unpack_raw_rows',unpack):
        if test=='client':client_check()
        elif test=='boundaries':boundaries()
        elif test=='formats':
            with patch.object(a,'OUT',OUT):a.formats()
        elif test=='cross':
            f=prev.make_frames()
            with patch.multiple(prev,OUT=OUT,make_frames=lambda:f):prev.cross()
        elif test=='transition':
            import check_fps1483 as old
            with patch.object(old,'OUT',OUT):old.check()
        elif test=='debug':
            # The selected debug and fully featured release must agree.
            with patch.multiple(b,OUT=OUT,PRIOR=OUT):
                oldrun=b.prev.run
                def paired(root,m,f,chip):
                    nonlocal first
                    first=not first
                    return oldrun(root,'release' if first else m,f,chip)
                first=False
                with patch.object(b.prev,'run',paired):b.check()
        else:workloads(test)

if __name__=='__main__':
    for test in sys.argv[1:]:tests(test)
