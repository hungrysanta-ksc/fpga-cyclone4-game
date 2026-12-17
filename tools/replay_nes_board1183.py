# SPDX-License-Identifier: MIT
"""Continuous 69-frame comparison with measured contended tile service and native SNES DMA."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import replay_nes_maps1181 as maps


def payload(path):
    tiles={}
    for row in path.read_text().splitlines():
        g,kind,slot,tag,mask,length,*fields=map(int,row.split())
        data=bytes(fields[24:])
        assert len(data)==length
        tiles.setdefault(g+904,[]).append((kind,slot,data))
    return tiles


def transfers(g, tiles, old, new, refresh):
    runs=[]
    for kind,slot,data in tiles:
        addr=([0,0x4000][g%2] if kind!=1 else [0x9000,0xd000][g%2])+slot*len(data)
        if runs and runs[-1][0]==0 and runs[-1][1]+len(runs[-1][2])==addr:
            runs[-1][2].extend(data)
        else:
            runs.append((0,addr,bytearray(data)))
    for device,begin,end in ((1,4096,4608),(2,4608,5152)):
        diff=[i for i,(a,b) in enumerate(zip(old[begin:end],new[begin:end])) if a!=b]
        if device==1 and refresh:
            diff=[0,511]
        if diff:
            start=diff[0]&~1
            stop=(diff[-1]+2)&~1
            runs.append((device,start,new[begin+start:begin+stop]))
    return runs


def routine(runs, reuse_channel=False, group_blank=False, visible_budget=False, fast_side=False,
            paired_side=False, prime=False, zero_address=False, gap_pair=False, beam_first=False,
            early_length=False, reuse_pair=False, late_status=True, map_permit=False):
    if prime:
        assert reuse_channel
    c=maps.snes.Code(0x2800)
    m=c.absolute
    def check_live(name):
        m(0xad,0x6060)
        c.branch(0xd0,name)
        if reuse_pair:c.emit(0x18)
        c.emit(0x6b)  # Caller rechecks the sticky STOP before publishing.
        c.label(name)
    early_length=early_length and beam_first and group_blank and len(runs)>=5 and runs[0][0]==0
    if early_length:
        # Channel 4 is idle. Only its count can be set before admission.
        # Set VMADD after beam admission and read data only after ready.
        c.emit(0xc2,0x20)
        m(0xa9,len(runs[0][2]));m(0x8d,0x4345)
        c.emit(0xe2,0x20)
    c.label("tile_ready")
    check_live("supply_live")
    # For groups, sample the beam while the tile generator finishes.
    # A negative status discards the permit and goes back through STOP.
    beam_first=beam_first and group_blank and len(runs)>=5
    # A lone tile run and final OAM run need no permit flag or fallback
    # branches. Admit both against one conservative beam cutoff. Retain
    # check_live immediately before *each* DMA and before publication.
    pair_limit=None
    if paired_side and reuse_channel and [x[0] for x in runs]==[0,2]:
        work=8*sum(len(buf) for _,_,buf in runs)+416*2+640
        cutoff=245-(work+1323)//1324
        if cutoff>225:
            pair_limit=cutoff
    # A map latched by line 226 costs at most 512*8 clocks plus
    # 1024 for admission, setup, resync, JSL and the first ready test.
    # Allow four whole lines at 1320 usable clocks plus the sampled
    # line. Reuse only when the pair cutoff admits line 231 as well.
    carry_pair=(map_permit and gap_pair and fast_side and
                pair_limit is not None and pair_limit>=232)
    if not beam_first:
        m(0xad,0x606e)
        if carry_pair:
            c.branch(0xd0,"first_hit")
            c.label("retry_pair")
            c.emit(0x38)  # SEC. Even a single miss discards the map permit.
            c.branch(0x80,"tile_ready")
            c.label("first_hit")
            c.branch(0x90,"checked_pair")
        else:
            c.branch(0xf0,"tile_ready")
    # For fewer than five transfers the added beam test takes more WRAM code
    # than channel reuse saves. Keep the smaller per-transfer admission path.
    group_blank=group_blank and len(runs)>=5
    if group_blank:
        if not reuse_channel:
            raise ValueError("blank group budget requires channel reuse")
        kinds=[kind for kind,_,_ in runs]
        if kinds!=sorted(kinds) or kinds.count(1)>1 or kinds.count(2)>1:
            raise ValueError("expected tiles followed by at most one palette and one OAM transfer")
        # All accepted runs use incrementing A-bus DMA with a maximum of
        # eight clocks per byte. Charge setup/STOP/branch/init, DMA alignment,
        # a 40-clock refresh each line and one entire line for beam sampling.
        # The group finishes before line 245, leaving the final public poll.
        # A steady tile needs at most 41 CPU cycles plus DMA alignment.
        # The 640 fixed clocks cover initial A-address/bank, the two possible
        # port changes, the admission branch and return to the public poll.
        work=8*sum(len(data) for _,_,data in runs)+416*len(runs)+640
        latest=244-(work+1323)//1324
        c.emit(0x64,0x5b)  # STZ temporary group permit, eight-bit accumulator
        if latest>=225:
            for reg in (0x213f,0x2137,0x213d):m(0xad,reg)
            c.emit(0x85,0x58);m(0xad,0x213d);c.emit(0x29,1)
            c.branch(0xd0,"individual");c.emit(0xa5,0x58,0xc9,225)
            c.branch(0x90,"individual");c.emit(0xc9,latest+1)
            c.branch(0xb0,"individual");c.emit(0xe6,0x5b);c.label("individual")
    if beam_first and not (early_length and late_status):
        m(0xad,0x606e)
        c.branch(0xf0,"tile_ready")
    src=0xa000
    visible_start=next((i for i,r in enumerate(runs) if r[0]!=0),len(runs))
    for i,(kind,addr,data) in enumerate(runs):
        assert addr%2==0 and len(data)%2==0 and len(data)<=2048
        # Reserve enough scanlines for the transfer, register setup and refresh.
        reserve=len(data) if kind==0 else sum(len(r[2]) for r in runs[i:])
        limit=245-(8*reserve+1363)//1364-(1 if kind==0 else 2)
        if (visible_budget and reuse_channel and kind==2 and i==visible_start
                and i==len(runs)-1 and 0<len(data) and addr+len(data)<=544):
            # One OAM tail, no palette still to publish. Bound the instructions
            # from the beam latch through MDMA, return, STOP and public latch.
            # The longest emitted path needs at most 106 CPU cycles (<=848
            # master clocks) plus 32 clocks of DMA startup/channel/resync.
            # Reserve 1,024 master clocks for CPU/setup/alignment and charge
            # DMA at 8 per byte. Each complete subsequent line gives at least
            # 1,320 usable clocks after refresh (including the short line).
            # Discount the sampled line completely. The next public sample
            # must still be on line 245 at the latest.
            complete_lines=(1024+8*reserve+1319)//1320
            limit=246-complete_lines
        poll=f"poll{i}"
        if pair_limit is not None:
            limit=min(limit,pair_limit)
        if i<=visible_start and (pair_limit is None or i==0):
            if group_blank:
                c.emit(0xa5,0x5b);c.branch(0xd0,f"admitted{i}")
            if gap_pair and pair_limit is not None and fast_side and i==0:
                # A failed beam test returns to STOP + tile_ready. The
                # positive path still checks STOP immediately before MDMA.
                poll="retry_pair" if carry_pair else "tile_ready"
            else:
                c.label(poll)
                check_live(f"blank_live{i}")
            m(0xad,0x213f);m(0xad,0x2137);m(0xad,0x213d)
            if fast_side:
                # STAT78 resets the read latch on every iteration. Even
                # line 312 wraps to 56, outside the admitted low-byte band.
                assert 225 < limit <= 246
            else:
                c.emit(0x85,0x58)
                m(0xad,0x213d)
                c.emit(0x29,1);c.branch(0xd0,poll)
                c.emit(0xa5,0x58)
            c.emit(0xc9,225);c.branch(0x90,poll)
            c.emit(0xc9,limit);c.branch(0xb0,poll)
            if carry_pair:
                assert i==0 and pair_limit is not None and limit>=232
                c.label("checked_pair")
            if group_blank:c.label(f"admitted{i}")
        if kind==1:
            c.store(0x2121,addr//2)
        c.emit(0xc2,0x20)
        # Channel 4 increments its A-address across contiguous payloads.
        # A bank, mode or target change is programmed before the next strobe.
        regs=[]
        if not reuse_channel or i==0 or kind!=runs[i-1][0]:
            if not (prime and i==0 and kind==0):
                regs.append((0x4340,(0x1801,0x2200,0x0400)[kind]))
        if not prime and (not reuse_channel or i==0):
            regs.append((0x4342,src))
        # A completed preceding DMA has cleared both DAS bytes. Program
        # the low byte last after SEP if this paired OAM fits in one byte.
        short_tail=gap_pair and pair_limit is not None and i==1 and 0<len(data)<256
        if not short_tail and not (early_length and i==0):
            regs.append((0x4345,len(data)))
        if kind!=1:
            regs.append((0x2116 if kind==0 else 0x2102,addr//2))
        for reg,value in regs:
            if zero_address and reg in (0x2116,0x2102) and value==0:
                # REP #$20 above. Write both destination bytes with STZ.
                m(0x9c,reg)
            else:
                m(0xa9,value);m(0x8d,reg)
        c.emit(0xe2,0x20)
        if short_tail:c.store(0x4345,len(data))
        if not prime and (not reuse_channel or i==0):c.store(0x4344,0x7e)
        if early_length and late_status and i==0:
            # Set VMADD only inside the admitted blank. A miss rechecks
            # STOP and the beam. No data is read before acceptance.
            m(0xad,0x606e)
            c.branch(0xf0,"tile_ready")
        check_live(f"dma_live{i}");c.store(0x420b,16)
        src+=len(data)
    if reuse_pair:
        # Only a tile/OAM pair has a single beam check with a budget
        # through publication. Carry the permit across RTL. Every STOP
        # still returns C clear, and the caller tests STOP after RTL.
        c.emit(0x38 if pair_limit is not None else 0x18)
    c.emit(0x6b)
    binary=c.finish()
    assert src<=0x10000 and len(binary)<0x1800
    return binary


def run(a):
    a.out.mkdir()
    tiles=payload(a.tiles/"tiles.txt")
    reports={}
    for lead in (6,24):
        ready={}
        for r in (a.tiles/f"ready{lead}.txt").read_text().splitlines():
            g,kind,slot,ticks,requests,core=map(int,r.split());ready[g]=ticks
        for enabled in ((False,True) if a.mode=="ok" else (True,)):
            dst=a.out/f"{'board' if enabled else 'control'}-{lead}"
            dst.mkdir()
            image,entry=maps.image(39,enabled,fixed_control=True,board_window=enabled,side_dma=True,live_map=bool(a.live_source))
            with tempfile.TemporaryDirectory(prefix="side1183-") as tmp:
                wd=Path(tmp)
                scan=a.empty_scan if enabled else a.control_scan
                maps.vectors(a.inputs,wd/"pages.bin",json.loads(scan.read_bytes()),enabled)
                old=(a.inputs/"frame906.metadata").read_bytes()
                with (wd/"side.bin").open("wb") as f:
                    f.write(old[4096:5152])
                    for g in range(907,976):
                        new=(a.inputs/f"frame{g}.metadata").read_bytes()
                        runs=transfers(g,tiles.get(g,[]),old,new,a.palette_refresh)
                        binary=routine(runs)
                        f.write(struct.pack("<IHH",ready.get(g,0),len(binary),len(runs))+binary)
                        for k,addr,data in runs:
                            f.write(struct.pack("<BHH",k,addr,len(data))+data)
                        f.write(new[4096:5152])
                        old=new
                if a.live_source:
                    shutil.copyfile(a.live_source,wd/"source.bin")
                    shutil.copyfile(a.live_source.with_name("cold.bin"),wd/"cold.bin")
                    shutil.copy(maps.LUA.with_name("map_source1184.lua"),wd/"source.lua")
                for filename,alias in (("map_readback1182.lua","verify.lua"),("map_side1183.lua","side.lua")):
                    shutil.copy(maps.LUA.with_name(filename),wd/alias)
                (wd/"maps.sfc").write_bytes(image)
                fields=dict(LIVE_MAP=str(bool(a.live_source)).lower(),SIDE="true",BASE=json.dumps(wd.as_posix()+"/"),ENTRY=entry,LEAD=lead,
                            BOARD=str(enabled).lower(),EMPTY=str(enabled).lower(),MODE=json.dumps(a.mode))
                (wd/"test.lua").write_text("".join(f"local {k}={v}\n" for k,v in fields.items())+maps.LUA.read_text(),encoding="utf8")
                with (dst/"mesen.log").open("wb") as f:
                    p=subprocess.run([a.mesen,"--testRunner",wd/"test.lua",wd/"maps.sfc","--timeout=90",
                       "--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                       "--debug.scriptWindow.allowIoOsAccess=true"],cwd=wd,stdout=f,stderr=subprocess.STDOUT,
                       timeout=110,env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                for name in ("events","error","source.txt","source_wire.txt","traffic.txt","readback.txt","board_bus.txt","sides.txt"):
                    if (wd/name).exists(): shutil.copy(wd/name,dst/name)
                if (dst/"error").exists(): raise ValueError((dst/"error").read_text())
                assert p.returncode==0
                rows=[list(map(int,r.split())) for r in (dst/"events").read_text().splitlines()]
                assert [r[0] for r in rows]==list(range(907,976))
                reports[dst.name]=rows
    (a.out/"series.json").write_text(json.dumps(reports))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","inputs","empty-scan","control-scan","tiles","mesen"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--live-source",type=Path)
    p.add_argument("--palette-refresh",action="store_true")
    p.add_argument("--mode",choices=("ok","prior","vram","stop","stopside"),default="ok")
    run(p.parse_args())
