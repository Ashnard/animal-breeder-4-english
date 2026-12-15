from pathlib import Path
from PIL import Image
import sys
def decode(data):
    return bytes(((a>>i)&1)+2*((b>>i)&1) for a,b in zip(data[::2],data[1::2]) for i in reversed(range(8)))
def atlas(data,cols=32):
    im=Image.new('L',(8*cols,8*((len(data)//16+cols-1)//cols)))
    for j in range(len(data)//16):
        t=Image.frombytes('L',(8,8),decode(data[j*16:j*16+16]))
        im.paste(t,(8*(j%cols),8*(j//cols)))
    return im.point(lambda i:255-85*i)
if __name__=='__main__':
    rom=next(Path('rom').glob('*.gbc')).read_bytes()
    for f in sys.argv[1:]:
        v=Path(f).read_bytes()
        atlas(v).save(f+'.png')
        for row in range(18):
            o=0x1800+row*32
            print(v[o:o+20].hex(' '),v[o+8192:o+8212].hex())
        for j in range(0,0x4000,256):
            p=rom.find(v[j:j+64])
            if p>0: print(hex(j),hex(p))
