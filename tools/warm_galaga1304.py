# SPDX-License-Identifier: MIT
"""Prime OBJ history only using pre-window OAM. BG replay begins with a fixed window backdrop."""
from arm_galaga1304 import frames,collect,pictures,baseline,Rotating,root,link,json
from wire_galaga1304 import Trial,Machine,palette,blocks

def warm():
    layout=Machine(baseline.LINK/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    scene=list(pictures())[:300]
    source=[]
    for i,c,m,o in frames():
        if i>1200:break
        part=scene[0][1].copy()
        part[2]=collect(c,m,o,True)[2]
        source.append(part)
    result=[]
    for phase in (0,1):
        parts=source[phase::2]+[p for _,p,_ in scene[phase::2]]
        payloads=[blocks(p,generation=g) for g,p in enumerate(parts,1)]
        row=[]
        for target,model in [(baseline.LINK,baseline.Resident()),(link(1304),Rotating())]:
            trial=Trial(target,'debug',layout)
            trial.restart(payloads)
            def counters():
                return dict(obj=trial.peer.obj,groups=trial.peer.groups,e8=trial.calls.count(232),
                            empty=trial.peer.empty,ack=trial.calls.count(234),lent=trial.count_lend)
            for g,part in enumerate(parts,1):
                if g==601:before=counters()
                n=trial.peer.obj
                assert trial.play_frame(g)
                assert trial.peer.obj-n==model.plans(part[2]),g
            diff={k:v-before[k] for k,v in counters().items()}
            print(phase,diff,flush=True)
            assert diff['ack']==150
            row.append(diff)
        result.append(row)
    (root(1304)/'warm.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':warm()
