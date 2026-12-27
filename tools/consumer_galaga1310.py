# SPDX-License-Identifier: MIT
"""Compare actual NROM 65816 on linked E1 queues. Tile bytes are a fixed fixture."""
import json,os,sys,tempfile,subprocess
from pathlib import Path
from test_nes_retail1193 import MESEN,ROOT as REPO
from edge_galaga1309 import scenes,layout,Trial,blocks
from stage_nes_slots1310 import ROOT,link,prev
from itertools import islice

def run(target,mode,stream,offsets,folder,delay_us=0,*,sink=None,board=None,instrument=None,skew=0):
    folder.mkdir(parents=True,exist_ok=True)
    peer=Trial(target,mode,offsets)
    peer.restart(stream)
    if board is not None:
        peer.uc.mem_write(peer.symbols['nes_board_id'],bytes([board]))
    for i in range(1,len(stream)+1):assert peer.play_frame(i)
    program=bytes.fromhex((sink or prev.ROOT/'nr0/sink-program.hex').read_text())
    rom=bytearray(b'\xff'*32768)
    rom[:len(program)]=program
    rom[-64:]=program[0x13c0:0x1400]
    if skew:
        assert rom[0x1b00:0x1b0d]==bytes([255])*13
        # A test trampoline moves reset relative to the free-running beam.
        rom[-4:-2]=bytes.fromhex('00 9b')
        rom[0x1b00:0x1b0d]=bytes.fromhex('18 fb c2 10 a2')+skew.to_bytes(2,'little')+bytes.fromhex('ca d0 fd 4c 00 80')
    script=(REPO/'tests/nes-functional/retail_poll1193.lua').read_text()
    script='local ready=0\n'+script.replace('    if not packet then','''    if emu.getState().masterClock<ready then return 0 end
    if not packet then''')
    script=script.replace('event("final",generation);waiting=true','event("final",generation);waiting=true; if generation==1 then ready=emu.getState().masterClock+'+str(round(delay_us*21.47727))+' end')
    script=script.replace('reads=0;index=index+1','reads=0;index=index+1;event("head",index,p(0),p(1),p(8))')
    script=script.replace('  packet=nil','  event("retire",index,p(0),p(1),p(8));packet=nil')
    script=script.replace('generation=p(8)+256*p(9);',"""generation=p(8)+256*p(9);
    local ram=emu.memType.snesWorkRam
    local bank=(generation-1)%2
    local base=0x15000+bank*0x8000
    local file=assert(io.open(BASE.."/map"..generation,"wb"))
    for i=0,4095 do file:write(string.char(emu.read(base+i,ram))) end
    file:close()
    """)
    if instrument:script=instrument(script)
    pages=[bytearray(4096),bytearray(4096)]
    expected=[]
    with tempfile.TemporaryDirectory(prefix='g1310-') as tmp:
        work=Path(tmp)
        (work/'consumer.sfc').write_bytes(rom)
        with (work/'packets').open('w') as f:
            for q in peer.trace:
                if q[0]!=225:continue
                p=q[1:-2]
                def word(at):return int.from_bytes(p[at:at+2],'little')
                if p[1]==2:
                    page=pages[(word(8)-1)%2]
                    a=word(10)
                    data=p[16:] if p[0]==2 else p[16:]*(word(14)//2)
                    page[a:a+len(data)]=data
                if p[0]==3:expected.append(bytes(pages[(word(8)-1)%2]))
                f.write(p.hex()+'\n'+('00'*word(14) if p[0]==7 else '')+'\n')
        (work/'test.lua').write_text('BASE="'+work.as_posix()+'"; LAST='+str(len(stream))+'\n'+script)
        with (folder/'mesen.log').open('wb') as log:
            r=subprocess.run([str(MESEN),'--testRunner',str(work/'test.lua'),str(work/'consumer.sfc'),
                '--timeout=15','--doNotSaveSettings','--enableStdout','--debug.scriptWindow.allowIoOsAccess=true'],
                stdout=log,stderr=subprocess.STDOUT,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'))
        lines=(work/'events').read_text().splitlines()
        (folder/'events').write_text('\n'.join(lines))
        assert r.returncode==0 and lines[-1].startswith('next_poll'),lines[-5:]
        for g,v in enumerate(expected,1):
            observed=(work/f'map{g}').read_bytes()
            assert observed==v,(g,observed[:20],v[:20])
    stats=[]
    for g in map(str,range(1,len(stream)+1)):
        events=[s.split() for s in lines if s.startswith(('head','retire')) and s.endswith(' '+g)]
        assert len(events)%2==0
        groups={}
        for a,b in zip(events[::2],events[1::2]):
            assert a[3:]==b[3:] and (a[0],b[0])==('head','retire')
            key={1:'begin',3:'seal',7:'tile'}.get(int(a[4]),'section'+a[5])
            groups[key]=groups.get(key,0)+int(b[1])-int(a[1])
        stats.append(dict(packets=len(events)//2,clocks=groups,final=int(events[-1][1]),line=int(events[-1][2])))
    print(folder.name,delay_us,stats[1]["clocks"].get("section2",0),stats[1]["final"]-stats[0]["final"],flush=True)
    return stats

def main(trial):
    samples=list(islice(scenes(),8))
    a=layout()
    results={}
    for phase in range(2):
        source=[blocks(p,generation=g) for g,(_,p,_) in enumerate(samples[phase::2],1)]
        for delay in range(0,16001,2000):
            key=f'{phase}-{delay}'
            pair=results[key]={}
            for name,path,mode in [('old',prev.link('rows04'),'debug'),('debug',link(trial),'debug'),('release',link(trial),'release')]:
                pair[name]=run(path,mode,source,a,ROOT/trial/'cpu'/(name+key),delay)
            assert pair['debug']==pair['release']
            assert pair['debug'][1]['clocks']['section2']<pair['old'][1]['clocks']['section2']
            def gap(row):return row[1]['final']-row[0]['final']
            pair['gain']=gap(pair['old'])-gap(pair['debug'])
            assert pair['gain']>-1364
    (ROOT/trial/'consumer.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main(sys.argv[1])
