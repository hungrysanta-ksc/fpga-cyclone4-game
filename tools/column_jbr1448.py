# SPDX-License-Identifier: MIT
"""Same left strip follows BEGIN and a checked tile at sequence 2 on JBR."""
from unittest.mock import patch
from pathlib import Path
import json,struct
import column_fps1435 as cpu
from board_jbr1448 import OUT,SOURCE,BOARD,program,check,ROM

def evidence(ver):
    root=Path.home()/'Downloads'
    def path(name,ext='bin'):
        return root/f'nes-{name}-debug{ver}.{ext}'
    last=path('game-last','txt').read_text()
    assert 'id=c6 crc=4b69c694' in last and 'rt=5 rx=0 video=13' in last
    r=path('frame').read_bytes()[1568:2988]
    sent,retired=struct.unpack_from('<HH',r,48)
    op,section,seq,serial,g=struct.unpack_from('<BBHIH',r,52)
    assert (serial,g,section)==(g,g,2)
    assert r[1112:1118]==bytes([1,0,16,0,0,0])
    assert struct.unpack_from('<H',r,1126)[0]==retired and r[1124:1126]==b'\x01\x00'
    moves=[int(x.split('elapsed_ms=')[1]) for x in path('progress','txt').read_text().splitlines()
           if 'stage=DISPLAY_NEXT ' in x or 'stage=DISPLAY_STOPPED ' in x]
    if ver==1446:
        assert (op,seq,g,r[101],sent-retired)==(10,2,444,32,1)
    else:
        assert (op,seq,g,r[101],sent-retired)==(2,3,376,37,2)
        assert r[62:67]==bytes.fromhex('04 01 01 83 e0')
        assert r[1094:1096]==bytes([13,5]) and not any(r[1132:1136])
    return dict(generation=g,op=op,seq=seq,section=section,retired=retired,sent=sent,
                pending_head=seq+1-(sent-retired),elapsed_ms=moves[-1]-moves[-2],
                sink_flags=r[65],sink_ack=r[66],next_row=r[101])

def main():
    images=check()
    logs={str(x):evidence(x) for x in (1446,1447)}
    dest=OUT/'column'
    before=dest/'legacy'
    before.mkdir(parents=True,exist_ok=True)
    cart=bytearray((cpu.CLIENT/'sink165.sfc').read_bytes())
    cart[:7168]=program(SOURCE)
    rom=before/'client.sfc'
    rom.write_bytes(cart)
    packets,_=cpu.fixture('strip')
    first=next(p for p,t in packets if p[0]==10)
    assert struct.unpack_from('<BBHIHHH',first)==(10,2,2,3,3,0,72)
    with patch.object(cpu,'SUCCESS',('dense',)):
        old=cpu.run(before,'dense',rom)
        reject=cpu.run(before,'strip',rom)
    assert reject['last_ack'].startswith('e00a0200')
    with patch.object(cpu,'PROGRAM',BOARD/ROM),patch.object(cpu,'OUT',dest):
        cpu.main('new')
    new=json.loads((dest/'new/result.json').read_bytes())
    assert new['program_sha256']==images['new']
    assert new['cases']['strip']['image_sha256']==old['image_sha256']
    result=dict(images=images,logs=logs,old_strip=reject['last_ack'],matched_full_map=True,
                tests={k:(v['display_acks'],v['last_ack']) for k,v in new['cases'].items()})
    (OUT/'column.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS receiver',images)
if __name__=='__main__':main()
