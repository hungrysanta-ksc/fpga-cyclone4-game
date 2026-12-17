# SPDX-License-Identifier: MIT
"""Close the 65816 trace against real collector writes (no future-value reads)."""
from pathlib import Path
from collections import defaultdict
import argparse
from replay_nes_stream1206 import Stream, run
from test_nes_stream1206 import P
from report_nes_residency1205 import screen, rows, BLANK

BASE=P/"nes-stream1206"


def load(path):
    result={}
    for line in path.read_text().splitlines():
        op,*fields=line.split()
        values=list(map(int,fields))
        if op=="B":
            g,=values
            assert g==905+len(result)
            result[g]=defaultdict(list)
        else:
            result[g][op].append(values)
    assert g==975
    return result


class Window(Stream):
    trace=True

    def __init__(self,args):
        super().__init__(args)
        self.log=load(args.rows/"collected.txt")
        ref=load(args.capture/"stream.txt")
        for g,x in self.log.items():
            # This also binds the old shared-ROM cost to identical slot issue times.
            for op in ("M","O"):
                assert x[op]==ref[g][op],(op,g)
            (raw,seal,free,done,ready),=x["E"]
            assert [raw,seal,done]==ref[g]["E"][0][:3],(g,x["E"],ref[g]["E"])
            assert raw<=seal<free<=seal+35102 and (g<907 or ready>=done)

    def schedule(self,wd,changes):
        ordered={g:[] for g in changes}
        self.drained={}
        with (wd/"prefix.txt").open("w") as fp:
            for g,page in ordered.items():
                log=self.log[g]
                (_,seal,_,_,ready),=log["E"]
                self.drained[g]=ready-seal
                for at,a,v,b,w in log["W"]:
                    assert (a,v)==(b,w) and at<ready
                    page.append((a*256+v,b*256+w,int(len(page)+1==len(changes[g]))))
                    # The registered tail is available on the following bus edge.
                    print(at+1-seal,file=fp)
                assert sorted(u for u,_,_ in page)==sorted(u for u,_,_ in changes[g])
        return ordered


def traces(folder,capture):
    for lead in (6,24):
        dst=folder/f"s1-p{lead}-c1"
        stats=screen(dst,1,0,True)
        events=rows(dst/"events")
        start=events[0][2]-capture[907]["E"][0][1]
        last=-10
        count=0
        with (folder/f"trace{lead}.txt").open("w") as fp:
            for g,t,op,a,v in rows(dst/"access"):
                assert t-start>=last+2 and op in (1,2) and 0<=v<=255
                assert events[g-907][2]==start+(g-907)*BLANK+capture[g]["E"][0][1]
                last=t-start
                print(last,op,a,v,g,file=fp)
                count+=1
            assert t==events[-1][7] and a==0x6062
        print(lead,count,stats["intervals"],stats["latest_display_line"],stats["final_ack"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("rows","out","mesen"):
        p.add_argument(k,type=Path)
    p.add_argument("--fast-blank",action="store_true")
    p.add_argument("--echo-registers",action="store_true")
    p.add_argument("--fast-side",action="store_true")
    p.add_argument("--paired-side",action="store_true")
    p.add_argument("--capture",type=Path,default=BASE/"capture03")
    p.add_argument("--rtl",type=Path,default=BASE/"rtl01")
    p.set_defaults(strides=[1],leads=[6,24],
                   modes=[1],continuous=True,delay_ms=0,defer=False)
    args=p.parse_args()
    stream=Window(args)
    stream.fast_side=args.fast_side
    stream.paired_side=args.paired_side
    run(args,stream)
    traces(args.out,stream.log)
