# SPDX-License-Identifier: MIT
"""Test the split-plane BG descriptor at the MMC5 battle boundary."""
import json
from unittest.mock import patch
from prepare_cart1450 import OUT, ARM, MODES
import battle1450
import replay_fps1432 as cpu


def replay():
    root=OUT/'battle/shared'
    pix=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(root/'dqk-pins.txt').read_bytes().splitlines())
              if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    parts=cpu.fields('dqk',OUT=root,edition=1338)
    assert len(pix)==57344 and len(parts[3])==1
    # State contains 1024 bytes of ExRAM before the CHR-RAM payload.
    pattern=bytes(battle1450.native()[1800:9992])
    video=cpu.video
    upload=video.upload
    decode=video.decode
    reports=[]
    def mixed(trace,bank,oam,cgram,pattern):
        compact={}
        for slot,(desc,tags) in decode(trace).items():
            if desc[0]&128:
                compact[slot]=(desc,tags)
                continue
            # decode() strips the two generation bytes. Use the actual 16
            # E9 requests in low/high order, including any alternate low tag.
            assert desc[0]==0 and desc[6]==255 and desc[13]==1 and len(tags)==16
            select=int.from_bytes(desc[7:13],'little')
            image=bytearray(16)
            for i,tag in enumerate(tags):
                image[(i&1)*8+i//2]=pattern[tag*16+8*(i&1)+((select>>(3*i))&7)]
            bank[0][slot]=bytes(image)
            extended.append(slot)
        with patch.object(video,'decode',return_value=compact):
            return upload(trace,bank,oam,cgram,pattern)
    for mode in MODES:
        extended=[]
        m=cpu.Trial(ARM,mode,cpu.layout(ARM,mode))
        with patch.object(video,'upload',mixed):
            report=cpu.play(m,0x84,[(parts,pattern,pix)]*3,False,dirty_pages=[255,0,0])
        assert extended
        report['full_descriptor_count']=len(extended)
        reports.append(report)
        print(mode,report)
    assert reports[0]==reports[1]
    (root/'display.json').write_text(json.dumps(reports[0]))


if __name__=='__main__':
    replay()
