# SPDX-License-Identifier: MIT
"""The twelfth header identified by the local audit is horizontal MMC3."""
from pathlib import Path
from unittest.mock import patch
import json
from zlib import crc32
from cross_boards1356 import GAMES,CARTS,OUT
import streams_boards1331 as trace

ALL={**GAMES,'felix':('m4sh',0x80aff80f)}


def rom(key):
    if key=='felix':
        return next(p for p in (Path.home()/'Downloads/fixed1').glob('*.nes') if crc32(p.read_bytes())==ALL[key][1])
    from cross_boards1356 import origin
    return origin(key).rom(key)


if __name__=='__main__':
    with patch.multiple(trace,OUT=OUT,GAMES=ALL,CARTS=CARTS,rom=rom):
        result=trace.collect('felix')
        (OUT/'streams/report.json').write_text(json.dumps({'felix':result}))
        print(result['frames'],result['writes'])
