# SPDX-License-Identifier: MIT
"""Run 65816 HDMA count-loss controls on the actual two 1458 supplied scenes."""
import json
from unittest.mock import patch
import sys
from struct import unpack
from receiver1458_test import dump,ref,rx,client,OUT
import scenes1458cpu as source


def lua(path,test):
    source=ref.lua(path,test)
    assert 'channels==1 and 2 or 18' in source
    return source.replace('channels==1 and 2 or 18','channels==1 and 14 or 30')


def sequence(arm):
    poses=[source.frame("cat",f"catrun{i}") for i in range(1,5)]
    def linked(mode):
        return source.linked(arm,mode,"cat","catrun1",poses[0],frames=poses)
    feed,output,digest=linked('release')
    assert linked('debug')==(feed,output,digest)
    lut=unpack('<64H',rx.cpu.video.palette())
    palette=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    wanted=[b''.join(palette[x] for x in pose[2]) for pose in poses]
    return feed,output,digest,wanted


def exercise(edition,name,scene,cut,run,stream=False,variants=None,trial='candidate'):
    src=client.PROBES/f'nes-window{edition}'/trial
    group=scene==('cat','catseq')
    if group:
        feed,output,digest,wanted=sequence(src)
        raw=True
    else:
        sample=source.frame(*scene)
        with patch.object(source,"frame",return_value=sample):
            feed,output,digest,wanted=source.inputs(src,*scene)
        raw=bool(sample[0][7])
    tables=[list(ref.rows(scroll)) for _,scroll,_ in output]
    assert tables and (group or all(table==tables[0] for table in tables))
    offset,={i for table in tables for i,y,n,h,v in table if y==cut}
    assert all(any(row[1]==cut for row in table) for table in tables)
    dest=OUT/name/run
    results={}
    for tag,data,n in [('old',client.prior(name)[1],1),('new',client.program(name,raw=True),2)]:
        path=dump(dest/tag,data)
        for mask in ([0,2] if n==1 else [0,2,16,18]):
            key=f'{tag}{mask}'
            if variants is not None and key not in variants:continue
            profile=n,mask,cut,offset,stream
            with patch.object(rx,'lua',lua if raw else ref.lua),patch.object(rx.c,'PROGRAM',path),patch.object(rx,'verify',ref.verify):
                record=rx.invoke(path.parent/f'run{mask}',name,feed,output,digest,profile,wanted)
            results[key]=record
            print(name,key,record['show_lines'],record['errors'],flush=True)
            (dest/'progress.json').write_text(json.dumps(results,indent=2))
    if variants is not None:return
    flat=len({(h,v) for i,y,n,h,v in tables[0]})==1
    if flat:
        assert results['old2']['rgb_sha256']==results['old0']['rgb_sha256']
    else:
        assert min(results['old2']['errors'])>0
    assert results['old2']['rgb_sha256']==results['new18']['rgb_sha256']
    for k in ('new0','new2','new16'):
        assert results[k]['rgb_sha256']==results['old0']['rgb_sha256']
    # A two-frame packet hold can place a healthy baseline ACK after
    # line 246. Record the actual lines and compare VBlank ownership.
    ack_delta=[b-a for a,b in zip(results['old0']['show_ticks'],results['new0']['show_ticks'],strict=True)]
    # An additional HDMA channel is charged each visible line. A
    # delayed cold second-bank transfer can miss a whole DMA window.
    # Keep the count explicit, including downstream effects.
    extra_vblanks=[round(d/(1364*262)) for d in ack_delta]
    assert all(225<=line<262 for line in results['new0']['show_lines'])
    payload=dict(edition=edition,trial=trial,board=name,slot=scene[1],table=tables[0],tests=results,ack_delta=ack_delta,extra_vblanks=extra_vblanks)
    if group:payload['tables']=tables
    (dest/'summary.json').write_text(json.dumps(payload,indent=2)+'\n')


TESTS={'mn4':(('cat','cat'),168),'x5u':(('castle','a'),43)}
if __name__=='__main__':
    edition=int(sys.argv[1])
    run=sys.argv[2]
    for name in sys.argv[3:] or TESTS:
        # Additional supplied or unpaused frame, e.g. x5u:latest:48.
        if ':' in name:
            name,key,cut=name.split(':')
            game={'x5u':'castle','mn4':'cat','vrc6':'akuma'}[name]
            pair=((game,key),int(cut))
        else:pair=TESTS[name]
        exercise(edition,name,*pair,run,stream=run.startswith('stream'))
