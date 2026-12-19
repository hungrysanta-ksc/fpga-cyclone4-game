"""1311 ARM regression. No game bytes, disk images or user filenames in reports."""
from collections import Counter
from pathlib import Path
import json
import struct
import sys
from zlib import crc32
from check_surom1085 import Machine, fat16, classify, run, state, debug_crc
from prepare_boards1311 import BASE, OUT, PLAN
from play_cart1144 import rom, GAMES, CARTS


def selectors(dest, mode, baseline=BASE):
    machines = [Machine(root/mode/'link/src',fat16()) for root in (baseline,dest)]
    def flags(m, i, batt):
        m.u.mem_write(m.sym['nes_board_id'],bytes([i]))
        m.u.mem_write(m.sym['nes_cart_battery'],bytes([batt]))
        return tuple(m.call(f) for f in ('nes_no_battery','nes_pattern_ram','nes_checkpoint_available'))
    for i in range(256):
        for batt in (0,2):
            before,after=[flags(m,i,batt) for m in machines]
            assert before==after,(mode,i,batt,before,after)
    counts=Counter()
    for folder in ('test','nes2','nes3','nes4','nes5','nes6','fixed1'):
        for path in (Path.home()/'Downloads'/folder).glob('*.nes'):
            with path.open('rb') as f:
                h=f.read(16)
            if len(h)!=16:continue
            a,b=(classify(m,h,path.stat().st_size) for m in machines)
            assert a==b and b not in (0xa5,0x9a)
            counts[hex(a)]+=1
    assert counts
    return dict(flag_cases=512,local_header_cases=sum(counts.values()),ids=dict(sorted(counts.items())))


def ux_cases(dest):
    chips=[Machine(dest/mode/'link/src',fat16()) for mode in ('debug','release')]
    cases=0
    for pages in (2,4,8,16):
        for vertical in (0,1):
            for sub in (-1,0,1,2):
                h=b'NES\x1a'+bytes((pages,0,32+vertical,0 if sub<0 else 8,max(0,sub)<<4,0,0,7 if sub>=0 else 0))+bytes(4)
                data=h+bytes(range(256))*(64*pages)
                for chip in chips:
                    assert classify(chip,h,len(data))==0xa4
                    for delta in (-1,1,512):
                        assert not classify(chip,h,len(data)+delta)
                assert run(0xa4,dest,1,raw=data,image='/sd2snes/nes-unh.bi3')['menu_released']
                cases+=1
    return cases


def save_pair(dest,idx,raw,battery,game=None,baseline=BASE):
    for mode in ('debug','release'):
        for src,target in ((baseline,dest),(dest,baseline)):
            result=state(idx,crc32(raw),len(raw)-16,21264,root=src,restore_root=target,
                         mode=mode,has_battery=battery,gameplay=game)
            assert result==(game if game else 21264)


def arms(dest):
    info={}
    for mode in ('debug','release'):
        fw=(dest/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1311').encode() in fw)==(mode=='debug')
        info[mode]=dict(flash=len(fw),**selectors(dest,mode))
        print(mode,info[mode]['local_header_cases'],flush=True)
    assert info['debug']['ids']==info['release']['ids']
    for key,(name,crc) in GAMES.items():
        data=rom(key).read_bytes()
        assert crc32(data)==crc
        board=CARTS[name][0]
        initial=0xaa if key=='dai' else board
        image='/sd2snes/nes-f16.bi3'
        start=b'/sd2snes/nes-b16e.bi3' if key=='dai' else image.encode()
        assert debug_crc(data,dest,initial,reentry=False,resolved=board,
                         image=image.encode(),initial_image=start)==image.encode()
        bad=data[:-1]+bytes([data[-1]^1])
        assert not debug_crc(bad,dest,initial)
        assert run(initial,dest,1,raw=bad,reject_crc=True)['rejected_before_start']
        explicit=data[:6]+bytes.fromhex('0018400000')+data[11:]
        assert run(board,dest,1,raw=explicit,image=image,fcg_v1=True)['menu_released']
        info[name+'_faults']={kind:run(board,dest,1,raw=data,image=image,fcg_v1=True,
                                        wrong_fcg_id=kind) for kind in ('initial','bound')}
        info[name]=run(board,dest,1,raw=data,image=image,fcg_v1=True,
                       slot_replies=[bytes([board,0x82,0])+(len(data)-16).to_bytes(3,'big')])
        save_pair(dest,board,data,False,(OUT.parent/'nes-cart1144'/(key+'16-gameplay.bin')).read_bytes())
        print(name,'slot and menu PASS',flush=True)
    info['ux_cases']=ux_cases(dest)
    for pages,vertical,idx in ((2,0,0xa4),(8,1,0xa4),(16,0,0xa4),(16,1,0x9d)):
        raw=b'NES\x1a'+bytes((pages,0,32+vertical+2*(idx==0x9d)))+bytes(9)+bytes(16384*pages)
        if idx==0x9d:assert run(idx,dest,1,raw=raw,image='/sd2snes/nes-uorb.bi3')['menu_released']
        save_pair(dest,idx,raw,idx==0x9d)
    (dest/'checks.json').write_text(json.dumps(info,indent=2)+'\n')
    print('PASS linked ARM, FAT slots, retained START/STOP, selection',flush=True)


if __name__=='__main__':
    arms(OUT/sys.argv[1])
