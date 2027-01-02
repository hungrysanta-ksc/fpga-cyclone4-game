"""Linked ARM checks with a virtual FAT and an independently modelled board."""
import hashlib
import json
import struct
import sys
from zlib import crc32
from check_boards1311 import selectors
from check_surom1085 import Machine, drive, classify, run, debug_crc
from prepare_boards1312 import OUT, BASE
from test_boards1312 import CARTS, GAMES, rom
from play_cart1144 import GAMES as FCG, rom as fcg_rom, CARTS as BAND

IMAGE='/sd2snes/nes-m4v.bi3'


def select(root,mode,raw,board,expected):
    m=Machine(root/mode/'link/src',drive(raw))
    m.u.mem_map(0xe000e000,4096)
    ptr=m.sym['file_lfn']
    m.u.mem_write(ptr,b'0:/test.nes\0')
    fn,=[k for k in m.sym if k.startswith('nes_menu_select_rom')]
    assert m.call(fn,ptr)==1
    assert bytes(m.u.mem_read(m.sym['nes_board_file'],32)).split(b'\0')[0]==expected.encode()
    for k,v in [('nes_board_id',board),('nes_nr_vertical',raw[6]&1),('nes_cart_battery',raw[6]&2)]:
        assert m.u.mem_read(m.sym[k],1)[0]==v,(k,v)
    assert classify(m,raw[:16],len(raw))==board
    for delta in (-1,1):
        assert not classify(m,raw[:16],len(raw)+delta)


def debug_first_data(root,raw,board,expected,trace_spi=None):
    """Execute the linked menu, file checks and BEGIN through the first data byte."""
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_PC,UC_ARM_REG_LR
    from check_ff3_sd1043 import crc8
    m=Machine(root/'debug/link/src',drive(raw))
    u=m.u
    u.mem_map(0xe000e000,4096)
    u.mem_map(0x21000000,0x2000)
    u.mem_map(0x20010000,0x1000)
    ptr=m.sym['file_lfn']
    u.mem_write(ptr,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom.constprop.0',ptr)==1
    u.mem_write(m.sym['__stack'],struct.pack('<III',0x21001000,0x21001001,0x21001002))
    mx=board in (0x9f,0xa0)
    if expected=='/sd2snes/nes-jh.bi3':
        assert len(raw)==0x40010 and raw[4:6]==bytes([8,16])
        family,begin=0xe9,{0xc2:66,0xc3:70}[board]
    elif expected in ('/sd2snes/nes-v73.bi3','/sd2snes/nes-tb.bi3'):
        assert len(raw)==0x20010 and board in (0x8a,0xc4)
        family,begin=board,2
    elif expected=='/sd2snes/nes-v4c.bi3':
        assert board==0xc9 and len(raw)==0x100010
        family,begin=0xec,66
    elif board==0xc8:
        family,begin=0xca,2
    elif board in (0xba,0xbb,0xbc,0xbd,0xbe,0xbf,0xc0,0xc1,0xc5,0xc6,0xc7):
        family,begin=board,(66 if board==0xbb else 2)
    elif expected=='/sd2snes/nes-mn4.bi3':
        family=0xe0
        if board==0xa7:
            begin=2 | (4 if raw[4]==1 else 0) | (8 if raw[6]&1 or crc32(raw)==0xbdf55be5 else 0)
        else:
            begin={0x97:74,0x98:66,0x9e:78 if len(raw)==0x40010 else 70}[board]
            if board!=0x9e and raw[6]&1:begin+=16
    elif expected=='/sd2snes/nes-x5u.bi3':
        family=0xdc
        begin={(0x90,0x200010):2,(0x90,0x180010):6,(0x9c,0x40010):78,(0x9c,0x60010):70,(0xb7,0x100010):66}[board,len(raw)]
    elif expected=='/sd2snes/nes-bnd.bi3':
        family=0xdb
        begin={(0xa9,0x60010):86,(0xa9,0x80010):82,(0xaa,0x80010):74,
               (0xab,0x80010):66,(0xac,0x40010):70}[board,len(raw)]
    elif expected in ('/sd2snes/nes-mcu.bi3','/sd2snes/nes-m36.bi3'):
        family=0xdd if expected.endswith('m36.bi3') else 0xda
        begin={(0x99,0x80010):90,(0x7c,0xc0010):82,(0x8b,0x60010):86,(0x89,0x20010):70,
               (0x89,0x40010):66,(0x96,0x40010):74}[board,len(raw)]
    elif expected=='/sd2snes/nes-v2u.bi3':
        family,begin=0xd9,{0x83:66,0xa1:70}[board]
    elif expected=='/sd2snes/nes-b16u.bi3':
        family,begin=0xd8,{0xaa:74,0xab:66,0xac:70}[board]
    elif expected=='/sd2snes/nes-m4eq.bi3':
        assert (board,len(raw)) in ((0x96,0x40010),(0x89,0x20010),(0x89,0x40010))
        family,begin=0xca,74 if board==0x96 else 70 if len(raw)==0x20010 else 66
    elif expected=='/sd2snes/nes-m4vt.bi3':
        assert board==0x89 and len(raw) in (0x20010,0x40010)
        family,begin=0xc6,70 if len(raw)==0x20010 else 66
    elif expected=='/sd2snes/nes-s1u.bi3' or (expected=='/sd2snes/nes-cs1.bi3' and board in (0x94,0xae)):
        assert board in (0x94,0xae) and len(raw)==(0x28010 if board==0xae else 0x40010)
        family,begin=0xc5,70 if board==0xae else 66
    elif expected=='/sd2snes/nes-au.bi3' or (expected=='/sd2snes/nes-axd.bi3' and board in (0x9d,0xb0,0xad)):
        assert board in (0x9d,0xb0,0xad) and len(raw)==(0x80010 if board==0xad else 0x40010)
        conflict=(raw[7]&12)==8 and raw[8]>>4==2
        family,begin=0xc4,{0xb0:70,0x9d:66,0xad:82}[board] | (0 if conflict else 8)
        if expected.endswith('-axd.bi3'):family=0xd2
    elif expected=='/sd2snes/nes-au256.bi3':
        assert board in (0x9d,0xb0) and len(raw)==0x40010
        conflict=(raw[7]&12)==8 and raw[8]>>4==2
        family,begin=0xc3,66 | (4 if board==0xb0 else 0) | (0 if conflict else 8)
    elif expected in ('/sd2snes/nes-cdu.bi3','/sd2snes/nes-cdx.bi3','/sd2snes/nes-cs1.bi3'):
        family=0xd0 if expected.endswith('-cdu.bi3') else 0xd1
        assert board in (0x81,0xaf) or (family==0xd1 and board==0x9b)
        direct=(raw[7]&12)==8 and raw[8]>>4==1
        vertical=bool(raw[6]&1 or crc32(raw) in (0x6118313f,0xd6aa21b6))
        begin=74 if board==0x9b else 214 if board==0xaf and len(raw)==0x28010 else 130 if board==0xaf else 2 | ((raw[4]==1)<<2) | (vertical<<3) | (direct<<4) | ((raw[5]-1)<<5)
    elif expected in ('/sd2snes/nes-axu.bi3','/sd2snes/nes-axd.bi3'):
        assert board in (0xa4,0x82)
        sub=raw[8]>>4 if (raw[7]&12)==8 else 0
        direct=sub==1 or (not sub and raw[4]==16)
        family=0xcf
        begin=130 if board==0x82 else 66 | ((raw[6]&1)<<2) | (direct<<3) | ({2:2,4:3,8:0,16:1}[raw[4]]<<4)
        if expected.endswith('-axd.bi3'):
            family=0xd2
            begin&=~64
    elif expected=='/sd2snes/nes-sh2u.bi3':
        assert board==0x8e and len(raw) in (0xa0010,0xc0010)
        family,begin=0xce,70 if len(raw)==0xa0010 else 66
    elif expected=='/sd2snes/nes-mxr.bi3':
        family=0xd5
        begin={(0x88,0xc0010):74,(0x9f,0xc0010):66,(0xa0,0xa0010):70,
               (0x9f,0x80010):82}[board,len(raw)]
        if board==0x88 and raw[6]&1:begin+=16
    elif expected=='/sd2snes/nes-mc3.bi3':
        assert (board,len(raw)) in ((0x7c,0xc0010),(0x8b,0x60010))
        family,begin=0xd4,70 if board==0x8b else 66
    elif expected=='/sd2snes/nes-m5r.bi3':
        assert (board,len(raw)) in ((0x9c,0x60010),(0xb7,0x100010))
        family,begin=0xd3,70 if board==0x9c else 66
    elif expected=='/sd2snes/nes-m5u.bi3':
        assert (board,len(raw)) in ((0xb5,0x80010),(0x84,0x100010))
        family,begin=0xcd,70 if board==0xb5 else 66
    elif expected=='/sd2snes/nes-mdu.bi3':
        assert board in (0x7e,0x7f) and len(raw)==0x60010
        family,begin=0xcc,70 if board==0x7f else 66
    elif expected=='/sd2snes/nes-sxu.bi3':
        assert board in (0x86,0x80) and len(raw)==0x80010
        family,begin=0xcb,70 if board==0x86 else 66
    elif expected=='/sd2snes/nes-ms.bi3':
        assert (board,len(raw)) in ((0x85,0x40010),(0x8f,0x80010))
        family,begin=0xc9,70 if board==0x85 else 66
    elif expected=='/sd2snes/nes-f7u.bi3':
        assert (board,len(raw)) in ((0xa6,0x40010),(0x93,0x60010))
        family,begin=0xc8,70 if board==0xa6 else 66
    elif expected=='/sd2snes/nes-m5d.bi3':
        assert board==0xb6
        family,begin=board,2
    elif expected=='/sd2snes/nes-m5w.bi3':
        assert len(raw)==0x100010 and board in (0xb8,0xb9)
        family,begin=0xd7,70 if board==0xb8 else 66
    elif expected=='/sd2snes/nes-v47.bi3':
        assert len(raw)==(0x40010 if board in (0xb1,0xb3) else 0x80010)
        family,begin=0xde,{0xa2:66,0xb2:70,0xb3:74,0xb1:78,0xb4:82}[board]
    elif expected=='/sd2snes/nes-v4r.bi3':
        assert len(raw)==(0x40010 if board in (0xb1,0xb3) else 0x80010)
        family,begin=0xd6,{0xa2:66,0xb2:70,0xb3:74,0xb1:78}[board]
    elif expected=='/sd2snes/nes-v4l.bi3':
        assert board in (0xb2,0xa2) and len(raw)==0x80010
        family,begin=0xc7,70 if board==0xb2 else 66
    elif expected=='/sd2snes/nes-v4u.bi3':
        assert board in (0xb1,0xb3) and len(raw)==0x40010
        family,begin=0xc2,70 if board==0xb1 else 66
    elif expected=='/sd2snes/nes-t48u.bi3':
        assert board==0xa8 and len(raw) in (0x40010,0x60010)
        cfg=4 if crc32(raw) in (0xe97c51a4,0xb04ece9e) else ((raw[6]&1)<<3)|(4 if raw[7]>>4==3 else 0)
        family,begin=0xc1,(82 if len(raw)==0x40010 else 66)|cfg
    elif expected=='/sd2snes/nes-b159u.bi3':
        assert board==0xa9 and len(raw) in (0x60010,0x80010)
        family,begin=0xc0,70 if len(raw)==0x60010 else 66
    elif expected=='/sd2snes/nes-m4u.bi3':
        family,begin=0xbf,{0x97:74,0x98:66,0x9e:70}[board]
        if board!=0x9e and raw[6]&1:begin+=16
    elif expected=='/sd2snes/nes-m4h.bi3':
        family,begin=0xbe,{0x97:74,0x98:66,0x9e:70}[board]
    elif expected=='/sd2snes/nes-m4t.bi3':
        family,begin=0xbd,{0x98:66,0x9e:70}[board]
    else:
        family=0xbc if mx else 0xbb if raw[6]&1 else board
        begin={0x9f:66,0xa0:70}[board] if mx else {0x97:70,0x98:66}[board] if raw[6]&1 else 2
    if expected=='/sd2snes/nes-cs1.bi3':
        assert board in (0x81,0xaf,0x9b,0x94,0xae)
        family=0xdf
    commands=[]
    class DataSeen(Exception):
        pass
    def device(cpu,pc,size,fn):
        a,b,c=(cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2))
        if fn=='nes_diag_fpga_pgm':
            assert bytes(cpu.mem_read(a,len(expected)+1))==expected.encode()+b'\0'
        if fn=='nes_rom_spi_transfer':
            tx=bytes(cpu.mem_read(b,8))
            if trace_spi is not None:trace_spi.append(tx)
            op=tx[0]
            assert op==(0x65,0x70,0x60,0x65,0x61)[len(commands)]
            commands.append(op)
            rx=bytearray(8)
            if op==0x70:
                rx[1:3]=bytes([0xe5,1])
            else:
                assert tx[4]^tx[5]==255 and crc8(tx[:6])==tx[6] and tx[7]==0xa5
                if op==0x65:
                    rx[1]=family if len(commands)==1 else board
                    rx[2]=int(len(commands)==4)
                if op==0x60:
                    assert tx[4]==begin
                if op==0x61:
                    assert tx[1:4]==bytes(3) and tx[4]==raw[16]
                    raise DataSeen
            cpu.mem_write(c,bytes(rx))
        cpu.reg_write(UC_ARM_REG_R0,int(fn!='nes_menu_base_only116'))
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    for fn in ('nes_diag_progress','nes_diag_fpga_pgm','configured','nes_return_spi_ready',
               'nes_cf86_arm094','slow_begin','nes_checkpoint112','nes_menu_base_only116','nes_rom_spi_transfer'):
        pc=m.sym[fn]&~1
        u.hook_add(UC_HOOK_CODE,device,fn,pc,pc)
    try:
        m.call('prepare_rom893.constprop.0',m.sym['selected_rom'],m.sym['nes_board_file'],0,
               0x21000000,instructions=500000000 if board==0x90 else 220000000)
    except DataSeen:
        return commands
    raise AssertionError(commands)


def check(root,edition=1312):
    results={}
    for mode in ('debug','release'):
        fw=(root/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug'+str(edition)).encode() in fw)==(mode=='debug')
        results[mode]=dict(flash=len(fw),sha256=hashlib.sha256(fw).hexdigest(),
                           **selectors(root,mode,BASE))
        print(mode,len(fw),results[mode]['local_header_cases'],flush=True)
    assert results['debug']['ids']==results['release']['ids']
    for key,(name,crc) in GAMES.items():
        raw=rom(key).read_bytes()
        assert crc32(raw)==crc
        board=CARTS[name][0]
        horiz='/sd2snes/nes-'+name[:3]+'c.bi3'
        mt=edition==1319 and board==0x98
        if edition>=1320:horiz='/sd2snes/nes-m4h.bi3'
        if edition==1322:horiz=IMAGE
        if mt:horiz='/sd2snes/nes-m4t.bi3'
        horizontal=raw[:6]+bytes([raw[6]&~1])+bytes(9)+raw[16:]
        for mode in ('debug','release'):
            select(BASE,mode,raw,board,'/sd2snes/nes-'+name+'.bi3')
            select(root,mode,raw,board,IMAGE)
            select(root,mode,horizontal,board,horiz)
            for fmt in (0,8):
                for battery in (0,2):
                    for vertical in (0,1):
                        h=raw[:6]+bytes((64|battery|vertical,fmt,0,0,
                                       (112 if battery else 7) if fmt else 0))+bytes(5)
                        select(root,mode,h+raw[16:],board,IMAGE if vertical else horiz)
        assert run(board,root,1,raw=horizontal,image=horiz,mt_v1=mt)['menu_released']
        assert debug_crc(raw,root,board)==1
        opts=dict(raw=raw,image=IMAGE,m4_v1=edition!=1322)
        result=run(board,root,1,**opts,slot_replies=[bytes([board,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
        for stage in ('initial','bound'):
            fault='wrong_mt_id' if edition==1322 else 'wrong_m4_id'
            result[stage]=run(board,root,1,**opts,**{fault:stage})
        assert result['bound']['held_reset'] and result['initial']['rejected_before_start']
        result['debug_first_data']=debug_first_data(root,raw,board,IMAGE)
        result['debug_horizontal']=debug_first_data(root,horizontal,board,horiz)
        results[key]=result
        print('PASS',key,flush=True)
    for key,(name,_) in FCG.items():
        assert run(BAND[name][0],root,1,raw=fcg_rom(key).read_bytes(),
                   image='/sd2snes/nes-f16.bi3',fcg_v1=True)['menu_released']
    results.update(horizontal_pairs=2,fcg_controls=2,synthetic_per_link=24)
    (root/'checks.json').write_text(json.dumps(results,indent=2))
    print('PASS ARM routes, header edges, BEGIN identities, retained STOP and menu')


if __name__=='__main__':
    check(OUT/sys.argv[1])
