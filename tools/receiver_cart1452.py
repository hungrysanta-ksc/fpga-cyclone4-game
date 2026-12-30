# SPDX-License-Identifier: MIT
"""Verify the exact fitted JBK 65816 and shared packed column receiver."""
from board_cart1452 import OUT,JAPAN
from unittest.mock import patch
from hashlib import sha256
import column_fps1435 as cpu
import json,sys

def check(name):
    program=OUT/'jbr/fit02/inputs/sink-program.hex'
    assert program.read_bytes()==(JAPAN/'sink-program.hex').read_bytes()==cpu.PROGRAM.read_bytes()
    with patch.multiple(cpu,PROGRAM=program,OUT=OUT/'receiver'):
        cpu.main(name)
    result=json.loads((OUT/f'receiver/{name}/result.json').read_bytes())
    assert sha256(bytes.fromhex(program.read_text())).hexdigest()==result['program_sha256']
    assert result['cases']['strip']['image_sha256']==result['cases']['dense']['image_sha256']
    print("PASS",len(result['cases']),"cases",flush=True)
if __name__=='__main__':check(sys.argv[1])
