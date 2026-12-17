# SPDX-License-Identifier: MIT
"""Run the paired SPI1 test with segmented output and direct OBJ receive."""
from pathlib import Path
import measure_nes_bus1174 as bus
from measure_nes_bus1174 import pair, master, ROOT, ack_bus

DRIVER=ROOT/"tools/nes_stream1175.h"


def init(a,path):
    a.stream1175=True
    return bus.init(a,path)


def measure(a,arm,f,cap,prior,irq,delay,stall=2,latency=0):
    return bus.measure(a,arm,f,cap,prior,irq,delay,stall,latency)


if __name__=="__main__":
    bus.run(init,measure)
