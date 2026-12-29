# SPDX-License-Identifier: MIT
"""Seed known counters at a fully drained boundary, then cross all three wraps."""
import json
from village1454_clock import OUT,wire,layout,samples,Clock
from wire_galaga1304 import crc
from check_nes_transport584 import ELFFile,member_offset


def fields(src):
    records={}
    with (src/'obj-nes-100/sd2snes.elf').open('rb') as f:
        for unit in ELFFile(f).get_dwarf_info().iter_CUs():
            for die in unit.iter_DIEs():
                if die.tag!='DW_TAG_structure_type' or 'DW_AT_name' not in die.attributes or 'DW_AT_byte_size' not in die.attributes:continue
                name=die.attributes['DW_AT_name'].value.decode()
                if name in ('nes_native_runtime165','nes_sink_window184'):
                    records[name]={c.attributes['DW_AT_name'].value.decode():member_offset(c) for c in die.iter_children() if c.tag=='DW_TAG_member'}
                    if len(records)==2:return records
    raise AssertionError(records.keys())


def trial(key,mode,sources,masks):
    root=OUT.parent/key
    m=Clock(root,mode,layout(root,mode))
    f=fields(root/mode/'link/src')
    m.generations=[65531,65533,65535,0,1]
    m.board=200
    m.limit=6000
    source=[wire.rebind(b,g,masks[i]) for i,(g,b) in enumerate(zip(m.generations,sources))]
    m.restart(source)
    m.token=65519
    assert m.step(0,0) and m.token<65519
    assert m.peer.sent==m.peer.retired and not m.peer.pending
    transport=m.runtime+f['nes_native_runtime165']['transport']
    # Begin the warm frame 49 packets before the 16-bit counter wraps.
    start=65536-49
    bias=start-m.peer.sent
    for name in ('sent','retired'):
        loc=transport+f['nes_sink_window184'][name]
        assert int.from_bytes(m.uc.mem_read(loc,2),'little')==m.peer.sent
        m.uc.mem_write(loc,start.to_bytes(2,'little'))
    original=m.peer.exchange
    def shifted(tx,t):
        data=original(tx,t)
        if tx[0]!=0xe0:return data
        out=bytearray(data)
        for at in (3,5):
            n=int.from_bytes(out[at:at+2],'big')
            out[at:at+2]=((n+bias)&65535).to_bytes(2,'big')
        out[19]=crc(out[1:19],8)
        return bytes(out)
    m.peer.exchange=shifted
    wrapped=[]
    for i in range(1,len(m.generations)):
        assert m.step(i,3*i)
        n=(m.peer.sent+bias)&65535
        wrapped.append(n)
        for name in ('sent','retired'):
            loc=transport+f['nes_sink_window184'][name]
            assert int.from_bytes(m.uc.mem_read(loc,2),'little')==n
    assert wrapped[0]==0 and m.calls.count(0xea)==5
    return dict(token=m.token,e8=m.calls.count(0xe8),ea=m.calls.count(0xea),
                generations=m.generations,sent=m.peer.sent,retired=m.peer.retired,post_ack=wrapped)


if __name__=='__main__':
    _,sources,masks=samples(1)
    report={}
    for key,mode in [('candidate','release'),('candidate','debug'),('long','debug')]:
        name=key+'-'+mode
        report[name]=trial(key,mode,sources,masks)
        print(name,report[name],flush=True)
    (OUT/'wrap.json').write_text(json.dumps(report,indent=2)+'\n')
