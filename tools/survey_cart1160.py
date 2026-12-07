"""Capture logical CHR slot and Mesen's physical page for every pattern write."""
import survey_cart1159 as ref
from prepare_cart1160 import OUT
import struct

def checked(raw,crc,data):
    assert struct.unpack('<HHBBh',data[-8:])[:2]==(7212,0)
    assert len(data)%8==0
    return len(data)//8

if __name__=='__main__':
    ref.OUT=OUT
    ref.analyze=checked
    assert 'f,0x2007,p.address' in ref.LUA
    ref.LUA=ref.LUA.replace('f,0x2007,p.address','f,0x2000+(addr>>10),p.address')
    for tag,crc in [('z2',0xbc1f179e),('gaiden',0xf9970613)]:
        print(tag,ref.survey(tag,crc),flush=True)
