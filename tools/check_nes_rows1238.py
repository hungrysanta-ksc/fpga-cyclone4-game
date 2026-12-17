# SPDX-License-Identifier: MIT
"""Check early row identity, fallback, and cancellation on both sides of block one."""
from arm_nes_rows1238 import ELF,expanded,r,chain

def negatives(original):
    old=r.prev.old
    data=expanded(old.reorder(original))
    vectors=old.blocks(data)
    first,late=vectors[:2]
    assert len(first)==252 and late[84:86]==bytes.fromhex("e005")
    groups=late[90]>>2
    cpu=chain.pace.Receiver(ELF)
    def packet(payload,token):
        addr=0x20030000
        cpu.uc.mem_write(addr,payload)
        return cpu.call("nes_native165_packet",[old.RECEIVER,token,addr,len(payload)])
    def reset():
        chain.pace.reset(cpu)
    def split(buf):
        return [buf[:252],buf[252:]] if len(buf)>252 else [buf]
    def send(rows):
        parts=split(rows)
        for i,payload in enumerate(parts):
            if not packet(payload,i):return False
        return True
    prefix=first+late[:84]
    declaration=late[84:96]
    ordinary=declaration[:5]+b"\x34"+declaration[6:]
    count=0
    for cut in range(28):
        n=12+cut*12
        part=prefix[:n]
        k=len(split(part))
        reset()
        assert send(part)
        assert packet(bytes.fromhex("e00200010000000000000001"),k)
        assert packet(first,k+1) and packet(late,k+2)
        reset()
        assert send(part)
        if cut<27:
            # Zero rows is the original non-prefixed warm mode.
            if cut:assert not packet(declaration,k)
            for pos in (n+1,n+3,None):
                reset()
                bad=bytearray(prefix[:n+12])
                if pos is None:bad.pop()
                else:bad[pos]^=1
                assert not send(bytes(bad))
                count+=1
        else:
            assert not packet(b"\xe1\xe0"+prefix[-10:],k)
    for i in range(216):
        reset()
        bad=bytearray(prefix)
        bad[16+(i//8)*12+i%8]=255
        assert send(bytes(bad)) and not packet(declaration,2)
    for spoil in ("token","crc"):
        cpu=chain.pace.Receiver(ELF)
        reset()
        cpu.blocks=vectors
        cpu.prepared=False
        cpu.spoil=spoil
        assert not cpu.poll()
    reset()
    assert send(prefix) and not packet(ordinary,2)
    reset()
    assert send(prefix)
    entries=[(4096+i).to_bytes(2,"big")+first[2:4]+bytes(8) for i in range(0,groups*33,4)]
    token=2
    for i in range(0,len(entries),21):
        assert packet(b"".join(entries[i:i+21]),token)
        token+=1
    assert packet(ordinary,token)
    return dict(fallback_map=groups*33,bad_record=count,bad_group=216,abort_restart=28,
                missing_map=1,token_crc=2,early_counts=26,overrun=1)
