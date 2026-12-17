# SPDX-License-Identifier: MIT
"""Check the executed OAM-only tail, its scanline limit, and the post-STOP cold readback."""
import argparse
import json
from pathlib import Path

from build_nes_cart1186 import list_routine
from receiver_nes1185 import image
from replay_nes_board1183 import routine


def word(reg, value):
    return b"\xa9"+value.to_bytes(2,"little")+b"\x8d"+reg.to_bytes(2,"little")


def check_code():
    # Match the actual emitted byte sequences, including the successful STOP branches.
    rom,_=image(True,True,list_routine(),row_history=True,boot_lead_only=True)
    after=rom.index(bytes.fromhex("22 00 28 7e"))+4
    assert rom[after:after+5]==bytes.fromhex("ad6060 d003")
    assert rom[after+5]==0x4c
    assert rom[after+8:after+14]==bytes.fromhex("ad3f21 ad3721")
    assert rom.startswith(bytes.fromhex(
        "ad3d21 8558 ad3d21 2901 d0ee a558 c9e1 90e8 c9f6 b0e4 a54d 8d0721"),after+14)
    # The upper bound is in native-mode CPU cycles; charge taken branches at 4,
    # all CPU cycles at 8 masters. D=0, DB=0, code is in WRAM or bank-0 ROM.
    # No interrupt or H-DMA at the admitted VBlank lines; one channel is enabled.
    bound={"sample_to_accept":26,"REP":3,"four_16bit_register_writes":32,
           "SEP":3,"source_bank":6,"STOP_read_and_branch":8,"MDMAEN_write":6,
           "RTL":6,"caller_STOP_and_branch":8,"two_reads_to_public_latch":8}
    assert sum(bound.values())==106
    fixed=sum(bound.values())*8+32  # start alignment+controller+channel+CPU resync <=8 each
    assert fixed==880 and fixed<=1024
    for n in range(2,545,2):
        limit=246-(1024+n*8+1319)//1320
        for first in (False,True):
            prefix=[] if first else [(0,0,bytes(16))]
            address=544-n  # also exercise end-of-OAM addressing
            body=routine(prefix+[(2,address,bytes(n))],True,True,True)
            pos=body.rindex(bytes.fromhex("ad3721"))
            expected=bytes.fromhex("ad3721 ad3d21 8558 ad3d21 2901 d0e8 a558 c9e1 90e2 c9")
            expected+=bytes([limit])+bytes.fromhex("b0de c220")+word(0x4340,0x0400)
            if first:
                expected+=word(0x4342,0xa000)
            expected+=word(0x4345,n)+word(0x2102,address//2)+bytes.fromhex("e220")
            if first:
                expected+=bytes.fromhex("a97e 8d4443")
            expected+=bytes.fromhex("ad6060 d001 6b a910 8d0b42 6b")
            assert body[pos:]==expected,(n,first)
        # Treat the sampled line as exhausted. Discard 40 clocks for refresh
        # on each subsequent line, even the 1,360-clock short line.
        assert (245-(limit-1))*1320>=fixed+8*n
    return dict(cpu_cycle_bound=bound,maximum_cpu_cycles=106,cpu_and_dma_overhead_master_max=fixed,
                admission_reserve=1024,slack_in_reserve_master=1024-fixed,
                compiled_tail_paths_checked=544,range_bytes=[2,544],
                latest_sample_line={str(n):245-(1024+8*n+1319)//1320 for n in (2,62,544)},
                public_latch_by=245,BG1SC_write_by=246)


def main(path,stop):
    info=check_code()
    for phase in (1,2):
        folder=stop/f"phase{phase}"
        events=[list(map(int,l.split())) for l in (folder/"events").read_text().splitlines()]
        assert len(events)==69 and [r[0] for r in events if r[8]]==[974,975]
        ends=[]
        for g in (974,975):
            transfers=[l.split() for l in (folder/"dma-events").read_text().splitlines() if l.split()[0]==str(g)]
            tail=[i for i in transfers if i[1]=="begin" and i[4:]==["4","0","4","62"]]
            # Only the one reattempt after the cold readback can touch living OAM.
            assert len(tail)==1
            t=transfers.index(tail[0]);assert transfers[t+1][1]=="end" and transfers[t+2][1]=="show"
            ends.append({"generation":g,"oam_start_line":int(tail[0][3]),
                         "oam_last_line":int(transfers[t+1][3]),"public_line":int(transfers[t+2][3])})
        info[f"STOP_phase{phase}"]=ends
    path.write_bytes((json.dumps(info,indent=2)+"\n").encode("utf-8"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stop_trace",type=Path)
    parser.add_argument("report",type=Path)
    args=parser.parse_args()
    main(args.report,args.stop_trace)
