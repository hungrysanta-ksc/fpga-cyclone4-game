"""Run the real opening geometry through both linked planners and check guard failures."""
import copy
import json
import re
import zlib
from pathlib import Path

from check_ff3_backdrop1046 import captured, check
from check_tenchi1071 import inspect_plans
from prepare_voyage1075 import BASE, OUT
from probe_exrom1072 import GAMES


def rejected(src,record,board=0x8c):
    frame=record[0]
    try:
        check(src,[],[record],board=board)
    except AssertionError as e:
        assert e.args==((frame,frame,3),), e.args
        return
    raise AssertionError('expected planner error 3')


def verify():
    log=OUT/'resume-5-vsim.log'
    assert 'PASS opening capture trace' in log.read_text(errors='replace')
    records=list(captured(log))
    def backdrop(r):
        return sum((v>>36)&255==0 and not(v>>49&1) for v in r[1][2])
    blank=[r for r in records if backdrop(r)==224]
    visible=[r for r in records if backdrop(r)!=224]
    assert records[0] in blank and len(visible)>=2
    rom,crc=GAMES['voyage']
    image=(Path.home()/'Downloads/test'/rom).read_bytes()
    assert zlib.crc32(image)==crc
    pattern=image[16+0x100000:]
    assert len(pattern)==0x40000
    expected={int(f):bytes.fromhex(data) for f,data in
           re.findall(r'^# VOYAGE_PIXELS (\d+) ([0-9a-f]+)$',log.read_text(errors='replace'),re.M)}
    assert expected.keys()=={f for f,_ in records} and all(len(data)==57344 for data in expected.values())
    assert all(set(expected[f])=={g[5][0]} for f,g in blank)
    assert all(len(set(expected[f]))>=3 for f,_ in visible)
    result={}
    for mode in ('debug','release'):
        src=OUT/mode/'link/src'
        rejected(BASE/mode/'link/src',blank[0])
        report=check(src,[],records,board=0x8c,inspect_frame=inspect_plans(expected,pattern))
        for field,item in report.items():
            assert item['reconstructed_mismatches']==0,(field,item)
        # Preserve the legacy CHR-ROM guard on a different profile, and the
        # group, palette epoch and reserved-bit checks on the Voyage profile.
        rejected(src,blank[0],0x7c)
        for target,value in ((1,8),(2,1<<44),(2,1<<53)):
            invalid=copy.deepcopy(blank[0])
            invalid[1][target][0]=value
            rejected(src,invalid)
        result[mode]=report
    (OUT/'plans.json').write_text(json.dumps(dict(pixel_reference='same-field PPU',
                  blank=[f for f,_ in blank],
                  visible=[f for f,_ in visible],plans=result),indent=2))


if __name__=='__main__':
    verify()
