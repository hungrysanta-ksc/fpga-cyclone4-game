# SPDX-License-Identifier: MIT
"""Check the DDS slot 1b payload on MXR and linked ARM firmware.

Use the FLOAT wrapper with megami1456.ps1 for the NES/PPU pass,
megami1456fields.ps1 for the capture pass and, after "display 1455",
megami1456e9.ps1 for SPI decoding. Run "summary" separately to verify the recorded results.
"""
from check_cart_state1059 import state
from play_cart1413 import OUT as BASE
from nes_library1458 import rom, save
from check_surom1085 import Machine,fat16,classify
from pathlib import Path
from zlib import crc32
from struct import unpack
import json,shutil,sys
OUT=BASE.parent/'nes-window1456'/'megami'
OUT.mkdir(parents=True,exist_ok=True)
raw=rom(0xe2091500).read_bytes()
file=save(0xe2091500,1,2).read_bytes()
slot=file[36:]
assert unpack('<4s8I',file[:36])==(b'NESS',1,crc32(raw),len(raw)-16,1,len(slot),2,crc32(slot),crc32(file[:32]))
def test(edition):
    b=OUT.parents[1]/f'nes-window{edition}/candidate'
    for m in ['debug','release']:
        assert classify(Machine(b/m/'link/src',fat16()),raw[:16],len(raw))==0x9f
        assert state(0x9f,crc32(raw),len(raw)-16,len(slot),root=b,mode=m,has_battery=False,header_battery=False,check_lengths=True,gameplay=slot)==slot
        print('PASS',edition,m,'round trip',len(slot))
def rtl():
    from test_boards1348 import config
    from test_cart1102 import run
    board=BASE/'mxr05/mxr'
    shutil.copytree(board,OUT/'mx195u',dirs_exist_ok=True)
    def adapt(tb):
        tb=config(tb,'195')
        tb=tb.replace('nes_probe core(',"nes_probe core(.mx_v(1'b0),")
        tb=tb.replace('reader(',"reader(.mx_short(1'b1),")
        tb=tb.replace('ca<262144','ca<524288')
        tb=tb.replace('if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','if($isunknown(resume_fetch[0]))$fatal(1,"unknown fetch");')
        tb=tb.replace('reg tracking=0;',"""integer cnt1456=0;
 integer out1456;
 initial out1456=$fopen("writes.txt","w");
 reg tracking=0;
 always @(posedge clk) if(tracking && pw && pa[21:12]==10'h200)
   $fdisplay(out1456,"%d %h %h %h",cnt1456,core.scanline,pa[11:0],pd);""")
        tb=tb.replace('recording=0;complete=1;$fclose(pins_fd);',"""recording=0; delayed_ce=0;cnt1456=cnt1456+1;
       $display("FRAME %0d",cnt1456);$fflush();
       if(cnt1456==3)begin complete=1;$fclose(pins_fd);$fclose(out1456);end""")
        tb=tb.replace('delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
        (OUT/'tb.sv').write_text(tb)
        return tb.replace('repeat(5200000)','repeat(9000000)')
    run('dds',OUT=OUT,GAMES={'dds':('mx195u',0)},CARTS={'mx195u':(0x9f,18,18,1)},
        seed=lambda _:slot,rom=lambda _:rom(0xe2091500),adapt=adapt,record_trace=True,
        pins_only=True,buttons=0,extra_output='writes.txt')

def capture():
    from unittest.mock import patch
    import test_cart1117 as mixed
    lines=(OUT/'dds-pins.txt').read_bytes().splitlines(keepends=True)
    ends=[i+1 for i,l in enumerate(lines) if int(l.split()[2],16)==234]
    assert len(ends)==3 and ends[-1]==len(lines),ends
    for j,(a,b) in enumerate(zip([0]+ends,ends)):
        key=f'dds{j}'
        (OUT/(key+'-pins.txt')).write_bytes(b''.join(lines[a:b]))
        with patch.object(mixed,'OUT',OUT),patch.object(mixed,'GAMES',{key:('mx195u',0)}):
            mixed.display(key)
def planner(edition):
    import plan_cart1106 as plan
    result=[]
    for j in range(3):
        key=f'dds{j}'
        parts=plan.fields(key,OUT=OUT,edition=1117)
        print(key,'lengths',list(map(len,parts)))
        for mode in ['debug','release']:
            report=plan.execute(OUT.parents[1]/f'nes-window{edition}/candidate',mode,key,parts,CARTS={'mx195u':(0x9f,)},GAMES={key:('mx195u',)})
            assert report['valid'] and not report['error'] and report['plans']
            if mode=='debug':result.append(report)
            else:assert result[-1]==report
            print(key,mode,report)
    return result
def display(edition):
    import replay_fps1432 as cpu
    from collections import Counter
    b=OUT.parents[1]/f'nes-window{edition}/candidate'
    frames=[]
    pattern=bytearray(raw[16+262144:])
    pattern[:4096]=slot[784:4880]
    for j in range(3):
        key=f'dds{j}'
        parts=cpu.fields(key,OUT=OUT,edition=1117)
        pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,(OUT/f'{key}-pins.txt').read_bytes().splitlines())
                     if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        for f,y,at,value in map(bytes.split,(OUT/'dds-writes.txt').read_bytes().splitlines()):
            if int(f)==j:
                assert int(y,16)>232
                pattern[int(at,16)]=int(value,16)
        frames.append((parts,bytes(pattern),pixels))
    for mode in ['debug','release']:
        runner=cpu.Trial(b,mode,cpu.layout(b,mode))
        report=cpu.play(runner,0x9f,frames,mark_unchanged=False)
        print(edition,mode,report)
        uploads=[q for q in runner.trace if q[0]==233]
        pages=Counter(t//256 for q in uploads for (_,tags) in cpu.video.decode([q]).values() for t in tags)
        assert max(pages)<64 and len(pattern)==262144
        report.update(e9=len(uploads),max_batch=max(q[3] for q in uploads),descriptors=sum(q[3] for q in uploads),
                      chr_page_reads=pages,pixels=sum(len(f[2]) for f in frames),
                      ea=runner.calls.count(0xea),retired=runner.peer.retired)
        for i,q in enumerate(uploads):
            (OUT/f'e9-{edition}-{mode}-{i}.bin').write_bytes(q)
            assert q==(OUT/f'e9-1455-debug-{i}.bin').read_bytes()
        if mode=='debug':baseline=report
        else:assert report==baseline
    return baseline
def e9(edition):
    """Drive both physical SPI framing and the NES-clock plan batch decoder."""
    from loader_cart1102 import run
    from path1455_e9 import crc8
    from binascii import crc_hqx
    tb=Path(__file__).with_name('path1455_e9.sv').read_text()
    tb=tb.replace('wire [15:0] gen;',"""wire [15:0] gen;
  reg [15:0] generation;
  integer target,total_decoded=0;
  wire ended;""").replace('16\'d3591','generation').replace('.end_ready(1\'b1)',".end_valid(ended),.end_ready(1'b1)")
    tb=tb.replace('reg [7:0] emitted[0:255];','reg [7:0] emitted[0:2047];')
    a=tb.index('    else if(plan_valid)begin')
    b=tb.index('  task automatic restart;',a)
    tb=tb[:a]+"""    else if(plan_valid||ended)begin
      decoded=decoded+1;
      total_decoded=total_decoded+1;
      if(gen!==generation)$fatal(1,"generation mismatch");
      case(total_decoded)
        // RECORDS
        default:$fatal(1,"unknown descriptor");
      endcase
    end
  end
"""+tb[b:]
    tb=tb.replace('decoded!==(accept?(at/7)+count:0)','decoded!==target')
    tb=tb.replace('1454 E9 parser, first-fault E8, 16-plan bound, CRC guard, split 15+6 and 16+5, reset','DDS E9 receipts and descriptors')
    vectors=[];records=[]
    prev=0
    for i in range(len(list(OUT.glob(f'e9-{edition}-debug-*.bin')))):
        packet=(OUT/f'e9-{edition}-debug-{i}.bin').read_bytes()
        assert packet==(OUT/f'e9-{edition}-release-{i}.bin').read_bytes()
        assert 1<=packet[3]<=16 and packet[0]==233 and len(packet)==int.from_bytes(packet[1:3],'little')+8
        data=packet[4:-4]
        assert crc_hqx(data,65535)==int.from_bytes(packet[-4:-2],'big') and crc8(packet[:-2])==packet[-2] and packet[-1]==165
        generation=int.from_bytes(data[1:3],'little')
        if generation!=prev:
            assert generation==prev+1
            vectors.append(f'    generation={generation};restart();')
            prev=generation;count=0;total=0
        count+=1
        total+=packet[3]
        for k in range(packet[3]):
            kind=data[0]-128
            assert kind in (0,1,2,3) and int.from_bytes(data[1:3],'little')==generation
            slotnum=int.from_bytes(data[3:5],'little') if kind<2 else 0
            tag=int.from_bytes(data[5:7],'little') if kind<2 else 0
            mask=data[7] if kind==1 else 255 if kind==0 else 0
            data=data[(7,8,3,3)[kind]:]
            records.append(f'        {len(records)+1}:if(kind!=={kind}||slot!=={slotnum}||tag!=={tag}||mask!=={mask})$fatal(1,"bad decoded record %0d",total_decoded);')
        assert not data
        e8=bytes([0,0xd7,4,1,0,count])+bytes(13)
        e8+=bytes([crc8(e8[1:])])
        vectors.append(f"    target={total};check_upload({len(packet)}, {len(packet)*8}'h{packet.hex()}, 160'h{e8.hex()}, 1, {packet[3]}, {count});")
    assert prev==3
    tb=tb.replace('// RECORDS','\n'.join(records)).replace('// VECTORS','\n'.join(vectors))
    (OUT/'dds-e9.sv').write_text(tb)
    result=run('ddse9',OUT/'mx195u','path1455_e9',tb,
                   'nes_domain_reset124 nes_native_mailbox206 nes_e9_scan914 nes_plan_batch206 nes_plan_spi200',OUT=OUT)
    assert '# PASS DDS' in result
    print('PASS',edition,len(records),'descriptors')
def summary():
    restored=(OUT/'dds-vsim.log').read_text(errors='replace')
    assert '# PASS pin capture' in restored and restored.count('# FRAME ')==3
    first=restored.split('# SCENE first instruction=')[1].split()[0]
    for i in range(3):
        assert '# PASS replay normal=224 blank=0 raw=0 clip=0 valid=1' in (OUT/f'replay-1117-dds{i}-vsim.log').read_text(errors='replace')
    parsed=(OUT/'ddse9-vsim.log').read_text(errors='replace')
    assert '# PASS DDS E9 receipts and descriptors' in parsed
    result=dict(rom_crc32=f'{crc32(raw):08x}',slot_bytes=len(slot),prg_bytes=262144,chr_bytes=262144,
                first_cpu_fetch=first,rtl_frames=3,normal_rows=[224]*3,
                e9_decoder='MXR RTL SPI and dual-bank batch, ready tile sink, reset between generations',
                scope='Slot payload via FAT roundtrip. Separate PPU, capture and ARM delayed receipt model. No physical SNES timing or boot synchronization.')
    for edition in (1455,1456):
        test(edition)
        plans=planner(edition)
        wire=display(edition)
        assert parsed.count('# E9 count=')==wire['e9']
        result[edition]=dict(roundtrip=['debug','release'],planner=plans,wire=wire)
    assert result[1455]==result[1456]
    (OUT/'summary.json').write_text(json.dumps(result,indent=2))
    print('PASS DDS payload, PPU replay, ARM planning, E9, pixels and delayed receipts')

if __name__=='__main__':
    if sys.argv[1]=='rtl':rtl()
    elif sys.argv[1]=='capture':capture()
    elif sys.argv[1]=='planner':planner(sys.argv[2])
    elif sys.argv[1]=='display':display(sys.argv[2])
    elif sys.argv[1]=='e9':e9(sys.argv[2])
    elif sys.argv[1]=='summary':summary()
    else:test(sys.argv[1])
