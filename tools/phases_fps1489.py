# SPDX-License-Identifier: MIT
"""Repeat the 65816 run with paired, staggered BEGIN phases after warm-up."""
from arm_fps1489 import OUT
import column_fps1432 as col
from shutil import copyfile
import json,os,subprocess

def run(label,ver,count):
    src=OUT/f'client-{label}{ver}-fixed'
    path=OUT/f'phase-{label}{ver}'
    path.mkdir(exist_ok=True)
    for f in ('client.sfc','feed.txt'):copyfile(src/f,path/f)
    script=(src/'run.lua').read_text()
    root=col.script(path,'dense').splitlines()[1]
    assert root.startswith('local root,case=')
    script=script.replace(script.splitlines()[1],root)
    script=script.replace('local function sync(st)','local begun=-1\nlocal function sync(st)').replace(" local line=input:read", """ if begun~=gen and gen>=2 then
  local y=st['ppu.scanline']
  if y<65+(gen*37)%146 or y>=220 then return end
 end
 begun=gen
 local line=input:read""").replace("record(st,'head',pb(0))","record(st,'head',pb(0)); if pb(0)==1 then record(st,'line',st['ppu.scanline']) end")
    (path/'phase.lua').write_text(script)
    with (path/'mesen.log').open('wb') as log:
        subprocess.run([col.MESEN,'--testRunner',path/'phase.lua',path/'client.sfc',
            '--timeout=55','--doNotSaveSettings','--enableStdout','--snes.disableFrameSkipping=true',
            '--debug.scriptWindow.allowIoOsAccess=true','--debug.scriptWindow.scriptTimeout=30'],
            cwd=path,stdout=log,stderr=subprocess.STDOUT,timeout=110,check=True,
            env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
            creationflags=subprocess.CREATE_NO_WINDOW)
    result=[]
    seal=None
    for line in (path/'events.csv').read_text().splitlines():
        t,k,v=line.split(',');t=int(t)
        if k=='line':start=t;y=int(v)
        if k=='head' and v=='3':seal=t;first=None;size=0
        if k=='dma' and seal:
            if first is None:first=t
            size+=int(v)&65535
        if k=='show':
            assert 225<=int(v)<262 and first
            result.append((y,t-start,t-seal,first-seal,size,int(v)))
            seal=None
    assert len(result)==count
    for i in range(1,count+1):
        for ext in ('rgb','oam','vram'):
            key=f'{i}.{ext}'
            assert (path/key).read_bytes()==(src/key).read_bytes(),(key,label,ver)
    return result[2:]

if __name__=='__main__':
    report={}
    for key,n in [('late150',50),('mixed',24),('late100',50)]:
        pair=[run(key,v,n) for v in (1488,1489)]
        assert all(abs(a[0]-b[0])<=1 for a,b in zip(*pair))
        totals=[]
        for frames in pair:
            totals.append(dict(n=len(frames),begin_show=sum(x[1] for x in frames),seal_show=sum(x[2] for x in frames),
                first_dma=sum(x[3] for x in frames),remaining=sum(x[4] for x in frames),
                missed=sum(x[1]>(262-x[0])*1364 for x in frames)))
        print(key,totals,flush=True)
        report[key]=totals
    (OUT/'phases.json').write_text(json.dumps(report,indent=2))
