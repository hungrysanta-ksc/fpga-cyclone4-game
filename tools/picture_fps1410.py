# SPDX-License-Identifier: MIT
"""Validate production capture records against reference RGB and the linked 1409/1410 receivers."""
from check_fps1410 import ARM,GAMES,OUT,BASE,rom,sys,json
from plan_cart1106 import fields,execute,blocks,Machine,ELFFile,palette
from compare_cart120 import render,compare_picture
from package_boards1311 import passed
from consumer_galaga1310 import run
import shutil

def first(arm,mode,chip,packet):
    src=arm/mode/'link/src'
    m=Machine(src,palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000))
    with (src/'obj-nes-100/sd2snes.elf').open('rb') as f:
        addr=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('nes_board_id')[0]['st_value']
    m.u.mem_write(addr,bytes([chip]))
    buf=0x20015000
    m.u.mem_write(buf,packet)
    ok=m.call('nes_native165_packet',[m.state,0,buf,len(packet)])
    return [ok,m.u.mem_read(m.state+m.layout['nes_native165']['error'],1)[0]]

def check(k):
    game=k.rstrip('0123456789')
    chip,tree,_=GAMES[game]
    root=OUT/k/'live'
    wide=game=='adv'
    prog=rom(game).read_bytes()
    ref=OUT/'adv-next/adv.png' if wide else OUT/('jkb' if game=='jk' else 'jpa')/f'{int(k[2:])+1}.png'
    (root/'following').mkdir(exist_ok=True)
    shutil.copyfile(ref,root/'following'/(k+'.png'))
    a=1800 if game=='jk' else 784
    pattern=prog[16+1048576:] if wide else (root/(k+'.bin')).read_bytes()[a:a+8192]
    carts={tree:(chip,19 if game=='jp' else 20,19 if wide else 13,1)}
    from zlib import crc32
    d=render(root,k,1410,ARM,carts,(tree,crc32(prog)),pattern)
    print(k,str(d)[:775],flush=True)
    parts=fields(k,OUT=root,edition=1410)
    if not wide:
        old=passed(root,'replay-1409-'+k,'replay')
        assert old.endswith('valid=0')
        d['old_capture']=next(x for x in (root/f'replay-1409-{k}-vsim.log').read_text(errors='replace').splitlines() if x.startswith('# CAPTURE'))
        assert 'patcherr=08' in d['old_capture'] and 'raw=7' in d['old_capture']
    else:
        pkt=blocks(parts,wide=True)[0]
        assert pkt[4:6]==b'\x22\x36'
        for mode in ('debug','release'):
            z=d['first_'+mode]=[first(BASE/'arm01',mode,chip,pkt),first(ARM,mode,chip,pkt),
               first(ARM,mode,chip,pkt[:4]+b'\x22\x34'+pkt[6:]),first(ARM,mode,0xba,pkt)]
            print(mode,'old/new/malformed/foreign',z,flush=True)
            assert z==[[0,2],[1,0],[0,2],[0,2]]
    assert d['status'] in ('match','reference_diff')
    assert d['plans']['debug']['mask']==(30 if wide else 26)
    d['ack']={}
    for mode in ('debug','release'):
        layout=Machine(ARM/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        dst=root/'cpu'/mode
        stream=[blocks(parts,wide=wide,generation=i) for i in (1,2,3)]
        result=run(ARM,mode,stream,layout,dst,board=chip,sink=root/tree/'sink-program.hex')
        assert all(r['packets'] and 'seal' in r['clocks'] for r in result)
        ack=[list(map(int,s.split()[1:])) for s in (dst/'events').read_text().splitlines() if s.startswith('final ')]
        assert [r[2] for r in ack]==[1,2,3] and all(225<=r[1]<=261 for r in ack)
        d['ack'][mode]=ack
    assert d['ack']['debug']==d['ack']['release']
    (root/'result.json').write_text(json.dumps(d,indent=2))
    print('PASS',k,d['ack']['debug'],flush=True)

if __name__=='__main__':
    for k in sys.argv[1:]:check(k)
