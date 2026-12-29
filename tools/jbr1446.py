# SPDX-License-Identifier: MIT
"""Bound the worst shared ROM turnaround on JBR without changing valid samples."""
from pathlib import Path


def revise(board_path):
    source = Path(board_path) / 'rtl/nes.v'
    text = source.read_text()
    assert 'cart_ppu_ready && !exram_turn' in text
    assert '!cpu_window || cart_cpu_ready' in text
    assert text.count('reg [3:0] waited;') == 1
    source.write_bytes(text.replace('reg [3:0] waited;', '''// 1446 A pending read followed by a live CHR miss and PRG miss may
 // require three reader turns. Release on the first valid pair as before.
 // Keep a finite cap, the address checks and independent fault latches.
 reg [4:0] waited;''').encode())
