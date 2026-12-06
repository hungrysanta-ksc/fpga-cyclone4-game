from compare_cart120 import index,render
from play_cart1149 import *
SAMPLES={'gradius':[7,11,18,17]}
SAVE={k:v[-1] for k,v in SAMPLES.items()}

def wiring():
    """Compare the same writes with the two physical CHR decoders at each NMI."""
    import struct
    writes=iter(struct.iter_unpack('<HHB',(OUT/'gradius.ports').read_bytes()))
    event=next(writes)
    banks=[0,0]
    profiles={'VRC4b':[0]*8,'VRC4d':[0]*8}
    errors=dict.fromkeys(profiles,0)
    high=0
    frames=[]
    for record in (OUT/'gradius.states').read_text().split('FRAME ')[1:]:
        lines=record.splitlines()
        frame=int(lines[0])
        frames.append(frame)
        state=dict(line.split('=',1) for line in lines[1:])
        while event[0]<frame:
            _,a,v=event
            if a in (0x8000,0xa000):
                banks[(a>>13)&1]=v&31
            if 11<=a>>12<=14:
                for name,bit in (('VRC4b',0),('VRC4d',2)):
                    slot=2*((a>>12)-11)+((a>>bit)&1)
                    shift=4*((a>>(bit+1))&1)
                    regs=profiles[name]
                    regs[slot]=(regs[slot]&~(15<<shift))|((v&15)<<shift)
            event=next(writes,(1<<16,0,0))
        assert banks==[int(state[f'mapper.prgReg{j}']) for j in range(2)]
        high+=int(max(banks)>15)
        expected=[int(state[f'mapper.chrMemoryOffset{4*i}']) for i in range(8)]
        for name,regs in profiles.items():
            errors[name]+=int([(v&127)*1024 for v in regs]!=expected)
    assert frames==[60*i+j for i in range(1,121) for j in (0,1)]
    assert high and not errors['VRC4b'] and errors['VRC4d']
    captures={}
    for trial in ('prior','replay-1149','edge'):
        log=(OUT/(trial+'-gradius18-vsim.log')).read_text(errors='replace')
        assert 'Errors: 0,' in log
        row=next(l for l in log.splitlines() if 'CAPTURE pins=' in l)
        raw=[l.strip() for l in log.splitlines() if 'PATCH y=' in l]
        captures[trial]=dict(summary=row,patches=raw)
        if trial=='prior':assert 'valid=0 errors=0000000 patcherr=08' in row
        else:
            assert 'valid=1 errors=0000000 patcherr=00' in row
            assert any('PATCH y=197' in l for l in raw)
            assert any('PATCH y=214 mask=0e' in l for l in raw)==(trial=='edge')
    assert len(captures['edge']['patches'])==1+len(captures['replay-1149']['patches'])
    return dict(samples=len(frames),prg_upper_bit_samples=high,chr_bank_mismatches=errors,edge_tests=captures)

def picture(key,*,blank_chr=False):
    game=next(g for g in GAMES if key.startswith(g))
    pattern=rom(game).read_bytes()[16+(1<<CARTS[GAMES[game][0]][1]):]
    if blank_chr:pattern=bytes(len(pattern))
    return render(OUT,key,1149,OUT,CARTS,GAMES[game],pattern)
if __name__=='__main__':
    for key in sys.argv[1:]:
        print(key,str(picture(key))[:620],flush=True)
