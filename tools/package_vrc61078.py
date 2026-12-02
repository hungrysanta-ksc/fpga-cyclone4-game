"""Verify the two linked editions and extend the 1077 SD packages with VRC6a."""
import json
import re
import struct
import sys
import zipfile
import zlib
from prepare_vrc61078 import ROOT,OUT,PRIOR
from probe_vrc61078 import ROM
from package_mixed1068 import digest,programmer,timing
from package_exrom1072 import debug_crc
from check_ff3_sd1043 import Machine,fat16
from check_nes_pair1054 import drive
from check_cart_state1059 import state
from check_nes_retail_return1054 import run

def arm(mode, root=OUT, edition=1078):
    raw=ROM.read_bytes()
    assert zlib.crc32(raw)==0x871fd397
    src=root/mode/'link/src'
    m=Machine(src,drive(raw));addr=0x0807fc00
    m.u.mem_map(0xe000e000,4096)
    for delta,bits,expected in [(0,0x80,0x8d),(-1,0x80,0),(0,0xa0,0),(0,0x84,0)]:
        hdr=bytearray(raw[:16]);hdr[6]=bits
        m.u.mem_write(addr,bytes(hdr))
        assert m.call('nes_image_id',addr,len(raw)+delta)==expected
    m.u.mem_write(addr,b'0:/test.nes\0');assert m.call('nes_menu_select_rom',addr)==1
    assert bytes(m.u.mem_read(m.sym['nes_board_file'],24)).split(b'\0')[0]==b'/sd2snes/nes-vrc6.bi3'
    fw=(src/'obj-nes-100/firmware.stm').read_bytes()
    size,crc,inv=struct.unpack_from('<III',fw,8)
    assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and zlib.crc32(fw[512:])==crc==(inv^0xffffffff)
    for label in ('progress','game-last','frame','stop'):
        assert (f'nes-{label}-debug{edition}'.encode() in fw)==(mode=='debug')
    result=dict(flash=len(fw),sha256=digest(fw),state_bytes=state(0x8d,0x871fd397,393216,21264,root=root,mode=mode))
    if mode=='debug':
        assert debug_crc(raw,root,0x8d)==1
        result['verified_pages_256']=1536
    else:
        result['sd_launch']=run(0x8d,root,1,raw=raw,image='/sd2snes/nes-vrc6.bi3')
    (root/f'arm-{mode}.json').write_text(json.dumps(result,indent=2))

def verify_literal(mode):
    from binascii import crc_hqx
    raw=(OUT/'literal.bin').read_bytes()
    assert len(raw)==183 and raw[22]==79
    expected=raw[23:]
    assert crc_hqx(expected,65535)==int.from_bytes(raw[20:22],'big')
    machine=Machine(OUT/mode/'link/src',fat16())
    machine.u.mem_write(machine.sym['nes_board_id'],bytes([0x8d]))
    receiver,payload=0x20010000,0x20014000
    machine.u.mem_map(receiver,0x5000)
    for corrupt in (False,True):
        data=bytearray(raw)
        if corrupt:data[-1]^=1
        machine.call('nes_native165_reset',receiver)
        machine.u.mem_write(payload,bytes(data))
        accepted=machine.call('nes_native165_packet',receiver,0,payload,len(data))
        assert accepted==int(not corrupt)
        if not corrupt:assert bytes(machine.u.mem_read(receiver,len(expected)))==expected

def package():
    results={m:json.loads((OUT/f'arm-{m}.json').read_bytes()) for m in ('debug','release')}
    for file,marker in [('pins-vsim','PASS VRC6a'),('blocks-vsim','PASS 164'),('resume-24-vsim','PASS cartridge CPU resume'),('opening/resume-24-vsim','PASS opening capture trace')]:
        assert marker in (OUT/(file+'.log')).read_text(errors='replace')
    for mode in results:verify_literal(mode)
    routed=OUT/'fit-slot'
    fit=timing(routed);image,receipt=programmer(routed,OUT,1078)
    old=json.loads((ROOT/'analysis/nes-voyage1077.json').read_bytes())
    report=dict(edition=1078,crc32='871fd397',fit=fit,programmer=receipt,arm=results,archives={})
    pin_log=(OUT/'pins-vsim.log').read_text(errors='replace')
    pin_result=re.search(r'PASS VRC6a (\d+) writes (\d+) translated addresses',pin_log)
    title=(OUT/'opening/resume-24-vsim.log').read_text(errors='replace')
    fields=[int(v) for v,colors in re.findall(r'# TITLE\s+(\d+) valid=1 .*?colors=([0-9a-fA-F]+)',title)
            if int(colors,16).bit_count()>=2]
    assert len(fields)>=2
    report['simulation']=dict(register_writes=int(pin_result[1]),address_pins=int(pin_result[2]),
        visible_opening_fields=fields,block_shapes=164,linked_literal_bytes=160,
        corrupt_literal_rejected=True,checkpoint_words=2658,following_cpu_reads=64,audio_resume_samples=512)
    for mode,prior in old['archives'].items():
        src=PRIOR/prior['zip'];assert digest(src.read_bytes())==prior['sha256']
        with zipfile.ZipFile(src) as z:
            files={name:z.read('sd2snes/'+name) for name in prior['files']}
        assert {n:digest(v) for n,v in files.items()}==prior['files']
        assert 'nes-vrc6.bi3' not in files
        files['nes-vrc6.bi3']=image
        files['firmware.stm']=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert digest(files['firmware.stm'])==results[mode]['sha256']
        manifest=dict(edition=1078,profile=mode,files={n:digest(v) for n,v in files.items()})
        target=OUT/f'NES-1078-{mode.upper()}-SD-ROOT.zip';tmp=target.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            for n,v in files.items():z.writestr('sd2snes/'+n,v)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
            z.write(ROOT/'docs/nes-vrc61078.ko.md','README-KO.txt')
        with zipfile.ZipFile(tmp) as z:
            assert z.testzip() is None
            assert all(digest(z.read('sd2snes/'+n))==h for n,h in manifest['files'].items())
        tmp.replace(target)
        report['archives'][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),**manifest)
    (ROOT/'analysis/nes-vrc61078.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())

if __name__=='__main__':
    for mode in sys.argv[1:]:
        if mode=='zip':package()
        else:arm(mode)
