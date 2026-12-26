# SPDX-License-Identifier: MIT
"""Check plan elision against a full dirty reference, by physical slot and target bank."""
from measure_fps1370 import Replay,Machine,palette,blocks,fields,requests,reconstruct,sha
from prepare_fps1371 import *
from run_nes_joint1277 import probe
from consumer_galaga1310 import run
from check_nes_hybrid1275 import R,V
from collections import Counter
import json,struct
SRC=RTL/'wide1'
SEQS={'late':['u2970','u2985','u3000','u3030'],'early':['u1455','u1470','u1455','u1470']}
def layout(root,mode):
    return Machine(root/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
def source(keys):
    # version 0 flags 0 deliberately marks all RAM dirty on every capture.
    return [blocks(fields(k,OUT=SRC,edition=1117),generation=g) for g,k in enumerate(keys,1)]
def decode(trace):
    slots={}
    for tx in trace:
        if tx[0]!=233:continue
        data=tx[4:-4]
        for tags in requests(tx):
            kind=data[0]&3
            idx=1 if data[0]&128 else 2
            size=(3 if kind==2 else 7+kind) if idx==1 else 16+data[1].bit_count()*2
            rec,data=data[:size],data[size:]
            slot=0 if kind==2 else int.from_bytes(rec[idx+2:idx+4],'little')
            key=(int(kind==1),slot)
            assert key not in slots
            slots[key]=(rec[:idx]+rec[idx+2:],tuple(x for x in tags if x is not None))
        assert data in (b'',b'\x83'+data[-2:])
    return slots
def traces(root,mode,keys,delay=2):
    l=layout(root,mode)
    t=Replay(root,mode,l)
    t.restart(source(keys))
    t.peer.delay=delay
    video=l['nes_native_video165']
    for i,k in enumerate(keys,1):
        pos=len(t.trace)
        start=len(t.calls)
        assert t.play_frame(i) and t.peer.sent==t.peer.retired
        trace=t.trace[pos:]
        slots=decode(trace)
        data=b''.join(bytes(t.uc.mem_read(V+video[name],n)) for name,n in [('map',4096),('oam',544),('cgram',512)])
        obj=sum(k[0] for k in slots)
        yield slots,dict(scene=k,bg=len(slots)-obj,obj=obj,tile_bytes=16*(len(slots)+obj),
            payload=sum(len(x) for x in trace),e8=t.calls[start:].count(232),e0=t.calls[start:].count(224),
            d0=t.calls[start:].count(208),prefetch_total=t.ahead,ack=t.peer.active_gen,
            visual_sha256=sha(data),e9_sha256=sha(b''.join(x for x in trace if x[0]==233)))
def compare(root,mode,keys):
    history=[{},{}]
    results=[]
    for i,((old,a),(new,b)) in enumerate(zip(traces(BASE,mode,keys),traces(root,mode,keys),strict=True)):
        bank=history[i%2]
        assert a['visual_sha256']==b['visual_sha256'] and a['ack']==b['ack']==i+1
        assert new.items()<=old.items()
        for k in old.keys()-new.keys():
            desc,tags=old[k]
            assert tags and min(tags)>=256 and bank.get(k)==old[k],(k,old[k])
        if i<2:assert old==new
        bank.update(new)
        results.append(dict(before=a,after=b,skipped=len(old)-len(new)))
    assert sum(r['skipped'] for r in results)>0
    return results
def guards(root,mode):
    l=layout(root,mode)
    t=Replay(root,mode,l)
    meta=l['nes_resident211']
    for board in (0x88,0x9f,0xa0,0x84):
        t.restart([])
        t.uc.mem_write(t.symbols['nes_board_id'],bytes([board]))
        def begin(epoch,gen,dirty):
            assert t.call('nes_resident211_begin',[R,epoch,1+dirty,gen,1,1])
        begin(1,1,0)
        # Synthetic entries with the same low byte, both mask 0xff and 0x80.
        for field,format,values in [('bg','4H',[5,261,517,773]),('obj','4I',[5|0xff0000,261|0x800000,517|0xff0000,773|0x800000]),('bg_slots','H',[4]),('obj_slots','H',[4])]:
            t.uc.mem_write(R+meta[field],struct.pack('<'+format,*values))
        for i in (0,128):
            t.uc.mem_write(R+meta['dirty']+i,b'\x0f')
        t.uc.mem_write(R+meta['prepared'],b'\1')
        assert t.call('nes_resident211_commit',[R,1,1,0,1])
        begin(1,2,255)
        expect=11 if board==0x88 else 14 if board in (0x9f,0xa0) else 0
        for i in (0,128):
            assert t.uc.mem_read(R+meta['resident']+i,1)[0]==expect
        t.uc.mem_write(R+meta['prepared'],b'\1')
        assert t.call('nes_resident211_commit',[R,2,2,1,1])
        begin(2,3,0)
        assert not any(t.uc.mem_read(R+meta['resident'],288))
    return True
def spi(root,mode):
    rates={}
    for board in (0x88,0x9f,0xa0,0xa7,0x95,0x94):
        for op,n in {208:8,209:259,210:8,211:8,224:20,225:259,232:20,233:105,234:7,235:7,112:8,115:8}.items():
            rate=probe(root/mode/'link/src/obj-nes-100/sd2snes.elf',op,n,board)[-1]
            assert rate==(5250000 if board!=0x94 and op not in (235,112,115) else 2625000)
            rates[f'{board:02x}-{op:02x}']=rate
    return rates
def main(root):
    data=dict(scope='Mesen snapshots with all RAM marked dirty. Two targets alternate. Immediate E1 queue for 65816, fixture tile bytes. Synthetic SPI credits. Not full hardware timing.')
    for mode in ('debug','release'):
        print(mode,'guards',guards(root,mode),flush=True)
        data[mode]=dict(spi=spi(root,mode),page_epoch=True)
        for key,frames in SEQS.items():
            pixels=[reconstruct(k,root,mode,SRC)['reconstructed_mismatches'] for k in dict.fromkeys(frames)]
            pairs=compare(root,mode,frames)
            print(mode,key,[(x['before']['tile_bytes'],x['after']['tile_bytes'],x['after']['obj']) for x in pairs],flush=True)
            cpu={}
            for tag,fw in [('old',BASE),('new',root)]:
                cpu[tag]=run(fw,mode,source(frames[:3]),layout(fw,mode),root/'cpu'/key/(mode+'-'+tag),board=160,sink=RTL/TREE/'sink-program.hex')
            data[mode][key]=dict(pixel_mismatches=pixels,pairs=pairs,cpu=cpu)
    assert data['debug']==data['release']
    (root/'service.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1])
