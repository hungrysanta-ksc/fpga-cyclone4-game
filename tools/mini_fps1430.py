# SPDX-License-Identifier: MIT
"""Build the flash-only nibble table for the embedded mini FPGA image."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

MINI = '9ae79c3028391063338d42ae16b19acf48d0d80858939b015ef6481f55cbefe9'
SERIAL = '0e4bf2c41c90b39fcea896a71af41a5094de835343a1780e8c98c00247642fe8'


def serial(raw):
    # 1429 rle_mem_getc sets EOF while reading the final sentinel.
    stream=iter(raw)
    out=bytearray()
    while True:
        b=next(stream)
        value=next(stream) if b in (91,119,155) else b
        n=next(stream) if b in (91,119) else 1
        if b==119:
            n |= next(stream)<<8
        if not n:
            raise ValueError('invalid mini run')
        out.extend(bytes([value])*n)
        if len(out)>=153544:
            break
    if bytes(stream)!=b'\xff' or len(out)!=153544 or sha256(out).hexdigest()!=SERIAL:
        raise ValueError('mini wire data mismatch')
    return bytes(out)


def pack(data):
    table=bytes(k for k,_ in Counter(data).most_common(90))
    rank={v:i for i,v in enumerate(table)}
    buf=bytearray()
    for b in data:
        i=rank.get(b,90)
        if i<10:
            buf.append(i)
        elif i<90:
            buf.extend((10+(i-10)//16,(i-10)%16))
        else:
            buf.extend((15,b>>4,b&15))
    count=len(buf)
    if count&1:
        buf.append(0)
    return table,bytes(lo|(hi<<4) for lo,hi in zip(buf[::2],buf[1::2],strict=True)),count


def unpack(table,packed,count):
    it=iter((packed[i>>1]>>(4*(i&1)))&15 for i in range(count))
    for code in it:
        if code<10:
            yield table[code]
        elif code<15:
            yield table[10+(code-10)*16+next(it)]
        else:
            yield next(it)*16+next(it)


def array(name,data):
    rows=[','.join(map(str,data[i:i+20])) for i in range(0,len(data),20)]
    return 'static const uint8_t '+name+'[] = {\n'+',\n'.join(rows)+'\n};\n'


def generate(source,output):
    raw=source.read_bytes()
    if sha256(raw).hexdigest()!=MINI:
        raise ValueError('review changed mini source before repacking')
    serial(raw)
    table,packed,count=pack(raw[:-1])
    if bytes(unpack(table,packed,count))!=raw[:-1]:
        raise ValueError('mini codec mismatch')
    header=f'#define MINI_NIBBLES {count}u\n#define MINI_RLE_SIZE {len(raw)}\n'
    header+=array('mini_table',table)+array('mini_packed',packed)
    output.write_bytes(header.encode())


if __name__=='__main__':
    generate(Path(sys.argv[1]),Path(sys.argv[2]))
