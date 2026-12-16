# SPDX-License-Identifier: MIT
"""Damage the queue head or WRAM after admission, ahead of CPU verification."""
import csv,json,sys
from pathlib import Path
from unittest.mock import patch
from stage_nes_joint1278 import ROOT
from run_nes_joint1277 import profile77
import run_nes_joint1276 as test

def main(work,client,src=ROOT/'B01',after_admission=False):
    work.mkdir()
    read=Path.read_text
    result={}
    for name,modify in {
        'stale':'packet=packet:sub(1,16)..string.char(pb(16)~1)..packet:sub(18)',
        'cross':'packet=packet:sub(1,22)..string.char(62)..packet:sub(24)',
        'omitted':'local m=emu.memType.snesWorkRam;emu.write(0x15800,emu.read(0x15800,m)~1,m)',
        'stop':'',
    }.items():
        def inject(file,*args,**kwargs):
            body=read(file,*args,**kwargs)
            if file.name!='nes_joint1276.lua':return body
            if name=='stop' and after_admission:
                # Idle DMA checks can see $6000 before the receiver has taken
                # ownership. Wait for the first packet read to test E40A.
                key='if a==0x6000 then'
                assert body.count(key)==1
                return body.replace('local packet,tile,reads,claimed','local packet,tile,reads,claimed,admitted').replace(
                    "assert(packet and a-0x400000<#packet", "if packet and pb(0)==10 and pw(8)==6 then admitted=true end; assert(packet and a-0x400000<#packet").replace(
                    'pb(0)==3 and pw(8)==@STOP@','admitted and pb(0)==10 and pw(8)==6')
            if name=='stop':
                return body.replace('pb(0)==3 and pw(8)==@STOP@','pb(0)==10 and pw(8)==6')
            key="record(st,'head',pb(0))"
            assert body.count(key)==1
            return body.replace(key,key+"\n if pb(0)==10 and pw(8)==6 then "+modify+" end")
        folder=work/name
        with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',client):
            try:
                test.run(folder,src,'release',24,6,driver=profile77,version=1278)
            except AssertionError as ex:
                # The normal bus expects a success ACK. Require the real
                # receiver's failure ACK on exactly the damaged packet.
                arg=ex.args[0]
                assert len(arg)==4 and arg[0]==6 and arg[3].startswith('0a02'),arg
                code=bytes.fromhex(arg[2])
                assert code[1]==10 and code[0]>=224 and code[0]!=255
                print(name,code.hex(),flush=True)
            else:raise AssertionError('damaged packet passed')
        rows=list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
        assert len((folder/'records.jsonl').read_text().splitlines())==5
        assert rows[-1][4:]==['ack',code.hex()]
        assert not any(r[0]=='6' and (r[4]=='ppu' or r[4:]==['brightness','15']) for r in rows)
        result[name]=code.hex()
    (work/'results.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':main(ROOT/sys.argv[1],ROOT/sys.argv[2])
