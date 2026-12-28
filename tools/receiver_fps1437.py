# SPDX-License-Identifier: MIT
"""Mesen single-head replay of the measured packet streams; no FPS inference."""
import json
import os
from hashlib import sha256
import subprocess
import sys
import column_fps1435 as c
from prepare_fps1437 import OUT, ARM


def replay(root,scene,trial,delay):
    out=root/f'{scene}-{trial}-{delay}'
    out.mkdir()
    feed=(OUT/f'{scene}-{trial}.txt').read_bytes()
    (out/'feed.txt').write_bytes(feed)
    packets=feed.splitlines()
    frames=sum(p.startswith(b'03') for p in packets)
    s=c.script(out,'dense')
    s=s[:s.index('local function sync(st)')]+'''
local start=nil
local pending=nil
local function sync(st)
 if #queue>0 or finished or shown then return end
 if not pending then
  local line=input:read('*l')
  if not line then finished=true return end
  local p,b,n=line:match('^(%x+) (%x*) (%d+)$')
  if p:sub(1,2)=='01' then start=st.masterClock end
  pending={unhex(p),unhex(b),start+@DELAY@+math.floor(tonumber(n)*@TICKS@)}
 end
 if st.masterClock>=pending[3] then
  queue[1]={pending[1],pending[2]}
  pending=nil
 end
end
'''.replace('@DELAY@',str(delay)).replace('@TICKS@',str(c.MASTER*8/5250000))+s[s.index('local function dump'):]
    lua=out/'run.lua'
    lua.write_bytes(s.encode())
    with (out/'mesen.log').open('wb') as log:
        subprocess.run([c.MESEN,'--testRunner',lua,root/'client.sfc','--timeout=22','--doNotSaveSettings',
                        '--enableStdout','--snes.disableFrameSkipping=true',
                        '--debug.scriptWindow.allowIoOsAccess=true','--debug.scriptWindow.scriptTimeout=30'],
                       cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=75,check=True,
                       env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                       creationflags=subprocess.CREATE_NO_WINDOW)
    displays=[]
    received=0
    first=None
    for line in (out/'events.csv').read_text().splitlines():
        stamp,k,v=line.split(',')
        if k=='head' and v=='1':
            seal=None
            first=int(stamp)
            early=late=0
        if first is None: continue
        if k=='head' and v=='3':
            seal=int(stamp)
        if k in ('linear','column'):
            if seal is None: early+=int(v)
            else: late+=int(v)
        if k!='ack': continue
        received+=1
        ack=bytes.fromhex(v)
        assert ack[0] in (0,1), (out,ack.hex())
        if ack[0]==1:
            g=len(displays)+1
            assert ack[1]==3 and seal and ack[8]==g
            displays.append(dict(g=g,head_ack=int(stamp)-first,seal_ack=int(stamp)-seal,
                                 early_vram=early,late_vram=late))
            for ext in ('rgb','wram','vram'):
                value=(out/f'{g}.{ext}').read_bytes()
                assert len(value)==(256*239*3 if ext=='rgb' else 4096)
                if trial!='base':
                    assert value==(root/f'{scene}-base-{delay}/{g}.{ext}').read_bytes(),(scene,delay,g,ext)
    assert received==len(packets) and len(displays)==frames
    return displays


def main(name):
    assert name.isalnum()
    root=OUT/name
    root.mkdir()
    rom=bytearray((c.CLIENT/'sink165.sfc').read_bytes())
    program=bytes.fromhex(c.PROGRAM.read_text())
    rom[:len(program)]=program
    (root/'client.sfc').write_bytes(rom)
    result=dict(program=sha256(program).hexdigest(),scope='Packed M5U 65816, single MMIO head, relative release from ARM SPI byte counts at nominal 5.25 MHz. No host instruction or physical timing.',trials={})
    for scene in ('left','turn'):
        for delay in (0,120000,240000):
            for trial in ('base',ARM.name):
                key=f'{scene}-{trial}-{delay}'
                result['trials'][key]=replay(root,scene,trial,delay)
                print('PASS',key,flush=True)
    (root/'result.json').write_bytes(json.dumps(result,indent=2).encode())


if __name__=='__main__':
    main(sys.argv[1])
