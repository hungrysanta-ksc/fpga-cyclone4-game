"""Compare physical CHR service capacity with identical CPU and PPU traffic."""
from plan_cart1106 import Machine,ELFFile,palette,fields,blocks,struct
from test_cart1154 import SAVE,scene,pad,run,display
from prepare_cart1157 import *
from prepare_cart1154 import OUT as REF


def measure(i):
    src=OUT/'release/link/src'
    parts=fields('zrev'+str(i),OUT=REF,edition=1154)
    m=Machine(src,palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000))
    with (src/'obj-nes-100/sd2snes.elf').open('rb') as f:
        addr=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('nes_board_id')[0]['st_value']
    m.u.mem_write(addr,bytes([0xb7]))
    for gen in (1,):
        m.packets=blocks(parts,wide=True,generation=gen)
        m.index=m.spi_calls=0
        m.start_token=(gen-1)*len(m.packets)
        m.prepared=False
        buf=0x20015000
        for ix,b in enumerate(m.packets):
            m.index=ix
            if m.state_value()==2:assert m.call('nes_native165_prepare',[m.state,1,m.spi|1,0])==1
            m.u.mem_write(buf,b)
            assert m.call('nes_native165_packet',[m.state,m.start_token+ix,buf,len(b)])==1,(i,gen,ix)
        assert m.state_value()==4
        assert m.call('nes_resident211_begin',[m.resident,1,1,gen,m.writer|1,0])==1
        m.plans=[]
        assert m.call('nes_native_video211_plan',[m.state,m.lut,m.video,m.resident])==1
        p=m.instructions
        return [bytes.fromhex(q) for _,q in m.plans]

def compare_pins(root):
    # Bit 273 is ppu_valid. Bit 274 is the actual read strobe. Check
    # every address, consumed byte, colour and sample. Phase 2 can change
    # inter-dot latency, which is recorded separately.
    a,b=[(r/'zrev50-pins.txt').read_bytes().splitlines() for r in (PRIOR,root)]
    assert len(a)==len(b)>76000
    early=delay=0
    for i,(x,y) in enumerate(zip(a,b)):
        if x==y:continue
        x,y=x.split(),y.split()
        assert x[2:]==y[2:],(i,x,y)
        delay+=x[0]!=y[0]
        u,v=int(x[1],16),int(y[1],16)
        if u==v:continue
        assert u^v==1<<273 and not (u>>274&1),(i,x,y)
        early+=1
    return dict(samples=len(a),inactive_valid_edges=early,clock_gaps_changed=delay)

def replay():
    import hashlib
    key='zrev50'
    display(key,OUT=OUT,name='m5z',edition=1157)
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    (OUT/(key+'-pad.txt')).write_text(f'{60*SAVE} {pad("zrev",60*SAVE)} {hashlib.sha256(pins).hexdigest()}')

def trial(old=False,phase=1):
    root=OUT if not old and phase==1 else OUT/('prior2' if old and phase==2 else 'prior' if old else 'phase2')
    if root!=OUT:copytree((PRIOR if old else OUT)/'m5z',root/'m5z',dirs_exist_ok=True)
    board=root/'m5z'
    plans=measure(SAVE)
    assert len(plans)==92 and all(not p[40] and len(p)==42 for p in plans)
    def adapt(t):
        extra=(ROOT/'tests/nes-functional/cart1157_demand.svh').read_text()
        extra=extra.replace('PLAN_COUNT',str(len(plans))).replace('PLAN_DATA','\n'.join(
            f"plans[{i}]=336'h{p[::-1].hex()};" for i,p in enumerate(plans)))
        t=t.replace('reg tracking=0;','')
        extra='reg tracking=0;\n'+extra
        t=t[:t.index('nes_native_arbiter165 #')]+extra+t[t.index('wire [21:0] swizzled'):]
        t=t.replace('recording=0;complete=1;', """recording=0;complete=1;
 $display("FILL clocks=%0d grants=%0d replies=%0d visible=%0d bytes=%0d batches=%0d first=%0d",elapsed,issued,returned,active_reads,delivered,batches,first_end);
 if(!returned || issued-returned>1)$fatal(1,"no service");""")
        if phase==2:t=t.replace('always #2.976 memclk=~memclk;','initial begin #2.9;forever #2.976 memclk=~memclk;end')
        return t+'\n'+(board/'nes_tile205.sv').read_text()+'\n'+(board/'nes_source_tile192.sv').read_text()
    key='zrev50'
    buttons=pad('zrev',60*SAVE)
    run(key,OUT=root,CARTS=CARTS,GAMES={key:GAMES['zrev']},rom=lambda _:rom('zrev'),seed=scene,
        exrom=True,buttons=buttons,pins_only=root!=OUT,adapt=adapt)
    compare_pins(root)
    if root==OUT:replay()

if __name__=='__main__':
    import sys
    for mode in sys.argv[1:]:
        if mode=='replay':replay()
        elif mode in ('prior','prior2','slim','slim2'):trial(mode.startswith('prior'),2 if mode.endswith('2') else 1)
        else:raise ValueError(mode)
