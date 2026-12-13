# SPDX-License-Identifier: MIT
"""Offer the selected RTL's D1 bytes to the linked ARM after collector and wire readiness."""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

from nes_input_oracle1192 import Oracle, CLOCK


def master_ticks(raw):
    # Raw clock period is 46.934ns. Negative offsets are relative to capture end.
    return int((Decimal(raw)*46934*CLOCK/10**12).to_integral_value(rounding=ROUND_CEILING))


class EarlyOracle(Oracle):
    def __init__(self, out, blocks_path, build=False, production=None, capture_profile=None):
        super().__init__(out, blocks_path, build=build, production=production)
        captures = Path(capture_profile)
        self.data = defaultdict(list)
        for line in (captures.parent/'d1.hex').read_text().splitlines():
            gen, index, payload = line.split()
            assert int(index)==len(self.data[int(gen)])
            self.data[int(gen)].append(bytes.fromhex(payload))
        late_dir = Path(blocks_path).parent
        # A duration at the same index is useful only if it retired the same
        # packet. Contention may change timing but must not change segmentation.
        if late_dir.resolve() != captures.parent.resolve():
            late_frames = defaultdict(list)
            for line in (late_dir/'d1.hex').read_text().splitlines():
                gen, index, payload = line.split()
                assert int(index)==len(late_frames[int(gen)])
                late_frames[int(gen)].append(bytes.fromhex(payload))
            assert late_frames==self.data, 'eager/backlogged packet bytes or boundaries differ'
        self.earliest = defaultdict(list)
        for line in captures.read_text().splitlines():
            gen, index, offset=map(int,line.split())
            assert index==len(self.earliest[gen])
            self.earliest[gen].append(master_ticks(offset))
        self.tokens = {}
        token = 0
        for gen, packets in sorted(self.data.items()):
            offers=self.earliest[gen]
            assert len(offers)==len(self.gaps[gen])==len(packets)>1
            assert all(a<=b for a,b in zip(offers,offers[1:]))
            assert all(t>=0 for t in self.gaps[gen])
            self.tokens[gen]=token
            token=(token+len(packets)) & 65535
        self.tokens[max(self.data)+1]=token

    def expected_blocks(self,req):
        return len(self.earliest[req['gen']])

    def first_token(self,req):
        return self.tokens[req['gen']]

    def first_ready(self,req):
        return int(req['capture']) + (0 if req.get('final_only') else self.earliest[self.gen][0])

    def request(self,req):
        self.capture=int(req['capture'])
        r=super().request(req)
        r['capture_streaming']=True
        for op,begin,_,index,_ in self.trace:
            if op=='D1':
                assert begin>=self.capture+self.earliest[self.gen][index], (self.gen,index,begin)
        return r

    def transfer(self,uc,addr,size,userdata):
        # The immediately following D0 reports availability from the slower of
        # the real eager producer and the backlogged encoder after this D2.
        # First block readiness already includes its encoding and CDC.
        if self.index<len(self.blocks):
            self.ready=max(self.ready,self.capture+self.earliest[self.gen][self.index])
        super().transfer(uc,addr,size,userdata)
