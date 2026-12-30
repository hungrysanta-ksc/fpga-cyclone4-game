# SPDX-License-Identifier: MIT
"""Measure registration of the battle panel in the user's second CRT capture.
Relate it to the heights of the two HUD changes, without treating camera frames
as SNES frames. Separately exercise cursor, attack and result in Mesen NES."""
import json
import sys
from collections import Counter
from pathlib import Path
import numpy as np

OUT=Path(__file__).resolve().parents[2]/'probes/nes-window1456'
PREV=OUT.parent/'nes-window1455/lagfight'


def camera():
    cache=OUT/'rgb.npy'
    if cache.exists():
        frames=np.load(cache,mmap_mode='r')
    else:
        import imageio_ffmpeg
        source=Path.home()/'Downloads/Telegram Desktop/IMG_3759.mp4'
        feed=imageio_ffmpeg.read_frames(str(source),output_params=['-an','-threads','3'])
        meta=next(feed)
        assert meta['size']==(720,1280) and abs(meta['fps']-30)<0.02
        frames=np.stack([np.frombuffer(b,np.uint8).reshape(1280,720,3)[210:732:2,18:702:2].copy() for b in feed])
    assert frames.shape==(938,261,342,3)
    # A stable right portion of the border, excluding the blinking commands.
    edge=frames[:,150:181,230:275,0].mean(axis=2).argmax(axis=1)
    detections=[]
    for i in range(3,len(frames)-3):
        # Compare the neighbouring rows independently, taking the median
        # of neighbours outside the preceding and following camera frame.
        if edge[i]<19:continue
        ref=np.median(frames[[i-3,i-2,i+2,i+3],145:246,146:295,0],axis=0)
        actual=frames[i,145:246,146:295,0]
        def align(a,b):
            costs=[np.abs(ref[a:b]-actual[a+d:b+d]).mean() for d in range(-5,19)]
            return int(np.argmin(costs))-5
        border=align(6,33)
        if border<5:continue
        detections.append(dict(frame=i,sec=round(i/30,3),border_dy=border,text_dy=align(33,80)))
    assert {11,12,62,127,170,203,840}<={r['frame'] for r in detections}
    out=dict(camera_frames=len(frames),fps=30,source='IMG_3759.mp4',observations=detections,
             scope='Selected displaced right-edge samples. Units are half-resolution camera pixels.')
    (OUT/'camera.json').write_text(json.dumps(out,indent=2))
    print(out)


def example():
    import lagfight1455 as prev
    import probe_surom1085 as ref
    ref.ROOT=OUT/'example'
    d=ref.ROOT/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    lua=(PREV/'tests/nes-functional/trace.lua').read_text().split('local frame=0')[0]
    lua+=r"""
local frame=0
emu.addMemoryCallback(function(a,v)
 if restored then
   local s=emu.getState()
   if s['ppu.scanline']>=0 and s['ppu.scanline']<240 then
    out:write(string.format("%d %d %d %04x %02x\n",frame,s["ppu.scanline"],s["ppu.cycle"],a,v))
   end
 end
end,emu.callbackType.write,0x2005,0x2006)
emu.addEventCallback(function()
 if restored then
   emu.setInput({down=frame<432 and frame%24<3,up=frame<432 and frame%24>=12 and frame%24<15,
                 a=frame>=440 and frame<810 and frame%18<3},0)
 end
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 if frame==300 or frame==520 or frame==1040 or frame==1620 then
   local blob=emu.takeScreenshot()
   out:write('PNG '..frame..' '..#blob..'\n',blob)
 end
 if frame>=1620 then out:write('END');out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'example.lua').write_text(lua)
    data=ref.run_script('example',prev.restore.rom('lag'),'example',ref.ROOT,disable_db=True,HEX=prev.checkpoint().hex())
    assert data.endswith(b'END'),data[-100:]
    (ref.ROOT/'registers.txt').write_bytes(data)
    import io
    stream=io.BytesIO(data[:-3])
    rows=[[] for _ in range(1621)]
    images=[]
    for line in stream:
        if line.startswith(b'PNG '):
            _,n,k=line.split()
            blob=stream.read(int(k))
            (ref.ROOT/(n.decode()+'.png')).write_bytes(blob)
            images.append(int(n))
            continue
        line=line.decode()
        n,y,t,addr,val=line.split()
        rows[int(n)].append((int(y),int(t),addr,val))
    assert images==[300,520,1040,1620]
    out={}
    for a,b in ((2,432),(432,810),(810,1620)):
        pats=Counter(' '.join(f'{r[2]}={r[3]}' for r in row) for row in rows[a:b])
        out[str(a)]=dict(frames=b-a,most_common=pats.most_common(4),
                   first=sorted(set(row[0][0] for row in rows[a:b] if row)),
                   last=sorted(set(row[-1][0] for row in rows[a:b] if row)))
    (OUT/'example.json').write_text(json.dumps(out,indent=2))
    print(out)


if __name__=='__main__':
    (example if 'example' in sys.argv else camera)()
