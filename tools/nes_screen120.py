"""120 s NTSC reference pass. Keep complete images local and report only coverage."""
from pathlib import Path
from PIL import Image,ImageChops
import struct,hashlib,json,io
import probe_surom1085 as ref

def record_reference(dst,path,pad,*,disable_db=True):
    """pad is a Lua inputPolled callback using the zero-based frame counter."""
    work=dst/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua='local out=assert(io.open(@OUT@,"wb"))\n'+"""local frame=0
"""+pad+"""
emu.addEventCallback(function()
 local png=emu.takeScreenshot()
 out:write(string.pack('<I4I4',frame,#png),png)
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'play1102.lua').write_text(lua)

    previous=ref.ROOT
    try:
        ref.ROOT=dst
        ref.run_script('video',path,'play1102',dst,disable_db=disable_db)
    finally:
        ref.ROOT=previous
    return summarize(dst)

def summarize(dst):
    hashes=[];cuts=[];blanks=[];prev=None
    with (dst/'video.trace').open('rb') as f:
        for i in range(7212):
            n,size=struct.unpack('<II',f.read(8))
            assert n==i
            if i==0 and size==0:continue  # Mesen has no previous frame at power on
            im=Image.open(io.BytesIO(f.read(size))).convert('RGB')
            assert im.size==(256,240)
            hashes.append(hashlib.sha256(im.tobytes()).hexdigest())
            if all(lo==hi for lo,hi in im.getextrema()):blanks.append(i)
            thumb=im.resize((32,30),Image.Resampling.BOX)
            if prev:
                diff=ImageChops.difference(thumb,prev)
                cuts.append((sum(i%256*n for i,n in enumerate(diff.histogram()))//2880,i))
            prev=thumb
        assert not f.read(1)
    (dst/'hashes.txt').write_text('\n'.join(hashes))
    scenes=[]
    for value,n in sorted(cuts,reverse=True):
        if value<8 or len(scenes)>=12:break
        if all(abs(n-x)>90 for x in scenes):scenes.append(n)
    longest=run=1
    for a,b in zip(hashes,hashes[1:]):
        run=run+1 if a==b else 1
        longest=max(longest,run)
    result=dict(events=7212,frames=len(hashes),first_index=7212-len(hashes),unique=len(set(hashes)),longest_static=longest,
                uniform=len(blanks),scene_edges=sorted(scenes),digest=hashlib.sha256(''.join(hashes).encode()).hexdigest())

    (dst/'summary.json').write_text(json.dumps(result))
    return result
