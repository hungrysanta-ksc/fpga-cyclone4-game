# SPDX-License-Identifier: MIT
"""Reassemble only the checked comparison loop in a copy of the routed project."""
import json
import os
from pathlib import Path
import re
import shutil
from prepare_fps1435 import ROUTED, RTL, TREE
from assemble_ff3_1050 import assemble, sha
from package_boards1311 import timing


def main():
    old=ROUTED/'fit'
    fit=RTL/'fit'
    source=RTL/TREE
    rom='sink-program.hex'
    assert sha(source/rom)==sha(RTL/'client'/rom)
    def digest(root):
        return {p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}
    before,after=digest(old/'inputs'),digest(source)
    assert before.keys()==after.keys() and [k for k in before if before[k]!=after[k]]==[rom]
    job=re.search(r'ff3-fit-[0-9a-f]{32}',(old/'map.log').read_text(errors='replace'))[0]
    base=Path(os.environ['TEMP'])/job
    assert sha(base/rom)==before[rom]
    assemble(base,RTL,old,Path('C:/altera_lite/25.1std/quartus/bin64'))
    # The assembler checks the complete RAM before/after and verifies that
    # the routed database's pin, placement and timing reports never changed.
    fit.mkdir()
    shutil.copytree(source,fit/'inputs')
    for name in ('board.fit.summary','board.fit.rpt','board.sta.summary','board.sta.rpt','board.map.rpt','board.map.summary'):
        assert sha(base/'output_files'/name)==sha(old/name)
        shutil.copyfile(old/name,fit/name)
    for name in ('io.tsv','sram.tsv'):
        shutil.copyfile(old/name,fit/name)
    for name in ('board.rbf','board.sof'):
        shutil.copyfile(RTL/'route'/name,fit/name)
    assert timing(fit)==timing(old)
    (RTL/'rom.json').write_text(json.dumps(dict(previous=before[rom],selected=after[rom],
        routed_rbf=sha(old/'board.rbf'),updated_rbf=sha(fit/'board.rbf'),
        matching_non_rom_inputs=len(after)-1),indent=2)+'\n')


if __name__=='__main__':
    main()
