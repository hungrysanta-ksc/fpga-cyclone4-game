"""Execute the release menu/run/STOP path, with physical devices and play emulated."""
import json
import struct
from pathlib import Path
from check_nes_pair1054 import Machine, WORK, drive, UC_HOOK_CODE, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_PC, UC_ARM_REG_LR
from check_ff3_sd1043 import crc8

def run(board, root=WORK, retry_delays=None, menu_timeout=False, raw=None, image=None, reject_crc=False, expected_prg_bytes=None, slot_replies=(), *, fcg_v1=False, wrong_fcg_id=None, installed=None, m4_v1=False, wrong_m4_id=None, mx_v1=False, wrong_mx_id=None, mt_v1=False, wrong_mt_id=None, wrong_band_id=None, wrong_taito_id=None, wrong_vrc_id=None, wrong_latch_id=None, wrong_fme_id=None, wrong_ms_id=None, wrong_md_id=None, wrong_mu_id=None, wrong_sh_id=None, wrong_axu_id=None, wrong_cdu_id=None, wrong_mw_id=None, wrong_direct_id=None, session=None, filename=b"test.nes", trace_spi=None):
    mn4=image=='/sd2snes/nes-mn4.bi3'
    unified=image=='/sd2snes/nes-m4u.bi3' or (mn4 and board!=0xa7)
    mh=unified or image=='/sd2snes/nes-m4h.bi3'
    bnd=image=='/sd2snes/nes-bnd.bi3'
    band=image=='/sd2snes/nes-b159u.bi3' or (bnd and board==0xa9)
    taito=image=='/sd2snes/nes-t48u.bi3'
    large_vrc=image=='/sd2snes/nes-v4l.bi3'
    mw=image=='/sd2snes/nes-m5w.bi3'
    if wrong_mw_id:assert mw
    v47=image=='/sd2snes/nes-v47.bi3'
    v4r=v47 or image=='/sd2snes/nes-v4r.bi3'
    v2u=image=='/sd2snes/nes-v2u.bi3'
    vrc=v2u or v4r or large_vrc or image=='/sd2snes/nes-v4u.bi3'
    extended_latch=image=='/sd2snes/nes-au.bi3'
    latch=extended_latch or image=='/sd2snes/nes-au256.bi3'
    cs1=image=='/sd2snes/nes-cs1.bi3'
    s1=(cs1 and board in (0x94,0xae)) or image=='/sd2snes/nes-s1u.bi3'
    m36=image=='/sd2snes/nes-m36.bi3'
    mcu=m36 or image=='/sd2snes/nes-mcu.bi3'
    eq=image=='/sd2snes/nes-m4eq.bi3' or (mcu and board in (0x96,0x89))
    tv=image=='/sd2snes/nes-m4vt.bi3'
    if wrong_latch_id:assert latch or s1 or tv or eq
    ms=image=='/sd2snes/nes-ms.bi3'
    sxu=image=='/sd2snes/nes-sxu.bi3'
    md=image=='/sd2snes/nes-mdu.bi3'
    mxr=image=='/sd2snes/nes-mxr.bi3'
    mc=image=='/sd2snes/nes-mc3.bi3' or (mcu and board in (0x7c,0x8b))
    x5u=image=='/sd2snes/nes-x5u.bi3'
    mz=image=='/sd2snes/nes-m5r.bi3' or (x5u and board in (0x9c,0xb7))
    mu=image=='/sd2snes/nes-m5u.bi3'
    sh=image=='/sd2snes/nes-sh2u.bi3'
    axd=image=='/sd2snes/nes-axd.bi3'
    axu=image=='/sd2snes/nes-axu.bi3'
    cdx=(cs1 and not s1) or image=='/sd2snes/nes-cdx.bi3'
    cdu=cdx or image=='/sd2snes/nes-cdu.bi3'
    if wrong_cdu_id:assert cdu
    if wrong_axu_id:assert axu or axd
    if wrong_sh_id:assert sh
    if wrong_mu_id:assert mu or mz or mc or x5u or m36
    if wrong_md_id:assert md
    if wrong_ms_id:assert ms or sxu
    fme=image=='/sd2snes/nes-f7u.bi3'
    if wrong_fme_id:assert fme
    if wrong_vrc_id:assert vrc
    assert sum((m4_v1,fcg_v1,mx_v1,mt_v1,mh,band,taito,vrc,mw,latch,s1,tv,fme,ms,eq,sxu,md,mu,mz,mc,mxr,sh,axu,axd,cdu))<=1
    if wrong_taito_id:assert taito
    if wrong_band_id:assert band
    if wrong_mt_id:assert mt_v1 or mh or mn4
    if wrong_mx_id:assert mx_v1 or mxr
    if wrong_m4_id:assert m4_v1
    b16=image=='/sd2snes/nes-b16u.bi3' or (bnd and not band)
    if wrong_fcg_id:assert fcg_v1 or b16
    wrong_id=wrong_direct_id or wrong_fcg_id or wrong_m4_id or wrong_mx_id or wrong_mt_id or wrong_band_id or wrong_taito_id or wrong_vrc_id or wrong_latch_id or wrong_fme_id or wrong_ms_id or wrong_md_id or wrong_mu_id or wrong_sh_id or wrong_axu_id or wrong_cdu_id or wrong_mw_id
    if wrong_id:
        assert wrong_id in ('initial','bound')
    if raw is None:
        raw=next((Path.home()/'Downloads/test').glob('Hoshi no Kirby*.nes' if board==0x7c else 'Final Fantasy III*rel.DWYN*.nes')).read_bytes()
    prg=raw[4]*16384 if expected_prg_bytes is None else expected_prg_bytes
    if image is None:image='/sd2snes/nes-chr'+('rom' if board==0x7c else 'ram')+'.bi3'
    m=session if session is not None else Machine(root/'release/link/src',drive(raw))
    u=m.u
    if session is None or not getattr(m,'ports_ready',False):
        u.mem_map(0xe000e000,4096)
        u.mem_map(0x40013000,4096)
        u.mem_write(0x40013008,struct.pack('<I',2))
        u.mem_write(m.sym['gpio_owned'],b'\0')
        m.ports_ready=True
    path=0x0807fc00
    u.mem_write(path,b'0:/'+filename+b'\0')
    assert m.call('nes_menu_select_rom',path)==1
    total=len(raw)-16
    flags=count=0
    configs=[]
    sequence=[]
    pages=[]
    revised='nes_menu_blank1054' in m.sym
    messages=[]
    menu_commands=[]
    events=[]
    probes=0

    def device(u,pc,size,name):
        nonlocal flags,count,probes
        a,b,c=(u.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2))
        result=1
        if name=='snes_set_snes_cmd':
            menu_commands.append(a)
        elif name=='snes_get_mcu_cmd':
            if menu_timeout:
                tick=struct.unpack('<I',u.mem_read(m.sym['ticks'],4))[0]
                u.mem_write(m.sym['ticks'],struct.pack('<I',tick+20))
                result=0
            else:
                result={0x55:0x0b,0x77:0x80}[menu_commands[-1]]
        elif name=='delay_ms':
            events.append(('delay',a))
        elif name=='snes_reset':
            events.append(('reset',a))
        elif name=='snes_bootprint_center':
            u.mem_write(m.sym['snes_boot_configured'],struct.pack('<I',1))
            fmt=bytes(u.mem_read(b,32)).split(b'\0')[0].decode()
            messages.append((a,fmt,c))
            if fmt=='Starting NES':events.append(('starting',0))
        elif name=='retail_write_page1054':
            assert c==512 and b not in pages
            off=len(pages)*512
            block=raw[16+off:16+off+512]
            if off>=prg:
                block=bytes(block[j//16*16+(j&1)*8+(j%16)//2] for j in range(512))
            assert bytes(u.mem_read(a,512))==block
            assert b==(off if off<prg else 0x200000+off-prg)
            pages.append(b)
        elif name=='slow_begin':u.mem_write(m.sym['gpio_owned'],b'\1')
        elif name=='slow_end':u.mem_write(m.sym['gpio_owned'],b'\0')
        elif name=='nes_diag_fpga_pgm':
            configs.append(bytes(u.mem_read(a,80)).split(b'\0')[0].decode())
            if installed is not None:
                result=int(configs[-1].split('/')[-1] in installed)
        elif name=='fpga_test':result=0xa5
        elif name=='nes_restore_boot_battery' and slot_replies:
            # Storage is verified separately with the real FatFS entry point.
            assert u.mem_read(m.sym['ff3_next_slot'],1)[0]==int(sequence.count(0x63)>1)
            u.mem_write(m.sym['ff3_next_slot'],b'\0')
        elif name.startswith('native_session165'):
            u.mem_write(m.sym['nes_run136'],struct.pack('<II',20,40))
            if sequence.count(0x64)<len(slot_replies):
                u.mem_write(m.sym['ff3_next_slot'],b'\1')
        elif name=='nes_game149_transfer':
            tx=bytes(u.mem_read(b,8))
            if trace_spi is not None:trace_spi.append(tx)
            op=tx[0];rx=bytearray(8)
            if 0x60<=op<=0x65:
                assert tx[4]^tx[5]==255 and crc8(tx[:6])==tx[6] and tx[7]==0xa5
                address=int.from_bytes(tx[1:4],'big')
                if op!=0x65:sequence.append(op)
                if op==0x60:
                    short=(board,prg) in ((0x90,0x80000),(0x92,0x20000))
                    begin=67 if board==0xbb else 7 if short else 3
                    if image=='/sd2snes/nes-jh.bi3':
                        assert prg==131072 and total==262144
                        begin={0xc2:67,0xc3:71}[board]
                    if image=='/sd2snes/nes-v4c.bi3':
                        assert (board,total,prg)==(0xc9,1048576,524288)
                        begin=67
                    if sh:
                        assert board==0x8e and prg==524288 and total in (655360,786432)
                        begin=71 if total==655360 else 67
                    if m36 and board==0x99:
                        assert prg==262144 and total==524288
                        begin=91
                    if mc:
                        assert (board,total,prg) in ((0x7c,786432,524288),(0x8b,393216,262144))
                        begin=(71 if board==0x8b else 67) + (16 if mcu else 0)
                    if mz:
                        assert (board,total,prg) in ((0x9c,393216,262144),(0xb7,1048576,524288)) or (x5u and (board,total,prg)==(0x9c,262144,131072))
                        begin=79 if total==262144 else 71 if board==0x9c else 67
                    if mu:
                        assert total==prg and (board,total) in ((0x84,1048576),(0xb5,524288))
                        begin=71 if board==0xb5 else 67
                    if md:
                        assert total==393216 and prg==262144 and board in (0x7e,0x7f)
                        begin=71 if board==0x7f else 67
                    if sxu:
                        assert total==prg==524288 and board in (0x86,0x80)
                        begin=71 if board==0x86 else 67
                    if ms:
                        assert total==prg and (board,prg) in ((0x85,262144),(0x8f,524288))
                        begin=71 if board==0x85 else 67
                    if fme:
                        assert prg==131072 and (board,total) in ((0xa6,262144),(0x93,393216))
                        begin=71 if board==0xa6 else 67
                    if mw:
                        assert total==prg==1048576 and board in (0xb8,0xb9)
                        begin=71 if board==0xb8 else 67
                    if v4r:
                        assert total==2*prg==(262144 if board in (0xb1,0xb3) else 524288)
                        begin=83 if v47 and board==0xb4 else {0xa2:67,0xb2:71,0xb3:75,0xb1:79}[board]
                    elif v2u:
                        assert (board,total) in ((0x83,393216),(0xa1,262144))
                        begin=67 if board==0x83 else 71
                    elif large_vrc:
                        assert board in (0xb2,0xa2) and prg==262144 and total==524288
                        begin=71 if board==0xb2 else 67
                    elif vrc:
                        assert board in (0xb1,0xb3) and prg==131072 and total==262144
                        begin=71 if board==0xb1 else 67
                    if band:
                        assert board==0xa9 and total in (0x60000,0x80000)
                        begin=(71 if total==0x60000 else 67)+(16 if bnd else 0)
                    if mh:
                        assert (board,total) in ((0x97,393216),(0x98,524288),(0x9e,524288)) or (mn4 and board==0x9e and total==262144 and prg==131072)
                        assert unified or board==0x9e or not raw[6]&1
                        begin={0x97:75,0x98:67,0x9e:79 if total==262144 else 71}[board]
                        if unified and board!=0x9e and raw[6]&1:begin+=16
                    if mt_v1:
                        assert total==524288 and (board==0x9e or (board==0x98 and not raw[6]&1))
                        begin=71 if board==0x9e else 67
                    if mxr:
                        begin={(0x88,786432):75,(0x9f,786432):67,
                               (0xa0,655360):71,(0x9f,524288):83}[board,total]
                        if board==0x88 and raw[6]&1:begin+=16
                    if mx_v1:
                        assert (board,total) in ((0x9f,786432),(0xa0,655360))
                        begin=71 if board==0xa0 else 67
                    if m4_v1:
                        assert raw[6]&1 and (board,total) in ((0x97,393216),(0x98,524288))
                        begin=71 if board==0x97 else 67
                    if b16:
                        assert (board,total) in ((0xaa,524288),(0xab,524288),(0xac,262144))
                        begin={0xaa:75,0xab:67,0xac:71}[board]
                    if fcg_v1:
                        assert (board,total) in ((0xab,524288),(0xac,262144))
                        begin=67 if board==0xab else 71
                    if board==0xa8:
                        import zlib as _crc
                        begin=7 if _crc.crc32(raw) in (0xe97c51a4,0xb04ece9e) else 3|((raw[6]&1)<<3)|(4 if raw[7]>>4==3 else 0)
                        if taito:
                            assert prg==131072 and total in (0x40000,0x60000)
                            begin|=80 if total==0x40000 else 64
                    if board==0xa7:
                        import zlib as _crc
                        begin=3 | (4 if prg==16384 else 0) | (8 if raw[6]&1 or _crc.crc32(raw)==0xbdf55be5 else 0)
                    if eq:
                        assert prg*2==total and (board,total) in ((0x96,0x40000),(0x89,0x20000),(0x89,0x40000))
                        begin=75 if board==0x96 else 71 if total==0x20000 else 67
                    if tv:
                        assert board==0x89 and prg*2==total and total in (0x20000,0x40000)
                        begin=71 if total==0x20000 else 67
                    if s1:begin=71 if board==0xae else 67
                    if (extended_latch or axd) and board==0xad:
                        assert total==0x80000 and raw[8]>>4==2
                        begin=83
                    if board in (0x9d,0xb0) and 'nes_ux_config' in m.sym:
                        begin=3 if (raw[7]&12)==8 and raw[8]>>4==2 else 11
                        if latch or axd:begin|=68 if board==0xb0 else 64
                    if board==0xa4 and 'nes_ux_config' in m.sym:
                        sub=raw[8]>>4 if (raw[7]&12)==8 else 0
                        direct=sub==1 or (not sub and prg==262144)
                        begin=3 | ((raw[6]&1)<<2) | (direct<<3) | (((prg.bit_length()-16)^2)<<4)
                    if cdx and board==0x9b:
                        assert total==163840 and prg==32768
                        begin=0x4b
                    if cdu and board==0xaf:
                        assert total in (163840,262144) and prg==131072
                        begin=0xd7 if total==163840 else 0x83
                    if axd and board==0x82:begin=0x83
                    if axu:
                        assert total==prg and board in (0x82,0xa4)
                        begin=0x83 if board==0x82 else begin|64
                    if board==0x81 and 'nes_cn_direct' in m.sym:
                        import zlib as _crc
                        vertical=bool(raw[6]&1 or _crc.crc32(raw) in (0x6118313f,0xd6aa21b6))
                        direct=(raw[7]&12)==8 and raw[8]>>4==1
                        begin=3 | (4 if prg==16384 else 0) | (8 if vertical else 0) | (16 if direct else 0) | (((total-prg)//8192-1)<<5)
                    assert tx[4]==begin and not count and address==0
                    count=total
                elif op==0x62:
                    assert count==address==total and not flags
                    flags=0x82
                elif op==0x63:
                    assert flags==0x82 and address==total
                    flags=0x86
                elif op==0x64:
                    index=sequence.count(0x64)-1
                    assert flags==0x86 and address==total and tx[4]==int(index<len(slot_replies))
                    if tx[4]:
                        reply=slot_replies[index]
                        assert reply==bytes([board,0x82,0])+count.to_bytes(3,'big')
                        flags=reply[1]
                    else:
                        flags=2
                else:assert op==0x65
                rx[1]=board if sequence else 0xec if image=='/sd2snes/nes-v4c.bi3' else 0xca if image=='/sd2snes/nes-jbk.bi3' else 0xe9 if image=='/sd2snes/nes-jh.bi3' else 0xe0 if mn4 else 0xdf if cs1 else 0xdc if x5u else 0xdb if bnd else 0xdd if m36 else 0xda if mcu else 0xd9 if v2u else 0xd8 if b16 else 0xd7 if mw else 0xde if v47 else 0xd6 if v4r else 0xd5 if mxr else 0xd4 if mc else 0xd3 if mz else 0xd2 if axd else 0xd1 if cdx else 0xd0 if cdu else 0xcf if axu else 0xce if sh else 0xcd if mu else 0xcc if md else 0xcb if sxu else 0xca if eq else 0xc9 if ms else 0xc8 if fme else 0xc7 if large_vrc else 0xc6 if tv else 0xc5 if s1 else 0xc4 if extended_latch else 0xc3 if latch else 0xc2 if vrc else 0xc1 if taito else 0xc0 if band else 0xbf if unified else 0xbe if mh else 0xbd if mt_v1 else 0xbc if mx_v1 else 0xbb if m4_v1 else 0xba if fcg_v1 else board
                if wrong_id=='initial' and not sequence:
                    rx[1]=(board^1) if wrong_direct_id else board
                if wrong_id=='bound' and sequence==[0x60]:
                    if wrong_direct_id:rx[1]=board^1
                    elif b16:rx[1]=0xaa if board!=0xaa else 0xab
                    elif eq:rx[1]=0x89 if board==0x96 else 0x96
                    elif tv:rx[1]=0x8a
                    elif s1:rx[1]=0xae if board==0x94 else 0x94
                    elif latch:rx[1]=0xb0 if board==0x9d else 0x9d
                    elif cdu:rx[1]=0x81 if board==0xaf else 0xaf
                    elif axu or axd:rx[1]=0xa4 if board==0x82 else 0x82
                    elif sh:rx[1]=board^1
                    elif mxr:rx[1]=0x88 if board!=0x88 else 0x9f
                    elif m36 and board==0x99:rx[1]=0x7c
                    elif mc:rx[1]=0x8b if board==0x7c else 0x7c
                    elif mz or x5u:rx[1]=0xb7 if board==0x9c else 0x9c
                    elif mu:rx[1]=0x84 if board==0xb5 else 0xb5
                    elif md:rx[1]=board^1
                    elif sxu:rx[1]=0x80 if board==0x86 else 0x86
                    elif ms:rx[1]=0x85 if board==0x8f else 0x8f
                    elif fme:rx[1]=0x93 if board==0xa6 else 0xa6
                    elif mw:rx[1]=board^1
                    elif v47 and board==0xb4:rx[1]=0xb2
                    elif v4r:rx[1]=board^0x10 if total==524288 else board^2
                    elif v2u:rx[1]=board^0x22
                    elif large_vrc:rx[1]=board^0x10
                    elif vrc:rx[1]=board^2
                    elif taito:rx[1]=0xa9
                    elif band:rx[1]=0xaa
                    elif mn4:rx[1]=0x98 if board==0xa7 else 0xa7
                    elif mh or mt_v1:
                        rx[1]={0x97:0x98,0x98:0x9e,0x9e:0x98}[board]
                    else:
                        rx[1]={0x97:0x98,0x98:0x97,0xab:0xac,0xac:0xab,0x9f:0xa0,0xa0:0x9f}[board]
                rx[2]=flags
                if retry_delays is not None and op==0x65 and not count:
                    probes+=1
                    if probes<=retry_delays:rx[1]=0
                rx[4:7]=count.to_bytes(3,'big')
            elif op==0x70:
                # The observer retains the last display count on both STOP forms.
                rx[1]=0xe5;rx[2]=1;rx[4:8]=(50 if flags in (2,0x82) and 0x64 in sequence else 0).to_bytes(4,'big')
            elif op==0x73:rx[1]=0xe6;rx[2]=6;rx[6]=1;rx[7]=3
            elif op==0x77:rx[1]=0xe5;rx[5:8]=bytes((1,96,3))
            elif op==0x76:rx[1]=0xe5;rx[7]=1
            else:raise AssertionError(hex(op))
            u.mem_write(c,bytes(rx))
        elif name=='sram_writeblock':pages.append(b)
        u.reg_write(UC_ARM_REG_R0,result)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    names=['snes_reset','nes_diag_sd_handoff113','nes_css_begin108','nes_css_end108',
           'nes_cf86_enter094','nes_cf86_arm094','nes_cf86_check094','nes_cf86_finish094',
           'nes_return_spi_ready','configured','slow_begin','slow_end','nes_diag_fpga_pgm',
           'fpga_test','nes_game149_transfer','snes_bootprint_center','sram_writeblock',
           'nes_diag_observe','nes_display_leave146','nes_restore_boot_battery',
           next(n for n in m.sym if n.startswith('native_session165'))]
    if revised:
        names.extend(['retail_write_page1054','snes_get_mcu_cmd','snes_set_snes_cmd','delay_ms'])
    device_hooks=[]
    for name in names:
        addr=m.sym[name]&~1
        device_hooks.append(u.hook_add(UC_HOOK_CODE,device,name,addr,addr))
    finished=m.call('nes_menu_diagnostic_run',path,instructions=500000000 if board in (0x90,0xbb,0xbc,0xbf,0xc1,0xc8,0xc9,0x87) else 150000000)
    if session is not None:
        for hook in device_hooks:u.hook_del(hook)
    if not revised and retry_delays:
        assert not finished and probes==1 and not sequence
        assert messages[-1][1:] == ('%u%%',100)
        assert configs==['/sd2snes/nes-chrram.bi3']
        return dict(base_restored=False,mutations=sequence,status_probes=probes)
    if wrong_id=='bound':
        # A BEGIN that may already have mutated the board invokes the
        # existing CF86 reset guard. Do not report this as a menu return.
        assert not finished and sequence==[0x60] and configs==[image]
        assert events[-1]==('reset',1) and not m.writes
        return dict(rejected_before_start=True,held_reset=True)
    assert finished
    if wrong_id or (installed is not None and image.split('/')[-1] not in installed):
        assert not sequence
        assert configs==[image,'/sd2snes/fpga_base.bi3'] and not m.writes
        assert m.call('nes_menu_diagnostic_prepared',1)==1
        m.call('nes_menu_diagnostic_released')
        assert not m.call('nes_menu_diagnostic_pending')
        return dict(rejected_before_start=True)
    if reject_crc:
        assert not sequence and not probes and ('starting',0) not in events
        assert configs==['/sd2snes/fpga_base.bi3']
        assert any(fmt=='ROM read failed' for _,fmt,_ in messages)
        assert m.call('nes_menu_diagnostic_prepared',1)==1
        m.call('nes_menu_diagnostic_released')
        assert not m.call('nes_menu_diagnostic_pending') and not m.writes
        return dict(rejected_before_start=True,base=configs[-1])
    if revised:
        assert menu_commands==([0x55] if menu_timeout else [0x55,0x77])
        if menu_timeout or retry_delays>=20:
            assert not sequence and configs[-1]=='/sd2snes/fpga_base.bi3'
            assert m.call('nes_menu_diagnostic_prepared',1)==1
            m.call('nes_menu_diagnostic_released')
            assert not m.call('nes_menu_diagnostic_pending') and not m.writes
            return dict(recovered=True,mutations=sequence,pages=len(pages),status_probes=probes)
        assert probes==retry_delays+1
        assert [c for _,fmt,c in messages if fmt=='%u%%']==list(range(5,100,5))
        assert messages[-2][1]=='100%%'
        pos=events.index(('starting',0))
        assert events[pos+1:pos+4]==[('delay',100),('reset',1),('delay',5)]
    assert sequence==[0x60,0x62]+[0x63,0x64]*(1+len(slot_replies)) and len(pages)==total//512,sequence
    assert configs==[image,'/sd2snes/fpga_base.bi3']
    assert m.call('nes_menu_diagnostic_prepared',1)==1
    m.call('nes_menu_diagnostic_released')
    assert m.call('nes_menu_diagnostic_pending')==0 and not m.writes
    return dict(commands=sequence,stage_blocks=len(pages),base=configs[-1],sd_writes=m.writes,menu_released=True)

if __name__=='__main__':
    r={k:run(n) for k,n in [('kirby',0x7c),('ff3',0x7d)]}
    (WORK/'release/return.json').write_text(json.dumps(r,indent=2))
    print(r)
