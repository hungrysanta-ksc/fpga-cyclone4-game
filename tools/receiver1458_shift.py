# SPDX-License-Identifier: MIT
"""Score translations of PPU pixels changed by the injected HDMA fault.

The shift is reported in game pixels, positive to the right and down.
Ignore the most common colour of the source, exclude intact pixels, and
count out-of-picture matches as misses. A weak score (e.g. a corrupted
screen filled by unseen map rows) does not establish a displacement.
"""
import json
import sys
import numpy as np
from receiver1458 import OUT


def rgb(path):
    buf=np.frombuffer(path.read_bytes(),dtype=np.uint8).reshape(-1,256,3)[7:231].astype(np.uint32)
    return buf[:,:,0]+(buf[:,:,1]<<8)+(buf[:,:,2]<<16)


def compare(path,start=None,end=None):
    base=rgb(path/'old/run0/1.rgb')
    altered=rgb(path/'old/run2/1.rgb')
    shape=(448,512)
    mask=(base!=altered)
    if start is not None:mask[:start]=False
    if end is not None:mask[end:]=False
    y,x=np.nonzero(mask)
    if not len(x):return dict(changed=0)
    colours,counts=np.unique(base,return_counts=True)
    mask &= altered!=colours[counts.argmax()]
    fg=int(mask.sum())
    result=dict(changed=len(x),foreground=fg,bounds=[int(x.min()),int(y.min()),int(x.max()),int(y.max())])
    if fg==0:return result
    corr=np.zeros((shape[0],shape[1]//2+1),dtype=np.complex128)
    for c in np.unique(altered[mask]):
        def fft(a):return np.fft.rfft2(a,s=shape,axes=(0,1))
        corr+=fft((altered==c)&mask)*np.conj(fft(base==c))
    numbers=np.rint(np.fft.irfft2(corr,s=shape,axes=(0,1))).astype(np.int64)
    counts=numbers.reshape(-1)
    best=np.argsort(counts)[-3:][::-1]
    shift=[]
    for i in best:
        dy,dx=divmod(int(i),shape[1])
        if dy>=shape[0]//2:dy-=shape[0]
        if dx>=shape[1]//2:dx-=shape[1]
        shift.append(dict(dx=dx,dy=dy,match=int(counts[i]),fraction=round(float(counts[i])/fg,4)))
    result['shifts']=shift
    return result


if __name__=='__main__':
    for key in sys.argv[1:]:
        path=OUT/key
        result=compare(path)
        print(key,result)
        (path/'translation.json').write_text(json.dumps(result,indent=2)+'\n')
