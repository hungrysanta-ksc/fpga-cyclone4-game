# SPDX-License-Identifier: MIT
"""Sensitivity to a missed 7:257 gate with the same payload. Not a recording."""
from replay_fps1387 import OUT,BASE,cases,source,measure,sys,json

def run(root,arm):
    rows=[]
    for group in cases:
        seq,slots,d,dirty,*_=source(root,group)
        # Assume a drained END at the earlier SEAL, the gate 1,000 core
        # clocks later and an offer 14.45 ms after the start. A second
        # chance is one NTSC source frame later. Keep identical work.
        for mode in ('debug','release'):
            first=14500
            late=first+round(4*341*262/21.47727)
            times=[late,first if len(dirty[-1])==1 else late]
            row=dict(scene=group[-1],mode=mode,dirty=dirty[-1],offer_us=times)
            for i,(label,fw) in enumerate([('before',BASE),('after',arm)]):
                folder=arm/'edge'/(str(group[-1])+'-'+mode+'-'+label)
                a=row[label]=measure(fw,mode,seq,slots,d[i],times[i],folder)
                print(group[-1],mode,label,times[i],a['d2'],a['consumer'],flush=True)
            for key in ('tile_order','payloads'):
                assert row['before'][key]==row['after'][key],key
            rows.append(row)
            (arm/'edge.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':run(OUT/sys.argv[1],OUT/sys.argv[2])
