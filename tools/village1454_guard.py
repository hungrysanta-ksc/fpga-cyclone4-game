# SPDX-License-Identifier: MIT
"""Inject damaged read-only E0 snapshots. Do not infer that a physical bit flip occurred."""
import sys,json
from village1454 import samples,BASE,OUT,wire,layout
from wire_galaga1304 import Trial,crc
from check_nes_hybrid1275 import W,UC_ARM_REG_R0


def probe(root,mode,what):
    frames,sources,masks=samples(1)
    source=[wire.rebind(b,i+1,masks[i]) for i,b in enumerate(sources[:4])]
    class Guard(Trial):
        def transfer(self,uc,addr,size,userdata):
            before=self.break_io
            super().transfer(uc,addr,size,userdata)
            if self.break_io and not before:
                uc.reg_write(UC_ARM_REG_R0,0)
        break_io=False

    m=Guard(root,mode,layout(root,mode))
    m.restart(source)
    m.uc.mem_write(m.symbols['nes_board_id'],b'\xc8')
    for g in (1,2):
        assert m.play_frame(g)
    original=m.peer.exchange
    m.cut='rejected'
    fired=[]
    def exchange(tx,t):
        data=original(tx,t)
        if tx[0]!=0xe0 or len(fired)>=(2 if what=='repeat' else 1):
            return data
        if what.startswith('final') and (data[7:9]!=b'\x01\x03' or int.from_bytes(data[15:17],'little')!=3):
            return data
        if not what.startswith('final') and m.peer.sent==m.peer.retired and not fired:
            return data
        fired.append(len(m.calls)-1)
        out=bytearray(data)
        if what=='io':m.break_io=True
        if what=='stop':m.uc.mem_write(W-8,b'\x00')
        if what=='header':
            out[1]^=4
        elif what=='negative':
            out[2]|=0x80
            out[19]=crc(out[1:19],8)
        elif what=='negative_crc':
            out[2]|=0x80
            out[19]=crc(out[1:19],8)^1
        elif what=='counter':
            out[4]^=1
            out[19]=crc(out[1:19],8)
        elif what=='final_nack':
            out[7]=0xe0
            out[19]=crc(out[1:19],8)
        elif what=='final_nack_crc':
            out[7]=0xe0
            out[19]=crc(out[1:19],8)^1
        elif what=='final_identity':
            out[15]^=1
            out[19]=crc(out[1:19],8)
        elif what!='control':
            out[19]^=1
        return bytes(out)
    m.peer.exchange=exchange
    survived=m.play_frame(3)
    if survived:
        assert m.play_frame(4)
    assert fired
    if what=='control':assert survived
    if what in ('negative','negative_crc','counter','repeat','final_identity','final_nack','final_nack_crc','io','stop'):assert not survived
    if what in ('negative','negative_crc','counter','final_identity','final_nack','final_nack_crc','io','stop'):
        assert m.calls[fired[0]:]==[0xe0],(what,m.calls[fired[0]:])
    if survived and what!='control':
        assert m.calls[fired[0]+1]==0xe0
    return dict(advanced=survived,damaged=0 if what=='control' else len(fired),sent=m.peer.sent,retired=m.peer.retired,
                e0=m.calls.count(0xe0),e1=m.calls.count(0xe1),ea=m.calls.count(0xea))


if __name__=='__main__':
    variant=sys.argv[1]
    root=BASE if variant=='base' else OUT.parent/variant
    report={}
    for mode in (('debug',) if sys.argv[1]=='long' else ('release','debug')):
        results=report[mode]={}
        for what in ('control','crc','header','final_crc','repeat','negative','negative_crc','counter','final_identity','final_nack','final_nack_crc','io','stop'):
            r=results[what]=probe(root,mode,what)
            print(variant,mode,what,r,flush=True)
            assert r['advanced']==(what=='control' or (variant!='base' and what in ('crc','header','final_crc')))
            if r['advanced']:
                for k in ('e1','ea','retired','sent'):assert r[k]==results['control'][k]
    assert report.get('release',report['debug'])==report['debug']
    (OUT/(variant+'-faults.json')).write_text(json.dumps(report,indent=2)+'\n')
