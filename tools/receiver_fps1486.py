# SPDX-License-Identifier: MIT
"""1486 remapped DMA. Reuse the placed database, changing only the CPU ROM."""
from arm_fps1486 import OUT,PRIOR
from pack_nes_column854 import decode,encode
from build_nes_trace_replay import Code
from route1458 import routed_project
from package_fps1470 import decode as unpack
from assemble_ff3_1050 import assemble
from zipfile import ZipFile
from pathlib import Path
import sys

def receiver(a):
    assert len(a)==7168 and a[0x1bff]==255
    def pack(x):return bytes(encode(bytes(x),0,2,short_pairs=True))
    b=bytearray(decode(a[230:0x13a3],0,6836,2,short_pairs=True))
    assert pack(b)==a[230:0x13a3]
    c=Code(0x9ac0)   # leave MN4 startup at $9a70..$9ab2
    h=bytes.fromhex
    def op(x):c.emit(*h(x))
    def call(name):return b'\x22'+c.labels[name].to_bytes(3,'little')
    def replace(at,old,new):
        at-=8192
        old=h(old)
        assert b[at:at+len(old)]==old and len(new)<=len(old)
        b[at:at+len(old)]=new.ljust(len(old),b'\xea')
    # $26bf already rejects >=8. $3451 handles 0 and legacy full planes.
    length=h('ad4012 c90300 9002 eb 60 0a0a0a0a0a0a 8564 0a 18 6564 60')
    replace(0x3476,'ad4012 c90300 b054 0a0a0a0a0a0a85640a186564',h('20d335'))
    # Test the entire packed length, low byte is zero on every wide frame.
    replace(0x2743,'e220 ad5812 f003 ad4012 9d5a12 c220',
                   h('ad5812 f003 ad4012 e220 9d5a12 c220'))
    charge='ad5c12 0a18 6d4012 3a 0a aa bfcb337e'
    c.label('charge')
    # $125c stores 0 invalid, 1 same, 2 grow or boot, else the exact
    # obsolete suffix length. A count transition invalidates before DMA.
    op('ae5c12 e00001')
    c.branch(0x90,'normal')
    op('c90003')
    c.branch(0xb0,'add')
    op('ad4012 0a aa bf d1337e')
    c.label('add')
    op('18 6d5c12 18 690001 6b')
    c.label('normal')
    op('c90003')
    c.branch(0x90,'old')
    op('ae5c12')
    c.branch(0xd0,'charged')
    op('a90009')  # 2048 + extra DMA setup
    c.label('charged')
    op('6b')
    c.label('old')
    op(charge+' 6b')
    replace(0x2aa5,charge,call('charge'))
    # VMAIN $8c. Word r*128+t*4+p -> t*32+p*8+r. Increment after high byte.
    # Receivers invalidate a mismatched bank before this job. Never assume
    # a cleared tail unless boot or the last committed count certifies it.
    c.label('raw')
    op('4a 8d1621 ad2010 18 696169 8d0243 a97f00 8d0443 a90118 8d0043')
    op('ad5812 8d0543 e220 a98c 8d1521 a901 8d0b42 c220 ad5c12')
    c.branch(0xf0,'wide_cold')
    op('c90001')
    c.branch(0x90,'finish')
    c.branch(0x80,'clear')
    c.label('wide_cold')
    op('a90008 38 ed5812')
    c.branch(0x80,'clear')
    c.label('suffix')
    # Address first word of the obsolete rows in the remapped window.
    op('ad5c12')
    c.branch(0xd0,'known')
    op('a90008')
    c.branch(0x80,'clear')
    c.label('known')
    op('ad4012 eb 4a 18 6576 8d1621 e220 a98c 8d1521 c220 ad5c12')
    c.label('clear')
    op('8d0543 a90918 8d0043 a90e00 8d0243 a94000 8d0443')
    op('e220 a901 8d0b42 c220 a90118 8d0043')
    c.label('finish')
    op('e220 a980 8d1521 c220 6b')
    c.label('cert')
    op('ae3410 bd5a12 29ff00')
    c.branch(0xf0,'invalid')
    op('cd4012')
    c.branch(0xf0,'equal')
    op('c98000')
    c.branch(0xf0,'grow')
    op('38 ed4012')
    c.branch(0x90,'grow')
    op('eb')
    c.branch(0x80,'change')
    c.label('grow')
    op('a90200')
    c.label('change')
    op('e220 9e5a12 c220 8d5c12 6b')
    c.label('equal')
    op('a90100 8d5c12')
    c.label('invalid')
    op('6b')
    replace(0x34a0,'ae3410e220bd5a12cd4012d00ac220a901008d5c128013c980d00ac220a902008d5c12e2209e5a12c220',call('cert'))
    replace(0x31f0,'ad5c12d026a909188d0043a90e008d0243a940008d0443a900088d0543e220a9808d1521a9018d0b42c220',
            h('ad5c12 f005 c90001 9021')+call('suffix'))
    replace(0x2be1,'20de31',h('20bd35'))
    # Preserve destination across the standard STOP/controller poll.
    replace(0x35bd,'ea'*50,h('c00003 b003 4cde31 48 201936 f002 68 60 68')+call('raw')+h('60')+length)
    code=bytes(c.finish())
    rom=bytearray(a)
    assert len(code)<=0x104 and set(a[0x1ac0:0x1bc4])=={255}
    rom[0x1ac0:0x1ac0+len(code)]=code
    packed=pack(b)
    print('packed',len(packed),'overlay',len(code),flush=True)
    assert len(packed)<=4826 and bytes(decode(packed,0,6836,2,short_pairs=True))==bytes(b)
    assert a[:230].count(h('e0a393'))==2 and set(a[0x13a3:5056])=={255}
    rom[:230]=a[:230].replace(h('e0a393'),b'\xe0'+(0x80e6+len(packed)).to_bytes(2,'little'))
    rom[230:5056]=packed.ljust(4826,b'\xff')
    return bytes(rom)

def fitdir(k,mode):
    edition=1480 if k=='v47' else 1481 if mode=='debug' else 1479
    return PRIOR.parent/f'nes-window{edition}'/k/('debugFit' if mode=='debug' else 'readyFit' if k=='mn4' else 'fit')

def build(k,mode,route):
    fit=fitdir(k,mode)
    work=OUT/k/mode
    with ZipFile(PRIOR/'handoff'/f'NES-1485-{mode.upper()}-SD-ROOT.zip') as z:
        assert unpack(z.read('sd2snes/nes-'+k+'.bi3'))==(fit/'board.rbf').read_bytes()
    old=bytes.fromhex((fit/'inputs/sink-program.hex').read_text())
    new=receiver(old)
    for target,data in [('client',new),('prior',old)]:
        folder=work/target
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'sink-program.hex').write_text(''.join(f'{v:02x}\n' for v in data),newline='\n')
    if route:
        project=routed_project(fit)
        assert bytes.fromhex((project/'sink-program.hex').read_text())==old
        assemble(project,work,fit,Path('C:/altera_lite/25.1std/quartus/bin64'))

if __name__=='__main__':
    for k in sys.argv[1:] or ('v47','mn4','m36'):
        for mode in ('release','debug'):build(k,mode,len(sys.argv)>1)
