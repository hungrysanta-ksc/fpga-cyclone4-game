# SPDX-License-Identifier: MIT
"""Check every slot and the final END of a 16-record ARM batch through the actual CDC."""
from replay_fps1405 import flow, Timed, OUT, scene, patch, json, RTL, sys
from prepare_fps1405 import TREE
from test_fps1372 import test
from test_fps1377 import enable
from pathlib import Path

def packet(root,mode):
    seq,slots,d=scene(849)
    with patch.object(flow,'Track',Timed):
        _,_,arm=flow.run(root,mode,seq,16000,14500,slots,d)
    frames=[bytes(tx) for tx in arm.trace if tx[0]==233]
    assert all(1<=tx[3]<=16 and len(tx)<=248 for tx in frames)
    tx=frames[-1]
    assert tx[3]==16 and len(tx)==116 and tx[-7:-4]==bytes([131,3,0])
    return tx

def adapt(tb,tx):
    tb=enable(tb).replace(' snap(', " snap(.idle1397(drained&&idle),")
    tb=tb.replace(".seal_plans(5'd2),.seal_length(10'd10)",".seal_plans(5'd16),.seal_length(10'd108)")
    send=[]
    check=[]
    for i in range(15):
        record=tx[4+i*7:11+i*7]
        assert record[:3]==bytes([128,3,0])
        slot=int.from_bytes(record[3:5],'little')
        tag=int.from_bytes(record[5:7],'little')
        # Rebind generation and recompute the independent batch CRC for the wrap test.
        send.append("send_byte('h80);send_byte(gen[7:0]);send_byte(gen[15:8]);")
        send.extend(f"send_byte(8'h{byte:02x});" for byte in record[3:])
        check.append(f"""wait(pvalid);
        if(batch.plan_kind!==0 || batch.plan_tag!={tag} || batch.plan_slot!={slot} ||
           batch.plan_generation!==gen || plan_closed204 || !snap.held)$fatal(1,"slot {i}");""")
        if i<14:check.append("tick();repeat(4)tick();done=1;tick();done=0;")
    a,b=tb.index("   send_byte('h80)"),tb.index("   send_byte('h83)")
    tb=tb[:a]+'\n'.join(send)+'\n'+tb[b:]
    return tb.replace('wait(pvalid);tick();repeat(8)tick();','\n'.join(check)+'\ntick();repeat(8)tick();').replace('PASS export1372','PASS batch1405')

if __name__=='__main__':
    root=OUT/sys.argv[1]
    tx=packet(root,'debug')
    assert tx==packet(root,'release')
    assert 'number>16' in (RTL/TREE/'nes_plan_spi200.sv').read_text()
    for phase in [1,2]:
        test(root,RTL/TREE,'batch-'+str(phase),1,phase,hook=lambda tb:adapt(tb,tx))
    (root/'batch.json').write_text(json.dumps(dict(records=16,bytes=len(tx),phases=[1,2],wrap=True)))
