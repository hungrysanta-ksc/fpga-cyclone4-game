# SPDX-License-Identifier: MIT
"""Exercise the sink STOP reply and both cold generations after restarting the transport."""
from run_nes_joint1276 import (BASE, OUT, BOARD, OLD, Timed, Bus, Machine, palette, profile, rom, LINE,
                                D1, defaultdict, json, u16)
from check_nes_hybrid1275 import R, words, run as check
from wire_nes_hybrid1275 import compare_links
from check_cart1102 import menu
from report_nes_hybrid1275 import verify_sd, linked
import sys

class Coverage(Bus):
    def exchange(self,tx,t):
        if tx[0]==225 and tx[2]==2:
            assert tx[1] in (2,4)
            pos=u16(tx,11)
            size=u16(tx,13 if tx[1]==2 else 15)
            page=self.maps[self.generation-1]
            assert pos+size<=4096 and not any(page[pos:pos+size])
            page[pos:pos+size]=b'\1'*size
        return super().exchange(tx,t)

def restart(work,mode,lead,src,driver,progress):
    layout=Machine(OLD/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    costs=driver(src/mode/'link/src/obj-nes-100/sd2snes.elf')
    m=Timed(src,mode,layout)
    stream=defaultdict(list)
    for line in D1.read_text().splitlines():
        f,i,d=line.split()
        stream[int(f)].append(bytes.fromhex(d))
    phase=-(lead+15)*LINE
    data=rom('smb3').read_bytes()[0x40010:]
    cold=[]
    for name,cls,stop in [('stop',Bus,6),('restart',Coverage,0)]:
        folder=work/f'{mode}-{lead}-{name}'
        folder.mkdir()
        peer=cls(folder,phase,data,stop)
        peer.progress_enabled=progress
        peer.maps=[bytearray(4096),bytearray(4096)]
        try:
            m.monitor(peer,costs,stream,phase)
            if stop:
                for i in range(1,6):
                    entry=m.frame(i)
                    if i<3:cold.append(entry['ppu'])
                assert m.frame(6) is None
                rr=m.layout['nes_resident211']
                assert words(m,R+rr['fault'],1) and not words(m,R+rr['resident'],288)
                assert words(m,R+rr['map_stale'],16)==(1<<128)-1
            else:
                for i in (1,2):
                    entry=m.frame(i)
                    assert entry['ppu']==cold[i-1] and not entry['fast']
                assert all(all(p) for p in peer.maps)
            peer.rpc(m.clock,'END')
            assert peer.process.wait(timeout=10)==0
        finally:
            peer.close()
    return dict(stop_ack='e403',stop_frame=910,no_publish=True,cold_map_bytes=[4096,4096],cold_ppu=cold)

def main(work,src=OUT/'arm02',driver=profile,progress=False):
    work.mkdir()
    result={}
    for mode in ('debug','release'):
        rows=[restart(work,mode,i,src,driver,progress) for i in (24,6)]
        print(mode,rows,flush=True)
        checks=check(src,mode,OUT/'game02')
        wire=compare_links(src,mode,map_poll_cut=progress)
        result[mode]=dict(restarts=rows,guards=sorted(checks['guards']),stop=wire['stop_restart_packets'],
                          bad_identity=wire['identity_restart_packets'],firmware=linked(src,mode))
    # The original menu helper expects probes/nes-ff3-1050 beside the log folder.
    logs=BASE.parent/(work.parent.name+'-'+work.name)
    logs.mkdir()
    menu(logs,{BOARD:0})
    for k in ('exit','resume','load','turbo'):
        assert 'PASS' in (logs/f'menu-{k}.log').read_text(errors='replace')
    result['menu']=['exit','resume','load','turbo']
    result['sd']=verify_sd(src)
    assert result['sd']['menu_released']
    (work/'guards.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':main(BASE/sys.argv[1])
