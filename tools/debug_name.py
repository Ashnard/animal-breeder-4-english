"""Cold-boot diagnostic only. Substitute the second name handler for player creation."""
from build import OUT,ROOT
def make():
    data=bytearray(OUT.read_bytes())
    for offset,target in [(0x2c000,0x4090),(0x2c175,0x41a0)]:
        assert data[offset:offset+4]==bytes.fromhex('f5 c5 d5 e5')
        data[offset:offset+3]=bytes([0xc3,target&255,target>>8])
    data[0x14e:0x150]=bytes(2)
    data[0x14e:0x150]=(sum(data)&65535).to_bytes(2,'big')
    path=ROOT/'work/second.gbc'
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
    return path.relative_to(ROOT)
if __name__=='__main__': print(make())
