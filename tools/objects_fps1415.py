# SPDX-License-Identifier: MIT
"""Screen-space OBJ working sets from the controller-free run. No ROM data exported."""
from capture_fps1415 import OUT,ROM,CAP,ref,patch,crc32
import struct

def collect():
    folder=CAP/'tests/nes-functional'
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'objects.lua').write_text("""
local m=emu.memType
local out=assert(io.open(@OUT@,"wb"))
local ctrl=0
emu.addMemoryCallback(function(a,v) if (a&7)==0 then ctrl=v end end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 local f=emu.getState().frameCount
 if f>=900 and f<=1500 or f>=3450 and f<=3580 then
  out:write(string.pack("<I4B",f,ctrl))
  for i=0,255 do out:write(string.char(emu.read(i,m.nesSpriteRam))) end
 end
 if f>=3581 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""")
    assert crc32(ROM.read_bytes())==0xc50a8304
    with patch.object(ref,'ROOT',CAP):
        data=ref.run_script('demo',ROM,'objects',CAP,disable_db=True)
    (OUT/'sprites.trace').write_bytes(data)

def ranked(ctrl,data,chrdata,primary=False):
    rows=[[] for _ in range(224)]
    height=16 if ctrl&32 else 8
    for owner,(top,tile,attr,x) in enumerate(struct.iter_unpack('4B',data)):
        base=(((tile&1)<<8)|(tile&254)) if height==16 else (ctrl&8)*32+tile
        for j in range(height):
            y=top+1+j-8
            if 0<=y<224 and len(rows[y])<8:
                f=height-1-j if attr&128 else j
                rows[y].append((base+(f>>3),f&7,y-(j&7),x,attr&227,owner))
    entries=[]
    last=[None]*64
    for row in rows:
        for rank,(tag,fine,top,x,attr,owner) in enumerate(row):
            if not chrdata[tag*16+fine] | chrdata[tag*16+fine+8]:continue
            if primary:
                rank=owner
                attr|=(owner&7)<<2
            identity=tag|((top&511)<<13)|(x<<22)|(attr<<30)|((rank>>3 if primary else rank)<<46)
            if not last[rank] or last[rank][0]!=identity:
                last[rank]=(identity,len(entries))
                entries.append(identity)
            entries[last[rank][1]]|=1<<(38+fine)
    return entries

def sets(entries):
    return sorted([((((v>>46)&7)<<3)|((v>>32)&7),v&8191,(v>>38)&255) for v in entries],key=lambda q:q[0])

def snapshots(primary=False):
    from capture_fps1415 import state
    pattern=state('u1200')[784:8976]
    late=state('u3512')[784:8976]
    # The animated group belongs to BG only. Assert all used OBJ tags are below it.
    result={i:ranked(c,d,pattern if i<2000 else late,primary) for i,c,d in struct.iter_unpack('<IB256s',(OUT/'sprites.trace').read_bytes())}
    assert all((v&8191)<504 for i,items in result.items() if i>=3450 for v in items)
    return result

def estimate(seq,step):
    known={}
    banks=[set(),set()]
    result=[]
    for n,frame in enumerate(seq,1):
        used=set()
        writes=0
        for _,tag,mask in frame:
            key=(tag,mask)
            if key not in known:
                if len(known)<128:slot=len(known)
                else:
                    slot=next((n*step+i)&127 for i in range(128) if ((n*step+i)&127) not in used)
                    del known[next(k for k,v in known.items() if v==slot)]
                for b in banks:b.discard(slot)
                known[key]=slot
            slot=known[key]
            if slot not in banks[n&1]:writes+=1
            banks[n&1].add(slot)
            used.add(slot)
        result.append(writes)
    return sum(result[2:])

if __name__=='__main__':
    collect()
