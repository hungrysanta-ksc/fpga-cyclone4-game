# SPDX-License-Identifier: MIT
"""Compare eviction rotation with identical requests before linked verification."""
from check_fps1485 import make_frames
def compare(frames,step):
    writes=runs=0
    for n,f in enumerate(frames):
        if n%50==0:banks=[[None]*128 for _ in range(2)]
        bank=banks[n%2]
        tags=dict.fromkeys((o&8191|(o>>49&1)<<13,(o>>38)&255) for o in f[0][2])
        hint={(t^(m<<7))&32767 for t,m in tags}
        pos=0
        prev=-2
        for k in tags:
            if k in bank:continue
            if None in bank:i=bank.index(None)
            else:
                while True:
                    i=((n%50+1)*step+pos)%128
                    pos+=1
                    t,m=bank[i]
                    if (t^(m<<7))&32767 not in hint or pos>256 and bank[i] not in tags:break
                assert bank[i] not in tags
            bank[i]=k
            writes+=1
            runs+=prev+1!=i
            prev=i
    return writes,runs
if __name__=='__main__':
    f=make_frames()
    for d in [0,1,2,4,6,8,10,12,14,16,20,24,32,-4,-8,-12,-16]:
        print(d,*compare(f,d))
