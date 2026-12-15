# SPDX-License-Identifier: MIT
"""Check the old terminal failure, both STOP phases, and a damaged STOP."""
from loop_nes_rejoin1249 import P,lab,json
from bus_nes_rejoin1249 import Y

def trial(elf,flag,damage,expect):
    a=lab.Live(elf)
    calls=0
    base=lab.response
    def rx(f,*args):
        nonlocal calls
        if args and a.i==97:
            calls+=1
            if calls==5:
                a.statuses=[16,32,32,48,0][flag//16-1:]
                data=base(flag)
                if damage:return data[:-1]+bytes([data[-1]^1])
                return data
        return base(f,*args)
    lab.response=rx
    try:
        assert a.boot() and a.play(905)
        ok=a.play(906)
        err=a.uc.mem_read(a.ctx+1406,1)[0]
        assert calls==5 and a.i==97 and bool(ok)==expect
        assert err==(0 if expect else 5)
        assert bool(a.statuses)!=expect
        return dict(packets=a.i,result=err,restarted=expect)
    finally:lab.response=base

if __name__=="__main__":
    out=P/"nes-window1249"
    old=Y/"link08/candidate/image.elf"
    new=out/"link02/candidate/image.elf"
    cases={"old":trial(old,16,False,False),"hold":trial(new,16,False,True),
           "seen":trial(new,32,False,True),"damaged":trial(new,16,True,False)}
    print(cases)
    (out/"stop.json").write_text(json.dumps(cases,indent=2))
