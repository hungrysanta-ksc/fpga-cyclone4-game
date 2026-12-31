# SPDX-License-Identifier: MIT
"""Test the SH2U shared reader with mixed RAM and ROM and the real FE NMI."""
from board_fps1471 import BASE,REVIEW,OUT,REMAIN
from test_fps1427 import stress,pins
from test_cart1102 import run
from nes_library1458 import rom
from unittest.mock import patch
from shutil import copytree
import json,sys,re
import test_boards1339 as fe


def supply(frame):
    with patch.object(fe,'CAP',OUT/frame):
        state=fe.scene('fire14')
    result={}
    for label,phase in [('prior',1),('new1',1),('new2',2)]:
        root=OUT/frame/label
        copytree(BASE/'sh2u/fit/inputs' if label=='prior' else OUT/'active/sh2u',root/'sh2u',dirs_exist_ok=True)
        def adapt(tb):
            tb=stress(phase,18)(tb.replace("10'h200","10'h23b"))
            for unit in ('nes_probe core(', 'nes_rom_early service('):
                assert tb.count(unit)==1
                tb=tb.replace(unit,unit+".sh_small(1'b0),")
            tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
            tb=tb.replace("{4'h8,4'b0,fill_index[12:3],1'b0,fill_index[2:0]}","{4'h8,4'b0011,fill_index[12:3],1'b0,fill_index[2:0]}")
            (root/'bench.sv').write_text(tb)
            return tb
        run('fire14',OUT=root,GAMES={'fire14':('sh2u',0x680b27f3)},CARTS={'sh2u':fe.CARTS['m165x']},
            seed=lambda _:state,rom=lambda _:rom(0x680b27f3),buttons=0,record_trace=True,
            pins_only=True,adapt=adapt,extra_output='slots.txt')
        raw=(root/'fire14-vsim.log').read_text(errors='replace')
        vals=map(int,re.findall(r'^# FILL clocks=(\d+) grants=(\d+) replies=(\d+) visible=(\d+)',raw,re.M)[0])
        t=dict(zip(('clocks','grants','replies','visible'),vals))
        spans=[list(map(int,row.split())) for row in (root/'fire14-slots.txt').read_text().splitlines()]
        assert len(spans)==t['replies'] and t['replies']<=t['grants']<=t['replies']+1
        assert all(0<=a<b<=a+7 for a,b in spans)
        t['max_latency']=max(b-a for a,b in spans)
        if label!='prior':
            t.update(pins('fire14',root,OUT/frame/'prior'))
            assert t['visible']>0 and t['replies']>result['prior']['replies']
        result[label]=t
        print(frame,label,t,flush=True)
    (OUT/frame/'results.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    for arg in sys.argv[1:]:
        if arg.isdigit():supply(arg)
        if arg=='controls':
            import check_fps1471 as test
            failures=[]
            for job in (test.phase,test.epoch,test.check_read,test.select):
                try:job()
                except Exception:
                    import traceback
                    traceback.print_exc()
                    failures.append(job.__name__)
            if failures:raise ValueError(failures)
        if arg.startswith('one-'):
            import check_fps1471 as test
            getattr(test,arg[4:])()
        if arg=='band159':
            import rtl_fps1470 as r
            root=OUT/'band159'
            sim=r.prior.run
            def band(name,tree,top,tb,files,**kw):
                return sim(name,tree,top,tb.replace(' dut('," dut(.band159(1'b1),"),files,**kw)
            with patch.object(r,'OUT',root),patch.object(r.prior,'run',band):r.check('bnd')
        if arg in ('expand','tail'):
            import rtl_fps1470 as r
            with patch.object(r,'OUT',OUT),patch.object(r,'REVIEW',REVIEW):
                sim=r.prior.run
                def bind(name,tree,top,tb,files,**kw):
                    if name.endswith('-bnd'):tb=tb.replace(' dut('," dut(.band159(1'b0),")
                    return sim(name,tree,top,tb,files,**kw)
                with patch.object(r.prior,'run',bind):
                    for k in (REMAIN if arg=='expand' else REMAIN[-3:]):r.check(k)
