# SPDX-License-Identifier: MIT
"""Replay first-stage split scrolling and map capacity on the MN4 board.

Prepare Mesen and local board copies with reference, survey, prepare,
prepare2. In the licensed test_cart1425 wrapper run alien:947, alien:1200,
then alien-retry. The final Quartus input is tail02/mn4. Run image using
the resulting tail02/fit and verify with the linked arm04 firmware.
"""
from pathlib import Path
import shutil
import sys

from play_cart1424 import OUT as OLD, rom
from prepare_boards1311 import edit
import loader_cart1102 as spi
from test_cart1102 import run, seed
import probe_surom1085 as ref
from unittest.mock import patch
from play_cart1102 import capture as capture_rom
from compare_cart120 import render
from plan_cart1106 import fields
from collections import Counter, defaultdict
from array import array
from itertools import groupby
import json

OUT = OLD.parent/'nes-window1425/alien'
MN = OLD/'mn04/mn4'
TAIL = OUT/'tail01/mn4'
SELECTED = OUT/'tail02/mn4'
INPUT = ('start=frame>=90 and frame<560 and frame%109<5,'
         'a=frame>600 and frame%37<6,right=frame>=650 and frame%160<62,b=frame>650 and frame%13<4')


def reference():
    """Capture the stage with the same inputs, including the following picture."""
    folder=OUT/'tests/nes-functional'
    folder.mkdir(exist_ok=True, parents=True)
    lua=(spi.TESTS/'play1102.lua').read_text()
    lua=lua[:lua.index(' local dq=')]+' emu.setInput({'+INPUT+'},0)\n'+lua[lua.index('end,emu.eventType.inputPolled)'):]
    (folder/'play1102.lua').write_text(lua)
    with patch.object(ref,'ROOT',OUT):
        for n in (947,948,1200,1201):
            capture_rom('alien'+str(n),n,OUT=OUT,rom=lambda _:rom('alien'),disable_db=True)


def survey():
    """Survey physical high-plane fetch addresses, attributes and column-zero Y.

    In these frames the status bar sets fine X to zero and line 43 changes it again.
    A change on that line consumes one raw slot instead of a BG group.
    """
    folder=OUT/'tests/nes-functional'
    folder.mkdir(exist_ok=True, parents=True)
    with patch.object(ref,'ROOT',OUT):
        for prefix,action in (('', 'right=frame>=650 and frame%160<62'),
                              ('walk', 'right=frame>=650'), ('stand', 'right=false')):
            for script,name in (('fetches','attr'), ('chr','chr')):
                src=(Path(__file__).parent/f'alien_{script}_cart1425.lua').read_text()
                lua=src.replace('right=frame>=650 and frame%160<62', action)
                (folder/(script+'.lua')).write_text(lua)
                ref.run_script(prefix+name,rom('alien'),script,OUT,disable_db=True,FIRST=925,LAST=1500)
            print(prefix, measure(prefix))


def measure(prefix='', replay_maps=None):
    writes=defaultdict(list)
    for line in (OUT/(prefix+'chr.trace')).read_text().splitlines():
        f,y,x,k,v,*_=map(int,line.split())
        if 8<=y<232 and k==5:
            writes[f].append((y,v))
    data=array('I',(OUT/(prefix+'attr.trace')).read_bytes())
    assert sys.byteorder=='little' and len(data)==575*8233
    stats=Counter()
    overflow={}
    replay_diff={}
    for i in range(0,len(data),8233):
        frame=data[i:i+8233]
        assert frame[-3]==65534 and frame[-1]==8194
        f=frame[-2]
        assert f==925+i//8233 and [x[0] for x in writes[f]]==[33,33,43,43]
        assert writes[f][0][1]==0
        for k in reversed(range(9)):
            n=100+1024*(k-1) if k else 0
            index=n+4*k
            line=n//34 - 1
            dot=(n%34)*8+7 if n%34<32 else (n%34-32)*8+327
            assert list(frame[index:index+4])==[65535,n,line&65535,dot]
            del frame[index:index+4]
        prev=last=None
        groups=[]
        for y in range(8,232):
            j=y*34+32
            r=frame[j:j+33]
            fine=r[0]&7
            tags=[c>>3 for c in r]
            if replay_maps and f in replay_maps:
                maps,rows,_,_,raster,*_=replay_maps[f]
                if not (raster[y-8]>>49 & 1):
                    first=(rows[y-8]>>3)*33
                    columns=[x for x,v in enumerate(r)
                             if maps[first+x] != ((v>>3 & 8191) | ((v>>16)<<14))]
                    if columns:
                        replay_diff.setdefault(f, {})[y]=columns
            if y==43 and writes[f][2][1]&7:
                prev=None
                continue
            if tags!=prev or fine==0 or ((last+1)&7)!=fine:
                groups.append(y)
            prev=tags
            last=fine
        stats[len(groups)]+=1
        if len(groups)>32:
            assert groups[32:]==[226] and writes[f][2][1]&7==0
            overflow[f]=groups[32]
    runs=[[f for _,f in run] for _,run in groupby(enumerate(overflow), lambda z:z[1]-z[0])]
    return dict(groups=dict(stats), first_overflow_line=overflow, rtl_map_delta=replay_diff,
                longest_consecutive=max(runs,key=len,default=[]),
                overflow_histogram=dict(Counter(len(v) for v in runs)))


def prepare():
    shutil.copytree(MN, TAIL)
    # Keeping one more group would alias row 0. Use fully sampled pixels
    # instead. The scratch row is not committed until all 256 pixels exist.
    # More than seven raw rows still rejects a scene independently.
    edit(TAIL/'nes_native_compact181.sv',
         (' assign row_needs_patch=(row_bad || column!=33 || split_first_band) && !(empty_row && (small_bg || !row_bad));',''),
         (' wire accept=active && event_valid', ''' // A split map can need a 33rd group for only the last few rows.
 assign row_needs_patch=(row_bad || column!=33 || split_first_band || selected_group[5]) &&
                        !(empty_row && (small_bg || !row_bad));
 wire accept=active && event_valid'''))


def prepare2():
    """Keep a five-bit map index and separate capacity from index selection."""
    shutil.copytree(MN, SELECTED)
    edit(SELECTED/'nes_native_compact181.sv',
         (' assign row_needs_patch=(row_bad || column!=33 || split_first_band) && !(empty_row && (small_bg || !row_bad));',''),
         (" wire [5:0] selected_group=changed?group_count:group_count-6'd1;", """ // A new group after 32 would alias group zero. The completed
 // 256-pixel row can be used instead, subject to the independent
 // seven-slot limit. An unchanged row can still reuse group 31.
 wire map_full=changed && group_count[5];
 wire [4:0] selected_group=changed?group_count[4:0]:group_count[4:0]-5'd1;
 assign row_needs_patch=(row_bad || column!=33 || split_first_band || map_full) &&
                        !(empty_row && (small_bg || !row_bad));"""),
         ('empty_row || selected_group<32','empty_row || !map_full'),
         ('if(selected_group>=32)errors[3]<=1;', 'if(map_full)errors[3]<=1;'))


def capture(n):
    key = 'alien'+str(n)
    if not (OUT/'mn4').exists():
        shutil.copytree(MN, OUT/'mn4')
    if n == 1200:
        png=(OUT/(key+'.png')).read_bytes()
        assert (OUT/(key+'.trace')).read_bytes()==(OLD/'ref'/key/'state').read_bytes()[:-1024]+png
    state = seed(key, OUT=OUT)
    state[20] &= ~8
    def adapt(tb):
        # Preserve unknowns in each unused sprite field. A hex digit otherwise
        # discards the neighbouring BG attribute fields for some scanlines.
        return tb.replace('nes_probe core(', "nes_probe core(.nrom(1'b0),.m4_small(1'b1),.mt_small(1'b1),.vertical(1'b0),").replace(
            'nes_rom_early service(', "nes_rom_early service(.nrom(1'b0),.m4_small(1'b1),").replace(
            '%d %h %h %h %h','%d %b %h %h %h')
    run(key,OUT=OUT,GAMES={key:('mn4',0x9e8351af)},CARTS={'mn4':(0x9e,17,17,1)},
        seed=lambda _:state,rom=lambda _:rom('alien'),adapt=adapt,record_trace=True,buttons=0,pins_only=True)


def replay(key, board=MN, tag='base', guard=0):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
    tb=tb.replace('logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=tb.replace('dut(', "dut(.m4_small(1'b0),.vertical(1'b0),")
    if guard:
        # Add one or two distinct mid-row fine-X changes before the six
        # naturally overflowing rows. The eighth must not alias slot zero.
        tb=tb.replace('   ppu_ce=1;tick();', '''   if(scanline>=232-COUNT && dot==64)fine_x[0]=~fine_x[0];
   ppu_ce=1;tick();'''.replace('COUNT',str(guard)))
    tb=tb.replace(' task tick;',""" always @(posedge clk)
       if(dut.compact.commit_row && !dut.compact.row_patched && dut.compact.changed)
        $display("GROUP y=%0d group=%0d fine=%0d",dut.committed_row,dut.compact.group_count,dut.compact.row_fine);
 task tick;""")
    log=spi.run(f'replay-{tag}-'+key,board,'replay1106',tb,
        'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
        OUT=OUT,pins=OUT/(key+'-pins.txt'))
    print(*[line for line in log.splitlines() if 'CAPTURE pins' in line], flush=True)
    if guard:
        assert ('valid=1 errors=0000000 patcherr=00' if guard==7 else 'valid=0 errors=0000000 patcherr=08') in log
        assert 'raw=7' in log
    elif tag == 'base':
        replay(key, TAIL, 'tail')
    return log


def guards(board=TAIL, prefix=''):
    for n in (7,8):
        replay('alien947', board, prefix+'guard'+str(n), n)


def retry(board=SELECTED):
    """Re-run only the final RTL directly against previously recorded T65 pins."""
    for n in (947, 1200):
        replay('alien'+str(n), board, 'selected')
    guards(board, 'selected')


def check(n, trial='selected', firmware=OUT.parent/'arm04'):
    key='alien'+str(n)
    (OUT/'following').mkdir(exist_ok=True)
    shutil.copyfile(OUT/f'alien{n+1}.png',OUT/'following'/(key+'.png'))
    result=render(OUT,key,trial,firmware.resolve(),{'mn4':(0x9e,17,17,1)},
                  ('mn4',0x9e8351af),rom('alien').read_bytes()[16+131072:])
    print(key, trial, result, flush=True)
    return result


def verify():
    """Compare both linked planners with the T65 pixels and next Mesen frame."""
    actual={f:fields('alien'+str(f), OUT=OUT, edition='selected') for f in (947, 1200)}
    result = dict(mesen={key or 'mixed':measure(key,None if key else actual) for key in ('','stand','walk')})
    assert all(set(diff)<={44} for diff in result['mesen']['mixed']['rtl_map_delta'].values())
    control = check(1200, 'base')
    bad = check(947, 'base')
    assert bad['status']=='capture_rejected' and 'errors=0000800' in bad['capture']
    assert control['status'] in ('match', 'reference_diff')
    result['base'] = [bad, control]
    result['selected'] = []
    for n in (947, 1200):
        key='alien'+str(n)
        data=actual[n]
        after=check(n)
        assert after['status'] in ('match', 'reference_diff')
        assert set(after['differing_lines'])<={44}
        for plan in after['plans'].values():
            assert plan['reconstructed_pixels']==57344 and plan['reconstructed_mismatches']==0
        if n == 947:
            assert len(data[0])==32*33 and len(data[7])==6*256
            assert [i for i,w in enumerate(data[4]) if w>>49&1]==list(range(218,224))
        else:
            assert data==fields(key, OUT=OUT, edition='base')
        result['selected'].append(after)
    for k in (7, 8):
        log=(OUT/f'replay-selectedguard{k}-alien947-vsim.log').read_text(errors='replace')
        assert '# Errors: 0,' in log and '# PASS replay' in log
        capture=next(l for l in log.splitlines() if l.startswith('# CAPTURE '))
        assert ('valid=1 errors=0000000 patcherr=00' if k==7 else 'valid=0 errors=0000000 patcherr=08') in capture
        assert 'raw=7' in capture
        result[f'guard{k}']=capture
    result['seven_rows']=check(947,'selectedguard7')
    assert result['seven_rows']['status'] in ('match','reference_diff')
    result['transitions']=transitions()
    (OUT/'evidence.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def image(board=SELECTED):
    """Verify all FIT inputs, STA, tied-off external SRAM and actual FatFS decoder."""
    import image_cart1413 as fitted
    check_sram=fitted.check_sram
    trial=board.parent.name
    with patch.multiple(fitted, OUT=OUT, TRIALS={'mn4':trial},
                        check_sram=lambda key,fit,result:check_sram('v26',fit,result)):
        return fitted.image('mn4', trial, (OUT.parent/'arm04').resolve())


def transitions(trial='selected'):
    """Alternating captures stress one-to-six raw line changes on both VRAM banks."""
    from movie_cart1425 import consume
    keys = ['alien'+str(f) for f in (1200,947,947,1200,1200,947)]
    folder = OUT/'transitions'/trial
    result = consume(OUT, trial, keys, SELECTED, 0x9e, folder)
    (folder/'verified.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__ == '__main__':
    for item in sys.argv[1:]:
        if item in ('prepare','prepare2','reference','survey','guards','retry','verify','image','transitions'):
            globals()[item]()
            continue
        if item.startswith('check:'):
            _,stamp,trial=item.split(':')
            check(int(stamp),trial)
            continue
        key = 'alien' + item
        if not (OUT/(key+'-pins.txt')).exists():
            capture(int(item))
        replay(key)
