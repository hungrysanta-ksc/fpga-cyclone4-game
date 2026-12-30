# SPDX-License-Identifier: MIT
"""Locate screen displacement samples in the two 30Hz camera recordings."""
import json
from pathlib import Path
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/".tools/video-review"))
import imageio_ffmpeg
OUT=Path(__file__).resolve().parents[2]/'probes/nes-window1458/video'


def read(number):
    path=OUT/f'{number}.npy'
    if not path.exists():
        d=Path.home()/'Downloads/Telegram Desktop'
        feed=imageio_ffmpeg.read_frames(str(d/f'IMG_{number}.mp4'),output_params=['-an','-threads','1'])
        meta=next(feed)
        assert meta['size']==(720,1280) and abs(meta['fps']-30)<0.02
        # 2x camera coordinates, from y=240 to y=720. Ignore audio.
        a=np.stack([np.frombuffer(b,np.uint8).reshape(1280,720,3)[240:720:2,::2].mean(axis=2).astype(np.uint8)
                    for b in feed])
        np.save(path,a)
    return np.load(path,mmap_mode='r')


def motion(a,i,box):
    # Match a static patch from four neighbouring frames. Sampling units
    # are two camera pixels. These values are not exact SNES offsets.
    x,y,w,h=box
    ref=np.median(a[[i-4,i-2,i+2,i+4],y:y+h,x:x+w],axis=0)
    shift_x=55
    errors=[]
    for dy in range(max(-y,-28),min(240-y-h,29)+1):
        strip=a[i,y+dy:y+dy+h,x-shift_x:x+shift_x+w]
        view=np.lib.stride_tricks.sliding_window_view(strip,(h,w))[0]
        err=np.abs(view-ref).mean(axis=(1,2))
        j=int(err.argmin())
        errors.append((float(err[j]),j-shift_x,dy))
        if not dy:
            original=float(err[shift_x])
    after,dx,dy=min(errors)
    return dict(area=box,dx=dx,dy=dy,mean_error=round(original,2),aligned=round(after,2))


def find(number):
    a=read(number)
    cat=number==3760
    # Search after the camera settles. No measurements on the CRT border.
    start=4 if cat else 98
    control=(90,102,101,43) if cat else (65,22,182,26)
    # Cat SCORE/HELP letters (exclude animated icons), CV3 stone wall.
    target=(155,182,54,18) if cat else (70,70,83,51)
    x,y,w,h=target
    scores=[]
    for i in range(start,len(a)-4):
        ref=np.median(a[[i-4,i-2,i+2,i+4],y:y+h,x:x+w],axis=0)
        scores.append((float(np.abs(ref-a[i,y:y+h,x:x+w]).mean()),i))
    _,i=max(scores)
    return dict(frames=len(a),index=i,at_30hz=round(i/30,3),camera_pixels_per_unit=2,
                moving=motion(a,i,target),control=motion(a,i,control))


if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    results={n:find(n) for n in (3760,3761)}
    print(results)
    (OUT/'evidence.json').write_text(json.dumps(results,indent=2)+'\n')
