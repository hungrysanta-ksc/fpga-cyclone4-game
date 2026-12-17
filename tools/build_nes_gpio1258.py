# SPDX-License-Identifier: MIT
"""Rejected control only. Shorten both countdowns without touching STOP, active frames or DMA."""
from build_nes_pace1254 import IDLE,idle

def pace(image):
    rom=bytearray(image)
    old=idle()
    assert old.count(bytes.fromhex("a22000"))==2
    new=old.replace(bytes.fromhex("a22000"),bytes.fromhex("a21000"))
    at=IDLE-0x8000
    assert rom[at:at+len(old)]==old
    rom[at:at+len(old)]=new
    return rom
