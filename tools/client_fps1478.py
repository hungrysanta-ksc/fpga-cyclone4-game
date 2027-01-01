# SPDX-License-Identifier: MIT
"""Replay linked E1/bulk traffic on the packed V47 client. Single-head MMIO."""
from check_fps1478 import q,OUT,BASE,fold,patch,sample
import column_fps1432 as column
from struct import unpack_from
from hashlib import sha256
import subprocess,json,os,sys


def check(key,trial):
    frames=sample(key)[0] if key!='mix' else sum([sample(k)[0] for k in ('jump50','attack','jump18','idle803')],[])*2
    count=len(frames)
    root=BASE/'release1476' if trial=='base' else OUT/trial
    runner=q.c.Trial(root,'release',q.c.layout(root,'release'))
    output=[]
    feed=[]
    start=0
    def picture(p,bank,scroll,oam,n):
        nonlocal start
        for t in runner.trace[start:]:
            if t[0]!=225:continue
            data=t[1:-2]
            bulk=bytearray()
            if data[0]==7:
                off,_,size=unpack_from('<3H',data,10)
                kind=data[1]
                step=16<<kind
                for i in range(off//step,(off+size)//step):
                    tile=bank[0][kind,i]
                    bulk.extend(tile[y] for x in range(8) for y in (x,x+8))
                    bulk.extend(bytes(16*kind))
                assert len(bulk)==size
            feed.append(f'{data.hex()} {bulk.hex()}\n')
        start=len(runner.trace)
        output.append((bytes(bank[1]),bytes(oam)))
        return fold(p,bank,scroll,oam,n)
    with patch.object(q.c,'picture',picture),patch.object(q.c.video,'upload',q.b.masked):
        q.c.play(runner,162,frames,False,dirty_pages=[255]*count)
    path=OUT/('client-'+key+'-'+trial)
    path.mkdir(exist_ok=True)
    (path/'feed.txt').write_text(''.join(feed),encoding='ascii',newline='\n')
    src=column.script(path,'dense').replace("shown=st.frameCount", """dump(gen..'.oam',emu.memType.snesSpriteRam,0,544)
  record(st,'show',st['ppu.scanline'])
  shown=st.frameCount""")
    # Observe the descriptor fetch and VBlank polls without replacing any register read.
    src=src.replace(" admitted=pb(0)==10;", """ if pb(0)==3 and a==0x400000+#packet-1 then record(emu.getState(),'descriptor',a) end
 admitted=pb(0)==10;""")
    src+="""
local lastPoll=nil
emu.addMemoryCallback(function(a,v)
 if packet and pb(0)==3 then
  local st=emu.getState()
  if lastPoll and st.masterClock-lastPoll<256 then record(st,'poll',st.masterClock-lastPoll) end
  lastPoll=st.masterClock
 end
end,emu.callbackType.read,0x4212,0x4212)
"""
    src=src.replace(' if a==0x6001 then',' if a==0x6001 then\n  if packet and pb(0)==3 then record(emu.getState(),"stopcheck",0) end')
    src=src.replace(' if a==0x4301 then port=v',' if a==0x4304 then record(emu.getState(),"source",v) end\n if a==0x4301 then port=v')
    (path/'run.lua').write_text(src,encoding='utf8')
    cart=bytearray((column.CLIENT/'sink165.sfc').read_bytes())
    client=bytes.fromhex((BASE.parent/'nes-window1475/active/v47/sink-program.hex').read_text())
    cart[:len(client)]=client
    (path/'client.sfc').write_bytes(cart)
    with (path/'mesen.log').open('wb') as log:
        subprocess.run([column.MESEN,'--testRunner',path/'run.lua',path/'client.sfc',
                        '--timeout=30','--doNotSaveSettings','--enableStdout','--snes.disableFrameSkipping=true',
                        '--debug.scriptWindow.allowIoOsAccess=true','--debug.scriptWindow.scriptTimeout=30'],
                       cwd=path,stdout=log,stderr=subprocess.STDOUT,timeout=75,check=True,
                       env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                       creationflags=subprocess.CREATE_NO_WINDOW)
    events=[x.split(',') for x in (path/'events.csv').read_text().splitlines()]
    ack=0
    result=[]
    seal=None;source=None
    for t,k,v in events:
        if k=='source':source=int(v)
        if k=='head' and v=='3':checks=0;strobes=0
        if seal and k=='stopcheck':checks+=1
        if seal and k=='dma' and source==127:strobes+=int(v)%65536
        if k=='head' and v=='1':begin=int(t)
        if k=='head' and v=='3':seal=int(t);dma=[];last=None;fetch=None;active=0;poll=0;first=None
        if seal and k=='descriptor':fetch=int(t)
        if seal and k=='poll':poll+=int(v)
        if seal and k=='dma':
            dma.append(int(v)%65536)
            begin_dma=int(t)
            if first is None:first=int(t)
        if seal and k=='enddma':last=int(t);active+=last-begin_dma
        if k=='ack':
            ack+=1
            assert bytes.fromhex(v)[0] in (0,1)
        if k=='show':
            i=len(result)+1
            assert seal and last and 225<=int(v)<262
            assert (path/f'{i}.oam').read_bytes()==output[i-1][1]
            assert (path/f'{i}.vram').read_bytes()==output[i-1][0]
            result.append(dict(probes=checks,strobe_bytes=strobes,scanline=int(v),dma=dma,seal_to_last_dma=last-seal,seal_ack=int(t)-seal,
                               fetch=fetch-seal if fetch else None,first_dma=first-seal,
                               active=active,poll=poll,after_dma=int(t)-last,
                               begin_ack=int(t)-begin,rgb=sha256((path/f'{i}.rgb').read_bytes()).hexdigest()))
            seal=None
    assert len(result)==count==len(output) and ack==len(feed)
    print(key,trial,[sum(x[k] for x in result) for k in ('begin_ack','seal_ack')],sum(sum(x['dma']) for x in result),flush=True)
    return result


if __name__=='__main__':
    for key in sys.argv[2:]:
        for trial in sys.argv[1].split(','):
            report=check(key,trial)
            if trial!='base':
                prior=json.loads((OUT/('client-'+key+'-base.json')).read_bytes())
                assert [x['rgb'] for x in report]==[x['rgb'] for x in prior]
            (OUT/('client-'+key+'-'+trial+'.json')).write_text(json.dumps(report,indent=2))
