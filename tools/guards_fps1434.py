# SPDX-License-Identifier: MIT
"""Check invalid receipt rejection, partial transfers, and sparse credit returns."""
import json
from prepare_fps1434 import ARM, BASE, MODES, OUT
from package_fps1427 import FIRMWARE, sha
from scroll_fps1433 import fixture, packet_rows
from replay_fps1432 import video, play, Trial, layout
from wire_galaga1304 import W


class Stall(Trial):
    def transfer(self,uc,addr,size,userdata):
        before=len(self.trace)
        super().transfer(uc,addr,size,userdata)
        if self.cut=='middle' and len(self.trace)>before:
            if packet_rows(self.trace[before:])=={21,22,23}:
                uc.mem_write(W-8,b'\0')
                self.cut='rejected'


def check(mode):
    frames=fixture()['turn'][:25]
    m=Stall(ARM,mode,layout(ARM,mode))
    ref=play(m,0x84,frames)
    control=m.trace[:]
    m.restart(m.source)
    m.uc.mem_write(m.symbols['nes_board_id'],b'\x84')
    m.peer.delay=2
    for i in range(1,len(frames)):
        assert m.play_frame(i)
    pos=len(m.trace)
    m.cut='middle'
    assert not m.play_frame(25)
    rows=packet_rows(m.trace[pos:])
    assert rows==set(range(12,24)),rows
    assert play(m,0x84,frames)==ref and control==m.trace
    delay_checks=[]
    for delay in (1,6,13):
        class Slower(Stall):
            def play_frame(self,g):
                self.peer.delay=delay
                return super().play_frame(g)
        z=Slower(ARM,mode,layout(ARM,mode))
        observed=play(z,0x84,frames)
        assert observed['pixels_sha256']==ref['pixels_sha256']
        assert observed['frames']==ref['frames'] and z.peer.sent==z.peer.retired
        assert [r[4] for r in observed['trace']]==[r[4] for r in ref['trace']]
        delay_checks.append(delay)
    rejected=[]
    for root,board,flags in [(ARM,0x84,254),(ARM,0xb5,256),(ARM,0x95,128),(BASE,0x84,242)]:
        z=Trial(root,mode,layout(root,mode))
        packet=video.blocks(frames[0][0],generation=1)
        hdr=bytearray(packet[0])
        hdr[5]=0x35
        hdr[10]|=flags>>5
        hdr[11]|=(flags<<3)&255
        packet[0]=bytes(hdr)
        z.restart([packet])
        z.uc.mem_write(z.symbols['nes_board_id'],bytes([board]))
        for _ in range(len(packet)+2):
            if not z.call('nes_runtime165_step',[z.runtime]):
                break
        else:raise AssertionError((board,flags))
        assert 0xea not in z.calls and not any(x[0]==0xe9 for x in z.trace)
        rejected.append([root.name,board,flags])
    return dict(aborted_at=len(rows),recovered=True,delays=delay_checks,rejected=rejected)


if __name__=='__main__':
    tests=[check(m) for m in MODES]
    assert tests[0]==tests[1]
    report=dict(tests=tests[0],firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES})
    (OUT/'guards.json').write_text(json.dumps(report,indent=2)+'\n')
