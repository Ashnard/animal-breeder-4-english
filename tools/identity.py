"""Repack the source art, font and opening script touched by this prototype without edits."""
import struct
from build import SOURCE,SIGN,check_rom
from font import encode,decode

def check():
    check_rom.check()
    src=SOURCE.read_bytes()
    result=bytearray(src)
    for start,rows,cols,stride in [(SIGN,6,6,16),(0x2d6d6,4,11,11),
                                  (0x2d9bf,4,16,16),(0x3fce4a,1,300,300)]:
        for j in range(rows):
            p=start+16*stride*j
            result[p:p+16*cols]=b''.join(encode(decode(src[i:i+16])) for i in range(p,p+16*cols,16))
    for p in range(0x3e4010,0x3e4038,10):
        addr,bank=struct.unpack_from('<HB',src,p)
        assert bank==0xf9 and 0x4000<=addr<0x8000
        struct.pack_into('<HB',result,p,addr,bank)
        off=bank*16384+addr-0x4000
        end=0x3e0000+int.from_bytes(src[p+10:p+12],'little')
        words=struct.unpack(f'<{(end-off)//2}H',src[off:end])
        assert words[-1]==0xf000
        result[off:end]=b''.join(struct.pack('<H',x) for x in words)
    assert bytes(result)==src
    print('PASS: graphics, native font and opening page repack is byte-identical')
if __name__=='__main__': check()
