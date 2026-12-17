# SPDX-License-Identifier: MIT
"""Stop while a validated op5/op9 owns the head, before or after its first inactive DMA."""
import sys,csv,json
from run_nes_joint1279 import profile77
from pathlib import Path
from unittest.mock import patch
from run_nes_joint1280 import ROOT,PREV,test,CHECK

def main(out,client,oam_gen=5,extra=(),fill_gen=2):
    out.mkdir()
    read=Path.read_text
    result={}
    for kind,g in ((5,fill_gen),(9,oam_gen))+extra:
        for after in (0,1):
            folder=out/f'op{kind}-{after}'
            def inject(file,*args,**kwargs):
                body=read(file,*args,**kwargs)
                if file.name!='nes_joint1276.lua':return body
                key='local function pw(i)return pb(i)+256*pb(i+1)end'
                body=body.replace(key,key+'\nlocal abort=false\n'+CHECK)
                key='if packet and pb(0)==3 and pw(8)==@STOP@ then'
                assert body.count(key)==1
                condition=f'held and pw(8)=={g} and pb(0)=={kind}'
                if after:
                    body=body.replace("record(st,'heldDMA',pw(8))",
                                      f"if {condition} then abort=true end;record(st,'heldDMA',pw(8))")
                else:
                    body=body.replace('if a==0x6001 then',f'if a==0x6001 then if {condition} then abort=true end')
                return body.replace(key,'if abort then')
            with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',client):
                try:
                    test.run(folder,PREV/'B03','release',24,g,driver=profile77,version=1278)
                except AssertionError as ex:
                    # The normal rendezvous requires a success ACK. Verify
                    # that this is exactly the injected STOP from that head.
                    info=ex.args[0]
                    assert len(info)==4 and info[0]==g and info[2].startswith(f'e4{kind:02x}'),info
                    ack=info[2]
                else:raise AssertionError('STOP ignored')
            events=[row for row in csv.reader((folder/'cpu.csv').read_text().splitlines()) if int(row[0])==g]
            hit=next(i for i,r in enumerate(events) if r[4]=='stop')
            # A different packet may have borrowed DMA earlier in this generation.
            head=max(i for i,r in enumerate(events[:hit]) if r[4]=='head')
            assert events[head][5]==str(kind)
            first=next(i for i,r in enumerate(events[:hit]) if i>head and r[4:]==['prefix','enter'])
            assert first<=hit and events[-1][4:]==['ack',ack]
            assert not any(r[4] in ('dma','ppu') or r[4:]==['brightness','15'] for r in events[hit:])
            assert sum(r[4]=='heldDMA' for r in events[first:hit])==after
            result[folder.name]=dict(frame=g+904,ack=ack,prior_dma=after,no_publish=True)
            print(folder.name,result[folder.name],flush=True)
    (out/'stop.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':
    main(ROOT/sys.argv[1],ROOT/'held02')
