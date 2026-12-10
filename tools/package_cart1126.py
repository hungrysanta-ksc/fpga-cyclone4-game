"""Compare the released plans to PPU samples and bind the NROM image to the ZIPs."""
import json,re,struct
from analyze_nes_hardware702 import fault
from decode_nes_game154 import decode
from pathlib import Path
from play_cart1125 import FRAME
from prepare_cart1126 import OUT,PRIOR,CARTS,ARGS,GAMES
from test_cart1126 import scene
from package_cart1104 import package
from package_cart1125 import render

def hardware(folder):
    stop=(folder/'nes-stop-debug1125.bin').read_bytes()
    assert len(stop)==328 and stop[22]==stop[32]==1 and stop[41]==2
    hi,lo=struct.unpack_from('<II',stop,12)
    ctx=fault(dict(fault_context_hi=f'{hi:08x}',fault_context_lo=f'{lo:08x}'))
    hi,lo=struct.unpack_from('<II',stop,24)
    ppu=decode(hi<<32|lo)
    assert ctx['pending_address']==(ctx['demand_address']&~8)==0x2017f2
    assert ctx['demand_address']==0x2017fa and not ctx['rom_response'] and ctx['busy']
    assert (ppu['line'],ppu['dot'],ppu['rendering'],ppu['sprite_fetch'])==(94,208,1,0)
    last=(folder/'nes-game-last-debug1125.txt').read_text().split()
    assert {'crc=bdf55be5','rom=2','frames=430','gen=430','stop=1','base=1','rx=0','video=0'}<=set(last)
    log=(folder/'nes-progress-debug1125.txt').read_text()
    events=re.findall(r'stage=(DISPLAY_NEXT|DISPLAY_STOPPED).*?elapsed_ms=(\d+)',log)
    assert [k for k,v in events]==['DISPLAY_NEXT','DISPLAY_STOPPED']*2 and 'stage=MENU_PREPARED' in log
    times=[int(v) for k,v in events]
    frame=(folder/'nes-frame-debug1125.bin').read_bytes()
    assert frame[:8]==struct.pack('<II',0x31364d44,1125) and not any(frame[24:])
    return dict(context=ctx,ppu=ppu,generation=430,frame_samples=0,
                display_intervals_ms=[times[1]-times[0],times[3]-times[2]])

def edges(hw):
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
                assert '# PASS distinct low=96 high=69' in log
                assert '# PASS no hold on blank or PPUDATA pipelines' in log
            else:
                assert r['fault']==2 and context==hw['context']['raw']
                assert r['grant']<r['sample']<r['arrival']
            rows.append(dict(phase=phase,**r))
    return rows

def verify():
    key='boko'
    for folder,n in ((OUT,FRAME),(OUT/'following',FRAME+1)):
        assert (folder/'boko.trace').read_bytes().startswith(f'{n} '.encode())
    # CHR ROM uses PSRAM. The auxiliary SRAM interface must be inactive.
    route=OUT/'config-nr0'
    top=(route/'inputs/fxpak_nes_screen137_top.sv').read_text()
    assert "assign RAM_ADDR=0;assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;" in top
    fit=(route/'fit.log').read_text(errors='replace')
    assert all(f'Pin RAM_DATA[{i}] has a permanently disabled output enable' in fit for i in range(8))
    assert len((route/'sram.tsv').read_text().splitlines())==1
    for suffix in ('','-nes2','-nes3','-nes4'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(r['crc32'],r['header_id']) for r in before]==[(r['crc32'],r['prior_id']) for r in after]
        assert all(r['result']=='loader_pass' for r in after if r['prior_id'])
        assert before and all(r['header_id']==r['prior_id'] for r in after)
    for mode,expected in [('debug',1),('release',0)]:
        blob=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(blob)<=212992 and b'debug1125' not in blob
        for log in ('progress','game-last','stop','frame'):
            assert blob.count(('nes-'+log+'-debug1126.').encode())==expected
    # Keep the independent output path byte-identical.
    for file in ('nes_sink_bridge165.sv','nes_sink_bus165.sv','nes_sink_spi165.sv','sink-program.hex'):
        assert (OUT/'nr0'/file).read_bytes()==(OUT.with_name('nes-cart1106')/'m4sc'/file).read_bytes()
    # Verify the rejected placements used identical logic and the new constraints
    # are the only changes since executing the RTL tests.
    rejected=OUT/'fit-nr0'
    for name in ('boko-pins.txt','boko-gameplay.bin'):
        assert (OUT/name).read_bytes()==(PRIOR/name).read_bytes()
    for prior_fit in (rejected,OUT/'address-nr0',OUT/'spi-nr0'):
        if not prior_fit.is_dir():continue
        for path in (route/'inputs').rglob('*'):
            if path.is_file():
                orig=(prior_fit/'inputs'/path.relative_to(route/'inputs')).read_bytes()
                if path.name=='board.sdc':
                    assert path.read_bytes().startswith(orig)
                    diff=path.read_bytes()[len(orig):].decode().strip().splitlines()
                    assert all(line.startswith('set_max_delay ') for line in diff)
                else:assert path.read_bytes()==orig
    hw=hardware(Path.home()/'Downloads')
    return dict(hardware1125=hw,field_capture_and_save_equal_1125=True,edge_replay=edges(hw),scope='Directed read replay, separate gameplay save and cold restore',
                boko=dict(mirroring='V',external_sram=False,**render(key,OUT=OUT,edition=1126)))

if __name__=='__main__':
    package(edition=1126,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'boko':f'Bokosuka Wars (J), field after Start, NMI {FRAME}'},replace_boards=True, register_pass='PASS NROM',fit_prefix='config-',
            collections=('test','nes2','nes3','nes4'),extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
