# SPDX-License-Identifier: MIT
"""Inspect scroll-port writes in the actual M5U 65816 on synthetic MMIO.

After hit1453.py check column, run with arguments receiver03 column.
Use a fresh directory name on each retry.
"""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import column_fps1435 as cpu
from hit1453 import ROOT,OLD
import json,sys

BUS=r"""
local function probe(a,v)
 local st=emu.getState()
 record(st,'mmio',string.format('%06x %02x %d %s %s',a,v,gen,tostring(st['ppu.scanline']),tostring(st['ppu.cycle'])))
end
emu.addMemoryCallback(probe,emu.callbackType.write,0x210d,0x210e)
emu.addMemoryCallback(probe,emu.callbackType.write,0x420c,0x420c)
"""
def main(name,link):
    # Keep the synthetic pages. Replace their
    # constant HDMA runs with target H/V offsets and actual lengths
    # from consecutive ARM poses. Rebuild the matching SEAL metadata.
    from struct import pack
    trial=json.loads((ROOT/(link+'-release.json')).read_text())
    expected=[]
    def payload(fmt,*args):
        if fmt=='<12H' and args[10]==0x4891:
            return pack(fmt,*args[:6],*expected[-1][0][2:],*args[8:])
        if fmt!='<BHHBHHB':return pack(fmt,*args)
        phase=trial['events'][len(expected)]['phases']
        offsets=[(y,n,(h+args[1])&511,v) for y,n,h,v in phase]
        expected.append(offsets)
        return b''.join(pack('<BHH',n,h,v) for y,n,h,v in offsets)+bytes(1)

    dest=ROOT/name
    dest.mkdir()
    prog=(OLD/'907/live/m5u/sink-program.hex')
    assert prog.read_bytes()==cpu.PROGRAM.read_bytes()
    program=bytes.fromhex(prog.read_text())
    cart=bytearray((cpu.CLIENT/'sink165.sfc').read_bytes())
    cart[:len(program)]=program
    rom=dest/'client.sfc'
    rom.write_bytes(cart)
    script=cpu.script
    def extra(out,case):return script(out,case).replace('local function hex(s)',BUS+'\nlocal function hex(s)')
    with patch.object(cpu,'script',extra),patch.object(cpu,'pack',payload):
        cpu.run(dest,'dense',rom)
    lines=(dest/'dense/events.csv').read_text().splitlines()
    events=[l for l in lines if ',mmio,' in l or ',map,' in l or ',ack,0103' in l]
    (dest/'trace.txt').write_text('\n'.join(events))
    blocks=[]
    writes=[]
    for line in events:
        tick,typ,val=line.split(',')
        if typ!='mmio':continue
        a,v,g,y,dot=val.split()
        if a=='00420c':continue
        writes.append((a,int(v,16),int(g),int(y)))
        if len(writes)==4:
            assert [w[0] for w in writes]==['00210d']*2+['00210e']*2
            h,v=int.from_bytes(bytes(z[1] for z in writes[:2]),'little'),int.from_bytes(bytes(z[1] for z in writes[2:]),'little')
            blocks.append((int(g),int(y),h,v))
            writes.clear()
    assert not writes
    primers=[]
    hits=0
    for g,rows in enumerate(expected,1):
        a,b,c,d=[x for x in blocks if x[0]==g-1 and x[1]>=224][0]
        primers.append(b)
        assert (c,d)==rows[0][2:]
        expected_seq=[(y,h,v) for y,n,h,v in rows]
        actual=[(y,h,v) for index,y,h,v in blocks if index==g and y<224]
        assert actual and not len(actual)%len(rows)
        assert actual==expected_seq*(len(actual)//len(rows)),(g,actual,expected_seq)
        hits+=len(actual)
    result=dict(program_sha256=sha256(program).hexdigest(),manual_lines=primers,
                ports_in_order=True,checked_hdma_groups=hits,scroll_rows=expected)
    (dest/'result.json').write_text(json.dumps(result))
    print('primers',primers,'HDMA groups',hits)

if __name__=='__main__':main(*sys.argv[1:])
