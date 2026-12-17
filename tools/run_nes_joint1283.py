# SPDX-License-Identifier: MIT
"""Reuse the DWT clock, SPI, ROM calendar and 65816 probes without resetting between frames."""
import sys
from unittest.mock import patch
from stage_nes_joint1283 import ROOT
import run_nes_joint1282 as prev

def pending_stop(folder,board,src):
    # Stop during op9, after the real ARM has already submitted SEAL.
    from pathlib import Path
    from stage_nes_joint1278 import once
    import csv,json
    test=prev.old.test
    read=Path.read_text
    def inject(path,*args,**kwargs):
        body=read(path,*args,**kwargs)
        if path.name!='nes_joint1276.lua':return body
        body=once(body,'local packet,tile,reads,claimed','local packet,tile,reads,claimed,admitted')
        body=once(body,'assert(packet and a-0x400000<#packet',
                  'if packet and pb(0)==9 and pw(8)==44 then admitted=true end; assert(packet and a-0x400000<#packet')
        return once(body,'if packet and pb(0)==3 and pw(8)==@STOP@ then','''if packet and pb(0)==9 and pw(8)==44 and admitted then
   sync(emu.getState())
  end
  if packet and pb(0)==9 and pw(8)==44 and admitted and #queue==2 then
   local tail=queue[2][1]
   assert(tail:byte(1)==3 and tail:sub(5,10)==packet:sub(5,10))
   record(emu.getState(),'queued',3)''')
    with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',board),patch.object(test,'Timed',prev.old.ClockedGuard):
        try:test.run(folder,src,'release',6,44,driver=prev.old.profile77,version=1278)
        except AssertionError as ex:
            g,t,ack,head=ex.args[0]
            assert g==44 and head.startswith('0904') and ack.startswith('e409')
        else:raise AssertionError('SEAL passed STOP')
    rows=[r for r in csv.reader((folder/'cpu.csv').read_text().splitlines()) if r[0]=='44']
    assert ('queued','3') in [tuple(r[4:]) for r in rows]
    assert rows[-1][4:]==['ack',ack] and not any(r[4]=='ppu' or r[4:]==['head','3'] for r in rows)
    assert len((folder/'records.jsonl').read_text().splitlines())==43
    (folder/'stop.json').write_text(json.dumps(dict(gen=g,ack=ack,queued=True,published=False)))

def main(trial,mode,part):
    if mode in ('held','idle','queued'):
        import stop_nes_joint1280 as stop
        from stage_nes_joint1283 import prev as stage
        arm,client=trial.split('+')
        src=ROOT/arm/'paced/merge/B03'
        board=stage.parent.ROOT/client
        if mode=='queued':return pending_stop(ROOT/part,board,src)
        if mode=='idle':
            with patch.object(prev.old.test,'Timed',prev.old.ClockedGuard):
                return prev.old.preclaim(ROOT/part,board,src)
        # g3 no longer enters an OAM prefix during VBlank. Inject at the
        # first actual g20 op9 prefix on the DWT-active release schedule.
        run=stop.test.run
        def invoke(folder,*args,**kw):
            if folder.name.startswith('op9'):
                with patch.object(stop.test,'Timed',prev.old.ClockedGuard):
                    return run(folder,*args,**kw)
            return run(folder,*args,**kw)
        with patch.object(stop,'PREV',src.parent),patch.object(stop.test,'run',invoke):
            return stop.main(ROOT/part,board,oam_gen=20)
    with patch.object(prev,'ROOT',ROOT),patch.object(prev,'variant_for',lambda arm:'paced/merge'):
        prev.main(trial,mode,part)

if __name__=='__main__':main(*sys.argv[1:4])
