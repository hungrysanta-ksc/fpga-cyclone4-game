# SPDX-License-Identifier: MIT
"""Read one matching 1463 long-run log set and decode the first PPU error."""
import re,sys,json
from pathlib import Path
from struct import unpack_from

def analyze(folder):
    def file(key,ext='bin'):
        return (folder/f'nes-{key}-debug1463.{ext}').read_bytes()
    report=dict(re.findall(r'(\w+)=([^\s]+)',file('game-last','txt').decode('ascii')))
    stop=file('stop')
    frame=file('frame')
    marks=[(stage.decode(),int(ms)) for stage,ms in re.findall(rb'stage=(\w+) [^\s]+ elapsed_ms=(\d+)',file('progress','txt'))]
    assert len(stop)==328 and stop[20:23]==bytes((4,3,1)) and stop[32]==1 and stop[41]==2
    assert report['id']=='87' and report['crc']=='a07c8dab' and report['long']=='1'
    assert report['rom']=='2' and report['stop']==report['base']=='1'
    assert marks[-1][0]=='MENU_PREPARED'
    assert frame[:4]==b'ZB15' and unpack_from('<II',frame,4)==(1463,int(report['frames']))
    def capture(offset):
        hi,lo=unpack_from('<II',stop,offset)
        return (hi<<32)|lo
    fault=capture(12)
    ppu=capture(24)
    assert fault>>55==0b111000100 and (ppu>>44)&1
    return dict(board=report['id'],long_debug=True,configured_khz=int(report['m191']),
                final_run_ticks=int(report['ticks']),tick_ms=10,frames=int(report['frames']),
                last_display_ticks=unpack_from('<I',frame,12)[0],wire=report['wire'],sent_retired=report['io'],rom_error=stop[41],stop_and_menu=True,
                context=f'{fault:016x}',ppu=f'{ppu:016x}',line=ppu>>55,dot=(ppu>>46)&511,
                requested=f'{fault&0x1ffffff:06x}',pending=f'{(fault>>25)&0x3fffff:06x}',
                age=(fault>>47)&255,sprite_fetch=True,ppu_address=f'{(ppu>>18)&0x3fff:04x}')

if __name__=='__main__':
    print(json.dumps(analyze(Path(sys.argv[1])),indent=2))
