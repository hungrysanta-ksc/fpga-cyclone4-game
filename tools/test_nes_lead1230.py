# SPDX-License-Identifier: MIT
"""Bind the foreground sender to the 1230 Mesen accesses and full board inputs."""
import test_nes_gap1228 as prior
from replay_nes_lead1230 import ROOT

ELF=ROOT/"link01/candidate/image.elf"

if __name__=="__main__":
    prior.ROOT=ROOT
    prior.ELF=ELF
    prior.run()
