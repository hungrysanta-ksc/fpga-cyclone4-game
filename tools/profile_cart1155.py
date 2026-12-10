"""Same-picture A/B/A control. Literal input records, no timed bus or FPS model."""
from prepare_cart1155 import OUT,PRIOR
from plan_cart1106 import Machine,ELFFile,palette,fields,blocks,struct
from test_cart1154 import SAMPLES
from collections import Counter

def measure(i):
    src=OUT/'release/link/src'
    parts=fields('zrev'+str(i),OUT=PRIOR,edition=1154)
    m=Machine(src,palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000))
    with (src/'obj-nes-100/sd2snes.elf').open('rb') as f:
        addr=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('nes_board_id')[0]['st_value']
    m.u.mem_write(addr,bytes([0xb7]))
    summary=[]
    for gen in [1,2,3]:
        m.packets=blocks(parts,wide=True,generation=gen)
        m.index=m.spi_calls=0
        m.start_token=(gen-1)*len(m.packets)
        m.prepared=False
        buf=0x20015000
        t=m.instructions
        for ix,b in enumerate(m.packets):
            m.index=ix
            if m.state_value()==2:assert m.call('nes_native165_prepare',[m.state,1,m.spi|1,0])==1
            m.u.mem_write(buf,b)
            assert m.call('nes_native165_packet',[m.state,m.start_token+ix,buf,len(b)])==1,(i,gen,ix)
        assert m.state_value()==4
        r=m.instructions
        assert m.call('nes_resident211_begin',[m.resident,1,1,gen,m.writer|1,0])==1
        m.plans=[]
        assert m.call('nes_native_video211_plan',[m.state,m.lut,m.video,m.resident])==1
        p=m.instructions
        bank=m.u.mem_read(m.resident+m.layout['nes_resident211']['target'],1)[0]
        assert m.call('nes_resident211_commit',[m.resident,gen,gen,bank,1])==1
        m.call('nes_native165_consumed',[m.state])
        kinds=Counter(bytes.fromhex(q)[6] for _,q in m.plans)
        summary.append(dict(bank=bank,receive_instructions=r-t,plan_instructions=p-r,plans=len(m.plans),obj=kinds[1],tile_bytes=16*(len(m.plans)+kinds[1])))
    return dict(second=i,geometry=list(map(len,parts)),passes=summary)

if __name__=='__main__':
    import json
    data=[]
    for i in SAMPLES:
        row=measure(i)
        data.append(row)
        print(i,[(p['plans'],p['tile_bytes'],p['plan_instructions']) for p in row['passes']],flush=True)
    (OUT/'profile.json').write_text(json.dumps(data))
