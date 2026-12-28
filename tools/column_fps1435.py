# SPDX-License-Identifier: MIT
"""Replay the M5U 32-row column ABI against ordinary DATA on the packed 65816."""
from hashlib import sha256
import ctypes
import json
import os
from pathlib import Path
from struct import pack, pack_into, unpack_from
import subprocess
import sys

TOOLS = Path(__file__).resolve().parent
PROBES = TOOLS.parents[1] / 'probes'
OUT = PROBES / 'nes-window1435/column'
PROGRAM = PROBES / 'nes-window1435/direct03/m5u/sink-program.hex'
CLIENT = PROBES / 'nes-ff3-1050/client'
MESEN = Path('C:/works/emucap/adapters/mesen2/work/mesen/bin/win-x64/Release/Mesen.exe')
SUCCESS = ('dense', 'strip', 'mapfirst', 'delayed')
MASTER = 21_477_272


def frames():
    """Two cold banks followed by moving edges, catch-up and a right-page update."""
    page = bytearray(4096)
    for i in range(2048):
        pack_into('<H', page, i*2, 0x2001 + (i+i//32) % 3)
    for serial, (column, scroll) in enumerate((
        (None, 0), (None, 0), (31, 254), (30, 245),
        (None, 241), (3, 24), (None, 21),
    ), 1):
        if column is not None:
            for y in (*range(8),*range(12,32)):
                at = y*64+column*2
                page[at] = 1 + page[at] % 3
        if serial == 6:
            page[2050] = 1 + page[2050] % 3
        yield serial, scroll, bytes(page)


def fixture(case):
    # The dense control and strip use the same final maps and history. Calculate
    # the changed columns independently from both committed map images.
    history = []
    packets = []
    for g, x, page in frames():
        seq = 0
        def emit(op, sec, offset, data, bulk=b''):
            nonlocal seq
            head = pack('<BBHIHHHH', op, sec, seq, g, g, offset, len(data), len(bulk))
            packets.append((head+data, bulk))
            seq += 1

        def literal(section, at, data):
            for i in range(0, len(data), 192):
                emit(2, section, at+i, data[i:i+192])

        emit(1, 0, 0, pack('<HHII', 0x4891, (g-1)&1, g-1, 1))
        tiles = bytes(16) + b''.join(bytes((255 if c&1 else 0, 255 if c&2 else 0))*8 for c in (1, 2, 3))
        if case not in ('mapfirst','delayed'):
            emit(7, 0, 0, pack('<I', g), tiles)
        if g <= 2:
            if (case == 'cold' and g == 1) or (case == 'second' and g == 2):
                emit(10, 2, 0, pack('<IHH', 1, 0, 0) + bytes(64))
            else:
                literal(2, 0, page)
        else:
            old = history[-2:]
            if g >= 6:
                literal(2, 2048, page[2048:2112])
            def different(col):
                return any(im[i:i+2] != page[i:i+2] for im in old
                           for i in range(2*col, 2048, 64))
            cols = [k for k in range(32) if different(k)]
            assert cols == {3:[31], 4:[30,31], 5:[30], 6:[3], 7:[3]}[g]
            if case == 'dense':
                literal(2, 0, page[:512])
                literal(2, 768, page[768:2048])
            else:
                payload = pack('<IHH', g-2, 0, 2*cols[0]) + b''.join(
                    page[i:i+2] for col in cols for i in range(2*col, 2048, 64))
                if g == 3:
                    if case == 'stale':
                        payload = pack('<I', 2)+payload[4:]
                    if case == 'zero':
                        payload = bytes(4)+payload[4:]
                    if case == 'odd':
                        payload = payload[:6]+pack('<H', 61)+payload[8:]
                    if case == 'width24':
                        payload += bytes(2)
                    if case == 'cross':
                        payload += bytes(64)
                emit(10, 2, 0, payload)
                if g == 3 and case == 'overlap':
                    literal(2, 0, page[:64])

        if case in ('mapfirst','delayed'):
            emit(7, 0, 0, pack('<I', g), tiles)
        literal(3, 0, pack('<4H', 0, 31, 992, 31744) + bytes(504))
        literal(4, 0, bytes((0, 240, 0, 0))*128 + bytes(32))
        scroll = pack('<BHHBHHB', 127, x, 0, 97, x, 0, 0)
        literal(5, 0, scroll)
        descriptor = pack('<12H', len(tiles), 0, 4096, 512, 544, len(scroll), x, 0, 4192, 24, 0x4891, 0)
        emit(3, 0, 0, descriptor+bytes([15])+bytes(143))
        history.append(page)
    return packets, history


LUA = r'''
local root,case=@ROOT@,@CASE@
local function open(name,mode) return assert(io.open(root..'/'..name,mode)) end
local input=open('feed.txt','rb')
local log=open('events.csv','w')
local queue,ack,token={},{},{}
local packet,tile,reads,claimed
local shown,gen,bg,finished=nil,0,nil,false
local function record(st,key,arg)
 log:write(st.masterClock,',',key,',',arg,'\n')
 log:flush()
 if key=='map' then bg=arg end
end
local function hex(s)
 return (s:gsub('.',function(x)return string.format('%02x',x:byte())end))
end
local function unhex(s)
 return (s:gsub('..',function(x)return string.char(tonumber(x,16))end))
end
local until_tick=0
local function sync(st)
 if st.masterClock<until_tick then return end
 if #queue>0 or finished or shown then return end
 local line=input:read('*l')
 if not line then finished=true return end
 local p,b=line:match('^(%x+) (%x*)$')
 queue[1]={unhex(p),unhex(b)}
end
local function dump(name,mem,at,n)
 local b={}
 for i=0,n-1 do b[i+1]=string.char(emu.read(at+i,mem)) end
 local f=open(name,'wb');f:write(table.concat(b));f:close()
end
local function receipt(status)
 local st=emu.getState()
 if status>=224 then
  assert(gen==(case=='cold' and 0 or case=='second' and 1 or 2) and packet:byte(9)==gen+1)
  assert(emu.read(0x1248,emu.memType.snesWorkRam)==gen)
  for i=0,7 do assert(emu.read(0x14d0+i,emu.memType.snesWorkRam)==0) end
  finished=true
 elseif status==1 then
  gen=gen+1
  assert(gen==packet:byte(9) and packet:byte(1)==3 and bg and bg&3==1)
  local bank=(gen-1)&1
  assert(bg==(bank==0 and 49 or 81))
  dump(gen..'.wram',emu.memType.snesWorkRam,0x15000+0x8000*bank,4096)
  dump(gen..'.vram',emu.memType.snesVideoRam,(bg&252)*512,4096)
  if gen>1 then
   dump(gen..'.peer',emu.memType.snesWorkRam,0x15000+0x8000*(1-bank),4096)
  end
  shown=st.frameCount
 else
  assert(status==0)
  if case=='delayed' and packet:byte(1)==10 then
   until_tick=st.masterClock+410000
  end
 end
end
local function fingerprint() return '' end
local admitted=false
@BUS@
emu.addEventCallback(function()
 local st=emu.getState()
 if shown and st.frameCount>shown then
  local screen=emu.getScreenBuffer()
  local f=open(gen..'.rgb','wb')
  for y=0,238 do
   local row={}
   for x=0,255 do
    local b=screen[y*256+x+1]
    row[#row+1]=string.char((b>>16)&255,(b>>8)&255,b&255)
   end
   f:write(table.concat(row))
  end
  f:close();shown=nil
 end
 if finished then log:close();emu.stop(0) end
 assert(st.frameCount<200,'timeout')
end,emu.eventType.endFrame)
'''


def script(out, case):
    # VMAIN is write only. Observe the setting at the actual MDMAEN write.
    # Reuse the tested MMIO callbacks with one queue head at a time. These
    # correctness tests do not model SPI throughput or ARM scheduling.
    src = (TOOLS/'nes_joint1276.lua').read_text(encoding='utf-8-sig')
    bus = src[src.index('local function pb'):src.index('emu.addEventCallback(')]
    def replace(old, new):
        nonlocal bus
        assert bus.count(old) == 1
        bus = bus.replace(old, new)
    replace('table.remove(queue,1)', 'receipt(ack[1]);table.remove(queue,1)')
    replace("record(st,'head',pb(0))", """record(st,'head',pb(0))
   if case=='omitted' and pb(0)==10 then
    local m=emu.memType.snesWorkRam
    emu.write(0x15000,emu.read(0x15000,m)~1,m)
   end""")
    replace('pb(0)==3 and pw(8)==@STOP@', "case=='stop' and pb(0)==10 and admitted")
    replace('return pb(a-0x400000)', 'admitted=pb(0)==10;return pb(a-0x400000)')
    replace('local n,port,remain=0,0,0', """local n,port,remain=0,0,0
local vmain=0
emu.addMemoryCallback(function(a,v)
 vmain=v
end,emu.callbackType.write,0x2115,0x2115)""")
    replace("record(emu.getState(),'dma',port*65536+n)", """
  if port==24 then
   assert(vmain==128 or (vmain==129 and n==64))
   record(emu.getState(),vmain==129 and 'column' or 'linear',n)
  end""")
    short = ctypes.create_unicode_buffer(1024)
    length = ctypes.windll.kernel32.GetShortPathNameW(str(out), short, len(short))
    assert 0 < length < len(short)
    root = json.dumps(Path(short.value).as_posix(), ensure_ascii=False)
    return (LUA.replace('@BUS@', bus).replace('@ROOT@', root)
            .replace('@CASE@', json.dumps(case)))


def service(events,packets):
    heads=[int(t) for t,k,_ in events if k=='head']
    acks=[int(t) for t,k,_ in events if k=='ack']
    assert len(heads)==len(acks)==len(packets)
    cols=[int(v) for t,k,v in events if k=='column']
    assert cols==([64]*6 if any(q[0]==10 for q,_ in packets) else [])
    first=next(i for i,(q,_) in enumerate(packets) if q[8]==3)
    m=[i for i,(q,_) in enumerate(packets) if q[8]>=3 and q[1]==2 and unpack_from('<H',q,10)[0]<2048]
    vram=sum(int(v) for t,k,v in events if k in ('column','linear') and int(t)>=heads[first])
    # Each new frame also includes a tile and the last two add a right row.
    assert vram==7*64+(384 if cols else 5*1792),vram
    bulk={int(v):int(t) for t,k,v in events if k=='consume'}
    # The map goes to the non-visible bank before the tile is consumed
    # if the next queue head is late enough for an idle VBlank.
    column_times=[int(t) for t,k,v in events if k=='column']
    early=sum(t<bulk[g] for t,g in zip(column_times,[3,4,4,5,6,7]))
    return dict(early_columns=early,columns=len(cols),left_dma_B=vram-7*64,
                map_service_ms=sum(acks[i]-heads[i] for i in m)*1000/MASTER,
                E1_B=sum(len(packets[i][0])+3 for i in m))


def run(dest, case, rom):
    out = dest/case
    out.mkdir()
    packets, history = fixture(case)
    (out/'feed.txt').write_text(''.join(f'{p.hex()} {t.hex()}\n' for p,t in packets),
                                encoding='ascii', newline='\n')
    lua = out/'run.lua'
    lua.write_text(script(out, case), encoding='utf8')
    with (out/'mesen.log').open('wb') as log:
        subprocess.run([MESEN, '--testRunner', lua, rom, '--timeout=15', '--doNotSaveSettings',
                        '--enableStdout', '--snes.disableFrameSkipping=true',
                        '--debug.scriptWindow.allowIoOsAccess=true', '--debug.scriptWindow.scriptTimeout=30'],
                       cwd=out, stdout=log, stderr=subprocess.STDOUT, timeout=80, check=True,
                       env=dict(os.environ, DOTNET_ROOT='C:/works/dotnet', DOTNET_ROOT_X64='C:/works/dotnet'),
                       creationflags=subprocess.CREATE_NO_WINDOW)
    events = [line.split(',') for line in (out/'events.csv').read_text().splitlines()]
    ack = [bytes.fromhex(data) for _,e,data in events if e=='ack']
    count = 7 if case in SUCCESS else {'cold':0,'second':1}.get(case,2)
    assert sum(a[0]==1 for a in ack) == count, (case,ack[-1].hex())
    if count == 7:
        assert len(ack)==len(packets) and ack[-1][:2]==bytes((1,3))
    else:
        assert ack[-1][:2] == bytes((228 if case=='stop' else 224, 2 if case=='overlap' else 10))
    digests = []
    for g, page in enumerate(history[:count],1):
        for suffix in ('wram','vram'):
            assert (out/f'{g}.{suffix}').read_bytes()==page, (case,g,suffix)
        if g>1:
            assert (out/f'{g}.peer').read_bytes()==history[g-2], (case,g,'peer')
        rgb = (out/f'{g}.rgb').read_bytes()
        assert len(rgb)==239*256*3 and len(set(rgb))>1
        digests.append(sha256(rgb).hexdigest())
        if case!='dense':
            assert rgb==(dest/f'dense/{g}.rgb').read_bytes(), (case,g,'pixels')
    if count==7:
        assert digests[0]==digests[1] and len(set(digests))==6
    print('PASS', case, count, ack[-1].hex(), flush=True)
    return dict(display_acks=count, last_ack=ack[-1].hex(), packets=len(ack),
                wram_checked_B=count*4096, vram_checked_B=count*4096,
                previous_wram_checked_B=max(0,count-1)*4096, image_sha256=digests,
                service=service(events,packets) if count==7 else None,
                compared_pixels=count*256*239 if case!='dense' else 0)


def main(name):
    assert name.isalnum()
    dest = OUT/name
    dest.mkdir(parents=True)
    program = bytes.fromhex(PROGRAM.read_text())
    assert len(program)==7168
    cart = bytearray((CLIENT/'sink165.sfc').read_bytes())
    cart[:len(program)] = program
    rom = dest/'client.sfc'
    rom.write_bytes(cart)
    results = {k:run(dest,k,rom) for k in (*SUCCESS,'cold','second','zero','stale','odd','width24',
                                          'cross','overlap','omitted','stop')}
    assert results['delayed']['service']['early_columns']>0
    report = dict(program_sha256=sha256(program).hexdigest(), cases=results,
                  master_hz=MASTER,
                  note='MMIO head to ACK in master ticks. Busy sums omit inter-head gaps. Wire savings are nominal and can overlap service.',
                  scope='Packed M5U 65816, synthetic single-head MMIO. No ARM/FPGA timing.')
    (dest/'result.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main(sys.argv[1])
