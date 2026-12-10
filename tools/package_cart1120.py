"""Require both reproductions and the gameplay round trip before delivery."""
import re
import struct
from prepare_cart1120 import ARGS, CARTS, GAMES, OUT, PRIOR, Path
from test_cart1120 import scene
from package_cart1104 import package
from package_cart1119 import render
from analyze_nes_hardware702 import fault
from decode_nes_game154 import decode

def hardware(folder):
    stop=(folder/'nes-stop-debug1119.bin').read_bytes()
    assert len(stop)==328 and stop[22]==stop[32]==1 and stop[41]==2
    hi,lo=struct.unpack_from('<II',stop,12)
    ctx=fault(dict(fault_context_hi=f'{hi:08x}',fault_context_lo=f'{lo:08x}'))
    hi,lo=struct.unpack_from('<II',stop,24)
    ppu=decode(hi<<32|lo)
    assert ctx['pending_address']==ctx['demand_address']==0x240a90 and not ctx['rom_response']
    assert (ppu['line'],ppu['dot'],ppu['rendering'],ppu['sprite_fetch'])==(152,102,1,0)
    last=(folder/'nes-game-last-debug1119.txt').read_text().split()
    assert {'crc=45bd517b','rom=2','frames=165','gen=165','stop=1','base=1'}<=set(last)
    stages=(folder/'nes-progress-debug1119.txt').read_text().split()
    assert 'stage=DISPLAY_STOPPED' in stages and 'stage=MENU_PREPARED' in stages
    frame=(folder/'nes-frame-debug1119.bin').read_bytes()
    assert frame[:8]==struct.pack('<II',0x31364d44,1105) and not any(frame[8:])
    return dict(context=ctx,ppu=ppu,generation=165,frame_samples=0)

def verify():
    hw=hardware(Path.home()/'Downloads')
    import json
    for suffix in ('','-nes2','-nes3'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(v['crc32'],v['header_id'],v['result']) for v in before]==[
            (v['crc32'],v['header_id'],v['result']) for v in after]
    rows=[]
    for fix in (0,1):
        for phase in (1,2):
            log=(OUT/f'edge-{fix}-vsim{phase}.log').read_text(errors='replace')
            assert '# PASS deadline replay' in log and '# Errors: 0,' in log
            line=next(s for s in log.splitlines() if s.startswith('# EDGE '))
            fields=dict(re.findall(r'(\w+)=\s*([0-9a-fx]+)',line))
            context=fields.pop('context')
            r={k:int(v) for k,v in fields.items()}
            assert r['fix']==fix and r['arrival']>r['grant']>=0
            if fix:
                assert r['fault']==0 and r['sample']>=r['arrival'] and 0<r['stalls']<=15
                assert rows[phase-1]['grant']==r['grant'] and rows[phase-1]['arrival']==r['arrival']
            else:
                assert r['fault']==2 and context==hw['context']['raw']
                assert r['grant']<r['sample']<r['arrival']
            rows.append(dict(phase=phase,**r))
    return dict(hardware1119=hw,edge_replay=rows,scope='Directed read boundary, not a continuous boot trace',
                **render(OUT=OUT,edition=1120))

if __name__=='__main__':
    package(edition=1120,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'deja':'First room after Start, NMI 2200'},replace_boards=True,
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"))
