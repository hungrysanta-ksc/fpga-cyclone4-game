# SPDX-License-Identifier: MIT
"""Reproduce the MMC1 title scroll, Start menu and first stage against CS1.

Use capture, survey and board before fitting primary/cs1 (export PSRAM, SRAM
and keep the inputs). Run sim, primary logo and gameplay via the FLOAT wrapper.
The image and report subcommands take the selected ARM root as their argument.
"""
from functools import partial
from pathlib import Path
from unittest.mock import patch
from zlib import crc32
import json,shutil,struct,sys
from prepare_boards1364 import OUT as BOARD,REPO
from play_cart1102 import capture
from test_cart1102 import run,seed
from test_cart1115 import display
from test_cart1137 import display as primary_display
from prepare_cart1137 import primary_oam
from plan_cart1106 import fields
from package_cart1113 import compare_picture
from prepare_boards1311 import edit
from compare_cart120 import render
import probe_surom1085 as ref

OUT=BOARD.parent/'nes-window1424/bubble'
NEW=OUT/'primary'
OLD=BOARD/'trial03'
ROM=Path.home()/'Downloads/nes9/Bubble Bobble (U).nes'
CARTS={'cs1':(0xae,17,15,0)}
GAME=('cs1',0xd3a91b41)
SCENES={'logo':240,'menu':360,'stage':1200}
BUTTONS='start=frame>=320 and frame<720 and frame%110<5,a=frame>=720 and frame%40<4,right=frame>=1200 and frame%150<85'
PLAY='start=frame>=90 and frame<560 and frame%109<5,a=frame>600 and frame%37<6,right=frame>=650 and frame%160<62,b=frame>650 and frame%13<4'

def reference(key):
    frame,buttons=(1350,PLAY) if key=='bubble1350' else (SCENES[key],BUTTONS)
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text().replace('@SU@','true')
    lua=lua[:lua.index(' local dq=')]+' emu.setInput({'+buttons+'},0)\n'+lua[lua.index('end,emu.eventType.inputPolled)'):]
    for offset,d in enumerate((OUT,OUT/'following')):
        f=d/'tests/nes-functional/play1102.lua'
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text(lua)
        ref.ROOT=d
        capture(key,frame+offset,OUT=d,rom=lambda _:ROM,disable_db=True)
        assert int((d/(key+'.trace')).read_bytes().split(b' ',1)[0])==frame+offset
    if key=='bubble1350':
        assert (OUT/(key+'.trace')).read_bytes().split(b'\x89PNG',1)[0]==(OUT.parent/'ref'/key/'state').read_bytes()[:-1024]

def scene(key,root=OUT):
    state=seed(key,OUT=root)
    reg=list(map(int,(root/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))[19:]
    ctrl,c0,c1,p=reg[:4]
    struct.pack_into('<QQ',state,33*8,ctrl|(c0<<5)|(c1<<10)|(p<<15)|(16<<20),0)
    state[20]&=~8
    return state

def board():
    dst=NEW/'cs1'
    shutil.copytree(OLD/'cs1',dst)
    primary_oam(dst)
    edit(dst/'board.qsf',('NUM_PARALLEL_PROCESSORS 4','NUM_PARALLEL_PROCESSORS 2'))

def image(arm):
    from package_boards1311 import image as program
    from package_boards1320 import paths,ports
    from package_boards1362 import inputs
    source=inputs(NEW/'cs1')
    base=inputs(OLD/'cs1')
    assert source==inputs(NEW/'fit/inputs') and source.keys()==base.keys()
    assert {p for p in source if source[p]!=base[p]}=={
        'board.qsf','rtl/ppu.sv','rtl/nes.v','nes_probe.sv','nes_live_joint.sv',
        'nes_native_capture201.sv','nes_native_frame201.sv','nes_native_planes165.sv',
        'nes_native_compact181.sv'}
    assert ports(NEW/'fit')==ports(OLD/'fit') and paths(NEW/'fit')==paths(OLD/'fit')
    assert (NEW/'cs1/sink-program.hex').read_bytes()==(OLD/'cs1/sink-program.hex').read_bytes()
    result=program(arm,NEW,tree='cs1',filename='nes-cs1.bi3')
    print(result)
    return result

def wire(tb,primary):
    if primary:
        # Preserve individual unknown bits in unused OBJ fields. A hex
        # digit would also erase neighbouring, valid attribute bits.
        tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
    return tb.replace('nes_probe core(',"nes_probe core(.cd_small(1'b1),.nr_config(5'd18),").replace(
            'nes_rom_early service(',"nes_rom_early service(.cd(1'b1),.wide_chr(1'b1),")

def gameplay():
    """Run from the shared play_cart1424 capture during the licensed batch."""
    from loader_cart1102 import checkpoint
    assert crc32(ROM.read_bytes())==GAME[1]
    key='bubble1350'
    data=(OUT.parent/'ref'/key/'state').read_bytes()
    meta=list(map(int,data.split(b'\n',1)[0].split()))
    assert meta[0]==1350 and meta[19:23]==[31,1,2,6]
    if not (OUT/'following'/(key+'.png')).exists():reference(key)
    assert (OUT/(key+'.trace')).read_bytes().split(b'\x89PNG',1)[0]==data[:-1024]
    (NEW/'following').mkdir(exist_ok=True)
    shutil.copyfile(OUT/'following'/(key+'.png'),NEW/'following'/(key+'.png'))
    (NEW/(key+'.trace')).write_bytes(data[:-1024]+b'\x89PNG')
    run(key,OUT=NEW,GAMES={key:GAME},CARTS=CARTS,seed=partial(scene,root=NEW),rom=lambda _:ROM,
        adapt=partial(wire,primary=True),record_trace=True,buttons=0)
    checkpoint(OUT=NEW,CARTS=CARTS,cart_name='cs1',scene=key)
    primary_display(key,OUT=NEW,GAMES={key:GAME},edition=1424)

def simulate(key,primary=False):
    target=NEW if primary else OUT
    if not (OUT/'cs1').exists():shutil.copytree(OLD/'cs1',OUT/'cs1')
    if primary:
        (target/'following').mkdir(exist_ok=True)
        shutil.copyfile(OUT/'following'/(key+'.png'),target/'following'/(key+'.png'))
    games={key:GAME}
    run(key,OUT=target,GAMES=games,CARTS=CARTS,seed=scene,rom=lambda _:ROM,
        adapt=partial(wire,primary=primary),record_trace=True,buttons=129 if key=='stage' else 0,pins_only=True)
    (primary_display if primary else display)(key,OUT=target,GAMES=games,edition=1424)

def owners(oam,primary):
    # The title, menu and first stage all use 8x16 sprites. Only the first
    # eight selected per row are fetched. CHR ROM includes transparent rows.
    # Follow each fragment in evaluation order, including vertical flip.
    last={}
    objects=[]
    for y in range(8,232):
        rank=0
        for index,(top,tile,attr,x) in enumerate(struct.iter_unpack('4B',oam)):
            if not top<y<=top+16:continue
            offset=y-top-1
            fine=15-offset if attr&128 else offset
            owner=index if primary else rank
            identity=(owner,(tile&254)+(fine>>3),tile&1,attr&0xe3,x,y-8-(offset&7))
            if owner not in last or objects[last[owner]][0]!=identity:
                last[owner]=len(objects)
                objects.append([identity,0])
            objects[last[owner]][1]|=1<<(fine&7)
            rank+=1
            if rank==8:break
    return objects

def survey():
    """Check fragment demand on an uninterrupted Mesen title input trace."""
    lua="""local out=assert(io.open(@OUT@,"wb"))
local f,ctrl,mask=0,0,0
emu.addMemoryCallback(function(a,v)
 if a&7==0 then ctrl=v elseif a&7==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 f=f+1
 out:write(string.pack('<I2BB',f,ctrl,mask))
 for i=0,255 do out:write(string.char(emu.read(i,emu.memType.nesSpriteRam))) end
 if f==320 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    folder=OUT/'tests/nes-functional'
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'owners.lua').write_text(lua)
    with patch.object(ref,'ROOT',OUT):
        data=ref.run_script('owners',ROM,'owners',OUT,disable_db=True)
    rows=[]
    for f,ctrl,mask,oam in struct.iter_unpack('<HBB256s',data):
        if mask&24!=24:continue
        assert ctrl&32
        rows.append([f,len(owners(oam,False)),len(owners(oam,True))])
    assert [241,len(expected('logo',False)),len(expected('logo',True))] in rows
    result=dict(first=rows[0][0],last=rows[-1][0],samples=len(rows),
                old_peak=max(x[1] for x in rows),primary_peak=max(x[2] for x in rows),
                old_over=sum(x[1]>128 for x in rows),primary_over=sum(x[2]>128 for x in rows))
    assert result['old_over'] and not result['primary_over']
    (OUT/'counts.json').write_text(json.dumps(dict(summary=result,frames=rows),indent=2))
    print(result)

def expected(key,primary):
    meta,b=(OUT/'following'/(key+'.trace')).read_bytes().split(b'\n',1)
    state=list(map(int,meta.split()))
    assert state[7]&32 and state[19]&16
    entries=owners(b[4096:4352],primary)
    result=[]
    for (owner,tile,bank,attr,x,y),mask in entries:
        tag=(state[20+bank]&7)*256+tile
        if primary:attr|=(owner&7)<<2
        result.append(tag|((y&511)<<13)|(x<<22)|(attr<<30)|(mask<<38)|((owner>>3 if primary else owner)<<46))
    return result

def ranked_pins(key):
    """Measure unconstrained fragment demand using the original CS1 taps."""
    fragments=[]
    last={}
    for row in (OUT/(key+'-pins.txt')).read_bytes().splitlines():
        sample=row.split()[1]
        v=int(sample,16)
        if v>>294&3!=3:continue       # valid high-plane sprite fetch
        line=(v>>317)&511
        dot=(v>>308)&511
        if not 7<=line<231:continue
        attr=(v>>283)&255
        rank=(dot-257)//8
        tile=(v>>241)&16383
        x=(v>>275)&255
        fine=(v>>237)&7
        top=line-7-(7-fine if attr&128 else fine)
        entry=tile|((top&511)<<13)|(x<<22)|(attr<<30)|(rank<<46)
        if rank not in last or fragments[last[rank]]&~(255<<38)!=entry:
            last[rank]=len(fragments)
            fragments.append(entry)
        fragments[last[rank]]|=1<<(fine+38)
    return fragments

def verify(key,arm,primary):
    target=NEW if primary else OUT
    result=render(target,key,1424,arm,CARTS,GAME,ROM.read_bytes()[16+131072:])
    n,diffs=compare_picture(target,key)
    assert n==57344 and not diffs,(key,len(diffs))
    entries=expected(key,primary)
    if not primary:assert ranked_pins(key)==entries
    result.update(reference_pixels=n,reference_diff=0,expected_fragments=len(entries))
    if key=='logo' and not primary:
        assert result['status']=='capture_rejected' and 'errors=0002000' in result['capture']
        assert len(entries)>128 and 'objects=128' in result['capture']
    else:
        assert result['status']=='match' and result['plans']['debug']==result['plans']['release']
        assert fields(key,OUT=target,edition=1424)[2]==entries
        assert all(p['reconstructed_pixels']==n and not p['reconstructed_mismatches']
                   for p in result['plans'].values())
    print(key,result,flush=True)
    return result

def acknowledge(arm):
    """Check queue consumption with the real sink and fixed-size tile data."""
    from picture_boards1364 import ack
    result={}
    for mode in ('debug','release'):
        folder=NEW/'cpu'/arm.parent.name/arm.name/mode
        result[mode]=ack(arm,NEW/'cs1',NEW,'logo',1424,folder,mode,CARTS['cs1'][0])
    assert result['debug']==result['release']
    return result

def report(arm):
    """Collect public evidence, leaving snapshots and ROM bytes in probes."""
    from package_boards1311 import passed,sha
    arm=Path(arm).resolve()
    assert crc32(ROM.read_bytes())==GAME[1]
    old={key:verify(key,BOARD.parent/'nes-window1423/lead',False) for key in SCENES}
    new={key:verify(key,arm,True) for key in ('logo','bubble1350')}
    slot=(NEW/'bubble1350-gameplay.bin').read_bytes()
    assert len(slot)==2658*8
    return dict(rom_crc32=f'{GAME[1]:08x}',old=old,new=new,
                reference_frames=dict(logo=241,menu=361,stage=1201,bubble1350=1351),
                modeled_pre_start=json.loads((OUT/'counts.json').read_bytes())['summary'],
                title_ack_fixed_tiles=acknowledge(arm),save_state_sha256=sha(slot),
                gameplay=passed(NEW,'bubble1350','SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                spi=passed(NEW,'checkpoint','cart SPI 2658 words'))

if __name__=='__main__':
    assert crc32(ROM.read_bytes())==GAME[1]
    task=sys.argv[1]
    if task=='board':
        board()
    elif task=='image':
        image(Path(sys.argv[2]).resolve())
    elif task=='report':
        (NEW/'report.json').write_text(json.dumps(report(sys.argv[2]),indent=2)+'\n')
    elif task=='gameplay':
        gameplay()
    elif task=='survey':
        survey()
    elif task in ('verify','verify-primary'):
        arm=Path(sys.argv[2]).resolve()
        primary=task=='verify-primary'
        report={key:verify(key,arm,primary) for key in sys.argv[3:] or (['logo'] if primary else SCENES)}
        ((NEW if primary else OUT)/(arm.parent.name+'-'+arm.name+'.json')).write_text(json.dumps(report,indent=2))
    else:
        for key in sys.argv[2:] or SCENES:
            {'capture':reference,'sim':simulate,'primary':partial(simulate,primary=True)}[task](key)
