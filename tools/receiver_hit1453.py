# SPDX-License-Identifier: MIT
"""Exercise the current M5U client, including real SNES HDMA, with the ARM's hit data.

Run receiver_hit1453.py {beta,candidate} TRIAL [flat] with the pinned 1452
captures or the 915/918 line pair verified against NMI +1. This one-head MMIO test measures neither SPI wall time nor FPS.
"""
import contextlib
from hashlib import sha256
import io
import json
import os
from struct import unpack_from, unpack
import subprocess
import sys
from unittest.mock import patch

import column_fps1435 as c
import hit1452 as hit
import replay_fps1432 as cpu
from prepare_cart1452 import ARM as OLD

ROOT = c.PROBES/'nes-window1453'
POSES = (919, 919) + (907, 907, 911, 911, 915, 915, 919, 919)*2


def stream(arm, mode, frames):
    # Store the PPU input only when the ordinary picture check runs, not
    # when its fault injection helper renders an intentionally stale table.
    runner = cpu.Trial(arm, mode, cpu.layout(arm, mode))
    original = cpu.picture
    starts, output, lines = [], [], []
    def picture(parts, bank, scroll, oam, count):
        # A single flat captured line occupies a blank normal map slot.
        # The input remains raw; reconstruct the actual transmitted layout.
        if parts[7]:
            y, = [i for i,v in enumerate(parts[4]) if (v>>49)&1]
            assert 0 < y < 223 and len(scroll)<=1121
            assert set(parts[7]) == {parts[5][0]}
            assert (parts[4][y-1]>>36)&255 == (parts[4][y+1]>>36)&255
            parts=[values[:] for values in parts]
            parts[4][y]=parts[4][y-1]
            parts[7]=[]
        when = len(runner.trace)
        if not starts or starts[-1] != when:
            start = starts[-1] if starts else 0
            starts.append(when)
            for q in runner.trace[start:when]:
                if q[0] != 225:
                    continue
                data = q[1:-2]
                bulk = b''
                if data[0] == 7:
                    off, _, n = unpack_from('<3H', data, 10)
                    kind = data[1]
                    step = 16 << kind
                    for index in range(off//step, (off+n)//step):
                        tile = bank[0][kind,index]
                        bulk += bytes(tile[y] for x in range(8) for y in (x,x+8)) + bytes(16*kind)
                    assert len(bulk) == n
                lines.append(f'{data.hex()} {bulk.hex()}\n')
            output.append((bytes(bank[1]), bytes(scroll), bytes(oam)))
        return original(parts, bank, scroll, oam, count)
    with patch.object(cpu, 'Trial', return_value=runner), patch.object(cpu, 'picture', picture):
        with contextlib.redirect_stdout(io.StringIO()):
            report = hit.base.transfer(arm, mode, frames)
    assert len(output) == len(frames)
    return ''.join(lines).encode(), output, report['report']['pixels_sha256']


def lua(path, inject):
    src = c.script(path, 'dense')
    def change(old, new):
        nonlocal src
        assert src.count(old) == 1
        src = src.replace(old, new)
    change('shown=st.frameCount', """shown=st.frameCount
  dump(gen..'.scroll',emu.memType.snesWorkRam,0x16500+0x8000*bank,1121)
  dump(gen..'.oam',emu.memType.snesSpriteRam,0,544)
  record(st,'show',gen)""")
    change('local admitted=false', """local admitted=false
emu.addMemoryCallback(function(a,v)
 if shown then
  local st=emu.getState()
  record(st,'reg'..(a-0x210d),st['ppu.scanline']*256+v)
 end
end,emu.callbackType.write,0x210d,0x210e)""")
    if inject:
        # Keep the actual ARM packet, DMA, checked WRAM and ACK unmodified.
        # After final ACK model a stale pair of scroll register settings
        # by changing only the two HDMA payloads in the displayed copy.
        # Restore those bytes before the next packet can enter the queue.
        change('local function receipt(status)', """local replaced={}
local function receipt(status)""")
        change("record(st,'show',gen)", """record(st,'show',gen)
  local mem=emu.memType.snesWorkRam
  local pos=0x16500+0x8000*bank
  local y=0
  local stale=nil
  while y<224 do
   local lines=emu.read(pos,mem)
   assert(lines>0 and lines<=127)
   if y==132 or y==133 then
    assert(stale and (y==133 or lines==1))
    for k=1,4 do
     replaced[#replaced+1]={pos+k,emu.read(pos+k,mem)}
     emu.write(pos+k,emu.read(stale+k,mem),mem)
    end
   elseif y==131 then
    stale=pos
   end
   pos=pos+5
   y=y+lines
  end
  assert(#replaced==8)""")
        change('f:close();shown=nil',"""f:close();shown=nil
  for _,v in ipairs(replaced) do emu.write(v[1],v[2],emu.memType.snesWorkRam) end
  replaced={}""")
    return src


def run(variant, trial, scene='poses'):
    assert scene in ('poses','flat')
    poses=POSES if scene=='poses' else (915,915,918,918,915,915,918,915)
    assert (hit.ROOT/'907/live/m5u/sink-program.hex').read_bytes()==c.PROGRAM.read_bytes()
    assert variant in ('beta','trial','candidate') and trial.isalnum()
    arm = OLD if variant == 'beta' else ROOT/variant
    path = ROOT/'receiver'/trial
    path.mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()):
        if scene=='flat':
            import hit1453
            images={n:hit1453.load(n)[0] for n in (915,918)}
            assert images[915][2] == images[918][2]
            assert not images[915][0][7] and len(images[918][0][7])==256
        else:
            images = {n:hit.capture(n) for n in sorted(set(poses))}
    frames = [images[n] for n in poses]
    assert len({f[1] for f in frames}) == 1
    feed, output, digest = stream(arm,'release',frames)
    print('packets ready',len(feed.splitlines()),flush=True)
    assert stream(arm,'debug',frames) == (feed,output,digest)
    clean = invoke(path,variant,feed,output,digest,False,poses)
    clean['scene']=scene
    # 224 active lines start at line seven of Mesen's 239-line SNES buffer.
    # Use the project's 64-entry 15-bit color table, without fitting colors
    # to the image under test. Entries 32 and 48 both specify white.
    lut=unpack('<64H',cpu.video.palette())
    rgb=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    for g,n in enumerate(poses,1):
        pixels=(path/f'{g}.rgb').read_bytes()[7*768:231*768]
        assert pixels == b''.join(rgb[x] for x in images[n][2]), (g,n)
    clean['pixels_checked']=len(poses)*256*224
    stale = invoke(path/'stale',variant,feed,output,digest,True,poses)
    wrong = []
    for i in range(1,len(poses)+1):
        a=(path/f'{i}.rgb').read_bytes()
        b=(path/f'stale/{i}.rgb').read_bytes()
        assert len(a)==len(b)==256*239*3
        wrong.append(sum(a[k:k+3]!=b[k:k+3] for k in range(0,len(a),3)))
    print('stale pair mismatches',wrong)
    if variant=='beta':
        assert min(wrong)>0
    else:
        assert not any(wrong)
    clean['stale_132_133_mismatches']=wrong
    clean['injection']='After display ACK, substitute line 131 offsets for HDMA writes at 132 and 133, then restore before next head.'
    clean['feed_sha256']=sha256(feed).hexdigest()
    clean['debug_release_same_feed']=True
    clean['stale_hdma_write_bytes']=stale['hdma_write_bytes']
    (path/'result.json').write_text(json.dumps(clean,indent=2)+'\n')


def invoke(path,variant,feed,output,digest,inject,poses):
    path.mkdir(exist_ok=True)
    (path/'feed.txt').write_bytes(feed)
    (path/'run.lua').write_bytes(lua(path,inject).encode())
    rom = bytearray((c.CLIENT/'sink165.sfc').read_bytes())
    program = bytes.fromhex(c.PROGRAM.read_text())
    rom[:len(program)] = program
    (path/'client.sfc').write_bytes(rom)
    args = [c.MESEN,'--testRunner',path/'run.lua',path/'client.sfc',
            '--timeout=30','--doNotSaveSettings','--enableStdout',
            '--snes.disableFrameSkipping=true','--debug.scriptWindow.allowIoOsAccess=true',
            '--debug.scriptWindow.scriptTimeout=30']
    with (path/'mesen.log').open('wb') as log:
        subprocess.run(args, cwd=path,stdout=log,stderr=subprocess.STDOUT,
                       timeout=75, check=True, creationflags=subprocess.CREATE_NO_WINDOW,
                       env=dict(os.environ, DOTNET_ROOT='C:/works/dotnet',
                                DOTNET_ROOT_X64='C:/works/dotnet'))
    print('mesen done',flush=True)
    return verify(path,variant,program,feed,output,digest,inject,poses)


def verify(path,variant,program,feed,output,digest,inject,poses):
    acks = []
    shown = []
    for line in (path/'events.csv').read_text().splitlines():
        _, k, value = line.split(',')
        if k == 'ack':
            acks.append(bytes.fromhex(value))
            assert acks[-1][0] in (0,1)
        if k == 'show':
            assert int(value)==len(shown)+1
            shown.append([])
        if k.startswith('reg'):
            shown[-1].append((int(value)//256, int(k[-1]), int(value)%256))
    assert len(acks) == len(feed.splitlines())
    assert len(shown) == len(output)
    pictures = {}
    frames = []
    for g,((page,scroll,oam),regs,nmi) in enumerate(zip(output,shown,poses,strict=True),1):
        def data(ext):
            return (path/f'{g}.{ext}').read_bytes()
        assert data('vram') == data('wram') == page, g
        if g>1:
            assert data('peer') == output[g-2][0]
        assert data('scroll')[:len(scroll)] == scroll
        assert data('oam') == oam
        expected=[]
        y=0
        for i in range(0,len(scroll),5):
            if not scroll[i]:
                break
            if y==131:
                seam=scroll[i+1:i+5]
            values=seam if inject and y in (132,133) else scroll[i+1:i+5]
            expected.extend((y, offset//2, value) for offset,value in enumerate(values))
            y+=scroll[i]
        assert y==224
        assert regs == expected*2, (g,regs[:30],expected[:30])
        image = data('rgb')
        assert pictures.setdefault(nmi,image) == image
        frames.append(dict(g=g,nmi=nmi,hdma_entries_per_frame=len(regs)//8,rgb_sha256=sha256(image).hexdigest()))
    if not inject:
        assert len(set(pictures.values()))==(4 if len(poses)==18 else 1)
    info = dict(arm=variant,mode='release',program=sha256(program).hexdigest(),packets=len(acks),
                digest=digest,hdma_write_bytes=sum(map(len,shown)),frames=frames,
                scope='Mesen SNES MMIO receiver, full visible frame between ACKs; no physical timing')
    print('PASS',len(frames),'frames',len(acks),'packets',info['hdma_write_bytes'],'HDMA register writes')
    return info


if __name__ == '__main__':
    run(*sys.argv[1:])
