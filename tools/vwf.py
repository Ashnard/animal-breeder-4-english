"""Bank FF proportional renderer and page linker for the game's 16-bit text stream."""
from font import COLUMNS,glyph,width
import struct

def word(x):
    return struct.pack('<H',x)

def renderer():
    # LR35902. BC = address in font bank, DE = destination in VRAM bank 1.
    # Named relative branches keep the bytecode independent of its ROM0 location.
    code=bytearray()
    labels={}
    jumps={}
    def emit(s): code.extend(bytes.fromhex(s))
    def mark(s): labels[s]=len(code)
    def jr(op,s):
        emit(op)
        jumps[len(code)]=s
        emit('00')
    emit('c1 78 fe 8e')          # IDs $400+ address species descriptors
    jr('38','normal')
    # Switch the active font bank without disturbing the caller saved by $2229.
    emit('d6 4e 47 3e 07 ea 35 c6 ea 00 20')
    jr('18','vwf')
    mark('normal')
    emit('fe 6e')
    jr('30','vwf')
    emit('2e 00 c3 00 2c')       # native loop branches back to $2c00
    mark('vwf')
    emit('d5 21 00 00 e5 e5 e5 e5') # save DE and allocate eight zero rows
    emit('0a 03 5f')             # E = signed origin of first glyph
    mark('next')
    emit('0a 03 6f 0a 03 67 b7') # HL = next glyph address or null
    jr('28','copy')
    emit('c5 2a 57')             # save cursor, D = advance
    emit('e5 f8 05 44 4d e1')    # BC = buffer+1, row 0 stays blank
    mark('row')
    emit('2a d5 cb 7b')          # read row, save DE, bit 7,e
    jr('20','left')
    emit('1c')
    jr('18','test')
    mark('right')
    emit('cb 3f')                # srl a
    mark('test')
    emit('1d')
    jr('20','right')
    jr('18','blend')
    mark('left')
    emit('cb 27 1c')             # sla a / inc e
    jr('20','left')
    mark('blend')
    emit('5f 0a b3 02 03 d1')    # OR into buffer, restore advance and origin
    emit('7d e6 07')             # aligned records end at a multiple of 8
    jr('20','row')
    emit('c1 7b 82 5f fe 08')    # advance x by glyph width
    jr('38','next')
    mark('copy')
    emit('f8 08 2a 56 5f f8 00 06 08') # restore DE, HL = buffer
    mark('write')
    emit('2a cd cc 1d 12 13 cd cc 1d 12 13 05') # store both planes in HBlank
    jr('20','write')
    emit('e8 0a c3 10 2c')       # balance stack, rejoin bank restore
    for i,name in jumps.items():
        code[i:i+1]=struct.pack('b',labels[name]-i-1)
    return bytes(code)

def install(put,src,pages):
    put(0x2bfd,bytes.fromhex('c3 d0 3c'),bytes.fromhex('c1 2e 00'))
    put(0x3cd0,renderer())
    glyphs={c:0x6200+8*i for i,c in enumerate(COLUMNS)}
    put(0x3fe200,b''.join(map(glyph,glyphs)))
    records={}
    def line(s):
        if not s or width(s)>112: raise ValueError(f'{s!r}: {width(s)}px, limit 112')
        x=0
        starts=[]
        for c in s:
            starts.append((x,c))
            x+=glyph(c)[0]
        stream=bytearray()
        for left in range(0,width(s),8):
            parts=[(i,c) for i,c in starts if i<left+8 and i+glyph(c)[0]>left]
            record=bytes([(parts[0][0]-left)&255])+b''.join(word(glyphs[c]) for _,c in parts)
            assert len(record)<=14
            idx=records.setdefault(record,0x200+len(records))
            stream+=word(idx)
        return stream
    pos=0x7940
    for k,lines in enumerate(pages):
        assert 1<=len(lines)<=3
        page=bytearray()
        for i,s in enumerate(lines):
            if i and len(previous)<28: page+=word(0xe000)
            previous=line(s)
            page+=previous
        page+=word(0xf000)
        ptr=0x3e4010+k*10
        assert src[ptr-1]==3 and src[ptr+2]==0xf9
        put(ptr,word(pos))
        assert pos+len(page)<=0x8000
        put(0x3e0000+pos,page,bytes(len(page)))
        pos+=len(page)
    tiles=b''.join(r.ljust(16,b'\0') for r in records)
    assert len(tiles)<=0x8000-0x6e4a
    put(0x3fee4a,tiles)
    print(f'{len(pages)} pages / {len(records)} proportional tile records')
