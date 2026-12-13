# SPDX-License-Identifier: MIT
"""Supplement recorded maps with one run on each half, up to one word over budget."""
import argparse
from pathlib import Path


def main(directory):
    directory.mkdir()
    banks=[bytearray(4096),bytearray(4096)]
    for g in range(905,976):
        page=banks[g%2]
        if g>=907:
            words=(1,4,5,16,37,38,39)[(g-907)%7]
            # Touch the last word in both 24-row regions, on both banks.
            for end in (1536,3584):
                for i in range(end-words*2,end,2):
                    page[i]^=0xff
        (directory/f"frame{g}.metadata").write_bytes(page)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    main(parser.parse_args().directory)
