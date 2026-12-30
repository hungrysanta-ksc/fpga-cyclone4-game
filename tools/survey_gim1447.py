# SPDX-License-Identifier: MIT
"""Replay the Gimmick stage with light movement and inspect per-line OAM contention."""
from pathlib import Path
import json,struct
from collections import Counter
import probe_surom1085 as ref
from test_cart1446 import slot
from prepare_cart1446 import rom,OUT as PREVIOUS
ROOT=PREVIOUS.parent/'nes-window1447/gimwork'

def restore():
    script=Path(__file__).with_name('survey_slot_cart1426.lua').read_text()
    script=script[:script.index(' local regs=')]+"""
 local function bank(n,v) put(0x8000,n);put(0xa000,v) end
 for i=0,7 do bank(i,bits(33,8*i,255)) end
 for i=9,11 do bank(i,bits(34,5*(i-9),31)) end
 bank(8,bits(34,15,255));bank(12,bits(34,27,3))
 bank(14,bits(34,29,255));bank(15,bits(34,37,255))
 bank(13,bits(34,45,1)*128+bits(34,46,1))
 put(0x8000,bits(34,23,15))
"""+script[script.index(' put(0x4017'):]
    script=script[:script.index(" s['mapper.irqCounter']")]+" -- Snapshot at PHA.\n"+script[script.index(' local pc='):]
    return script.replace('local pc=bits(1,0,65535)-2','local pc=bits(1,0,65535)-1')

def run():
    ref.ROOT=ROOT
    d=ROOT/'tests/nes-functional';d.mkdir(exist_ok=True,parents=True)
    assert (slot('gim','b')[1][40] & 8)  # Restored PPUCTRL selects 8x16 sprites.
    code='local out=assert(io.open(@OUT@,"wb"))\n'+restore()+"""
local frame=0
emu.addEventCallback(function()
 if not restored then return end
 local phase=frame%80
 emu.setInput({right=phase>=20 and phase<26,left=phase>=56 and phase<62},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 local pic=emu.takeScreenshot()
 out:write(string.pack("<I4",#pic),pic)
 for i=0,255 do out:write(string.char(emu.read(i,m.nesSpriteRam))) end
 if frame==240 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'gim.lua').write_text(code)
    data=ref.run_script('stage',rom('gim'),'gim',ROOT,disable_db=True,HEX=slot('gim','b')[1].hex())
    assert not data.startswith(b'FAIL'),data[:90]
    return data


def capture(data):
    # At end of frame the fetched OAM is one frame ahead of the screenshot.
    # The first screenshot still shows pre-resume video.
    pos=0
    rows={34:[],50:[]}
    for i in range(240):
        n,=struct.unpack_from('<I',data,pos)
        image=data[pos+4:pos+4+n]
        pos+=4+n
        oam=data[pos:pos+256]
        pos+=256
        if i in [1,2]:
            (ROOT/f'pic{i}.png').write_bytes(image)
        for y in rows:
            band=[x for top,t,a,x in struct.iter_unpack('BBBB',oam) if top<y<=top+16]
            rows[y].append(band)
    assert pos==len(data)
    result={}
    for y,sets in rows.items():
        assert min(map(len,sets))>8
        phase=[max(xs[:8])>230 for xs in sets]
        flips=sum(a!=b for a,b in zip(phase,phase[1:]))
        assert flips==len(sets)-1
        # Model stride, not a reconstruction of which fields the console chose.
        result[y]=dict(candidates=dict(Counter(map(len,sets))),selected=[sets[0][:8],sets[1][:8]],
                       phase_flips=flips,rightmost_frames=sum(phase),
                       stride_two_rightmost_frames=[sum(phase[i::2]) for i in range(2)])
    return result

def compare():
    from PIL import Image
    from replay_cart1446 import frame
    from collections import defaultdict
    # Compare the saved FPGA PPU signal to Mesen without assuming a particular
    # analog RGB palette. Reuse the first mapping for the following field.
    indices=frame('gimb')[2]
    def screen(i):
        with Image.open(ROOT/f'pic{i}.png') as img:
            assert img.size==(256,240)
            return list(struct.iter_unpack('BBB',img.convert('RGB').crop((0,8,256,232)).tobytes()))
    a,b=screen(1),screen(2)
    colors=defaultdict(set)
    for index,rgb in zip(indices,a,strict=True):colors[index].add(rgb)
    assert len(set(a))==len(colors)==12 and all(len(v)==1 for v in colors.values())
    diff=[(i%256,8+i//256) for i,(c,d) in enumerate(zip(a,b,strict=True)) if c!=d]
    assert diff and all(x>=144 and 30<=y<=64 for x,y in diff)
    return dict(first_mesen_pin_mismatches=0,total_pixels=len(a),second_changes=len(diff),
                second_outside_enemy=0)

def timing():
    from itertools import groupby
    root=Path.home()/'Downloads'
    text=(root/'nes-game-last-debug1446 (1).txt').read_text().split()
    assert 'crc=15f688b6' in text and 'err=0' in text
    raw=(root/'nes-frame-debug1446 (1).bin').read_bytes()
    sig,edition,n,last,clock,failed,partial,gen=struct.unpack_from('<8I',raw)
    assert (sig,edition,n,clock,failed,gen)==(0x3531425a,1446,491,1,0,491)
    assert not struct.unpack_from('<I',raw,1860*4)[0]
    gaps=[g*2048/84000 for g in struct.unpack_from(f'<{n}H',raw,3008)]
    assert abs(last*10-sum(gaps))<=10
    fields=[round(t/16.64) for t in gaps[1:]]
    return dict(final_acks=n,failed_transfers=failed,elapsed_ms=round(sum(gaps),3),
                average_fps=round(n*1000/sum(gaps),3),interval_fields_estimate=dict(Counter(fields)),
                longest_two_field_streak=max(len(list(g)) for k,g in groupby(fields) if k==2),
                source_frame_parity_logged=False)

if __name__=='__main__':
    result=dict(oam=capture(run()),mesen=compare(),hardware=timing())
    report=json.dumps(result,indent=2)
    print(report)
    (ROOT/'gim-check.json').write_text(report+'\n')
