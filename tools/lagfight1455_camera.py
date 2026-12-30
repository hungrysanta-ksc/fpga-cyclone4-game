# SPDX-License-Identifier: MIT
"""Compare the location of the right edge and top/bottom lines in two CRT events.

Read the local 30 Hz video-check crop [210:732:2,18:702:2] as uint8 RGB.
Registration uses the normally visible divider as a local fiducial. This
avoids fitting a global scale to the CRT curvature. The peak coordinates
are descriptive only and do not establish electrical timing.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]/'probes/nes-window1455/lagfight'


def marks(rgb,axis,span,limits):
    data=rgb[span,:] if axis==0 else rgb[:,span]
    intensity=data[:,:,0].mean(axis=axis)
    return [start+int(np.argmax(intensity[start:end])) for start,end in limits]


def measure():
    folder=ROOT/'receiver/prior-full'
    ref=np.asarray(Image.open(folder/'visible.png'))
    held=np.asarray(Image.open(folder/'y132_to_224_b4/visible.png'))
    divider,right=marks(ref,0,slice(180,188),[(63,72),(238,248)])
    edge,=marks(held,0,slice(180,188),[(63,72)])
    def border(img):return marks(img,1,slice(44,60),[(135,150),(204,224)])
    top,bot=border(ref)
    stale_top,stale_bot=border(held)
    assert divider==edge and right-edge==176
    assert (stale_top-top,stale_bot-bot)==(7,7)
    # Only sample the two five-frame windows in the supplied video.
    # rgb.npy is an optional local cache of that same crop.
    cache=ROOT.parent/'rgb.npy'
    if cache.exists():
        m=np.load(cache,mmap_mode='r')
    else:
        import imageio_ffmpeg
        source=Path.home()/'Downloads/Telegram Desktop/IMG_3758.mp4'
        feed=imageio_ffmpeg.read_frames(str(source),output_params=['-an','-threads','3'])
        meta=next(feed)
        assert meta['size']==(720,1280) and abs(meta['fps']-30)<0.02
        m={}
        for n,payload in enumerate(feed):
            if 378<=n<=382 or 814<=n<=818:
                m[n]=np.frombuffer(payload,np.uint8).reshape(1280,720,3)[210:732:2,18:702:2].copy()
            if n==818:break
        feed.close()
    observed=[]
    for n in (380,816):
        norm=np.median([m[i] for i in (n-2,n-1,n+1,n+2)],axis=0)
        bad=m[n]
        d,r=marks(norm,0,slice(201,209),[(94,112),(300,315)])
        e,=marks(bad,0,slice(201,209),[(94,112)])
        def lines(img):return marks(img,1,slice(75,91),[(155,179),(225,249)])
        obs=dict(frame=n,sec=n/30,divider=d,right=r,held_right=e,normal_y=lines(norm),held_y=lines(bad))
        observed.append(obs)
        assert abs(d-e)<=1 and all(5<=y-x<=8 for x,y in zip(obs['normal_y'],obs['held_y']))
    result=dict(source='IMG_3758.mp4',camera_crop='210:732:2,18:702:2',
                emulator=dict(divider=divider,right=right,held_right=edge,normal_y=border(ref),held_y=border(held)),
                camera=observed,scope='Register positions only. Extra blue marks and CRT blending not reproduced.')
    (ROOT/'camera.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':print(measure())
