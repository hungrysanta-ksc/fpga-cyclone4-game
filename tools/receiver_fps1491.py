# SPDX-License-Identifier: MIT
"""Checked partial-row DMA for receivers with the wide-map ABI."""
from receiver_fps1486 import OUT as CPU,fitdir,routed_project,assemble,receiver as wide,unpack
from arm_fps1491 import OUT,PRIOR
from pack_nes_column854 import decode,encode
from pathlib import Path
from zipfile import ZipFile
import sys

def receiver(a):
    h=bytes.fromhex
    assert len(a)==7168 and a[:230].count(h('e0a093'))==2
    b=bytearray(decode(a[230:0x13a0],0,6836,2,short_pairs=True))
    def replace(at,old,new):
        i=at-8192
        assert b[i:i+len(h(old))]==h(old) and len(h(new))<=len(h(old))
        b[i:i+len(h(old))]=h(new).ljust(len(h(old)),h('ea'))
    # Section 2 only. First row = start >> 6. Count the touched rows
    # including the partial final row. Use the original full-row path
    # for all other sections and the same overlap and range checks.
    replace(0x2862,'ad0a120d0c12293f00f0034c0429a980048568',
            'a98004 8568 a562 293f00 18 6564 693f00 8003')
    # A partial transfer cannot create validity. The destination must
    # have a valid bit for every affected row. Check word alignment
    # regardless of the validity bit. M=8, X=16. Invalid -> $2902.
    replace(0x28b2,'a56e192013992013','207c2e b04b 992013')
    replace(0x2e7c,'ea'*33,
            'a560 c904 d012 a562 0564 4a b012 291f f007 a56e 392013 f007 a56e 192013 1860 3860')
    packed=bytes(encode(bytes(b),0,2,short_pairs=True))
    print('packed',len(packed),flush=True)
    assert len(packed)<=4826 and bytes(decode(packed,0,6836,2,short_pairs=True))==bytes(b)
    r=bytearray(a)
    r[:230]=a[:230].replace(h('e0a093'),b'\xe0'+(0x80e6+len(packed)).to_bytes(2,'little'))
    r[230:5056]=packed.ljust(4826,b'\xff')
    return bytes(r)

def build(k,mode,route):
    work=OUT/k/mode
    fit=fitdir(k,mode)
    before=CPU/k/mode
    with ZipFile(next((PRIOR/'handoff').glob('*-'+mode.upper()+'-SD-ROOT.zip'))) as z:
        assert unpack(z.read('sd2snes/nes-'+k+'.bi3'))==(before/'route/board.rbf').read_bytes()
    old=bytes.fromhex((before/'client/sink-program.hex').read_text())
    assert wide(bytes.fromhex((fit/'inputs/sink-program.hex').read_text()))==old
    new=receiver(old)
    folder=work/'client'
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'sink-program.hex').write_text(''.join(f'{v:02x}\n' for v in new),newline='\n')
    if route:
        project=routed_project(fit)
        assert project and bytes.fromhex((project/'sink-program.hex').read_text())==bytes.fromhex((fit/'inputs/sink-program.hex').read_text())
        assemble(project,work,fit,Path('C:/altera_lite/25.1std/quartus/bin64'))

if __name__=='__main__':
    for k in sys.argv[1:] or ('v47','mn4','m36'):
        for mode in ('release','debug'):build(k,mode,len(sys.argv)>1)
