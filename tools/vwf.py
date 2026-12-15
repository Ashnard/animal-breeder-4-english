"""Bank FF proportional renderer and page linker for the game's 16-bit text stream."""
from font import COLUMNS,glyph,width
import struct

def word(x):
    return struct.pack('<H',x)

def glyph_table():
    """The shared 8-byte glyph records for every proportional character."""
    return b''.join(map(glyph, COLUMNS))

def program():
    # LR35902. The old entry (2BFD) handles native, bank-FF and bank-7 species
    # glyphs. The new stub at 2BDD also accepts general descriptor words in
    # the form (descriptor_bank << 8) | slot, where slot is 0..255.
    code=bytearray()
    labels={}
    fixes={}
    def emit(s): code.extend(bytes.fromhex(s))
    def mark(s): labels[s]=len(code)
    def jr(op,s):
        emit(op)
        fixes[('jr',len(code))]=s
        emit('00')
    def jp(op,s):
        emit(op)
        fixes[('jp',len(code))]=s
        emit('00 00')
    mark('old_entry')
    emit('c1 78 fe 8e')          # IDs $400+ currently address species bank 7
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

    # Entry for general descriptor banks. BC holds (bank<<8)|slot and DE is
    # the VRAM destination. Each general bank contains 256 16-byte records at
    # 4000..4FFF and a copy of glyph_table() at 7D00.
    mark('general')
    emit('78 ea 35 c6 ea 00 20 af ea 00 30') # select descriptor bank
    emit('26 00 69 29 29 29 29')             # HL = slot * 16
    emit('01 00 40 09 44 4d')                # BC = 4000 + HL
    jp('c3','vwf')

    # Replacement for the normal-character path at 2BDD.
    mark('stub')
    emit('f5 7a fe 10')          # preserve AF; check high byte >= 10
    jr('38','old_path')
    emit('f1')                   # pop AF
    emit('d5 cd 90 2c c1')       # save word, compute VRAM destination, W->BC
    emit('e5 cd 29 22')          # save stream pointer, push bank history
    jp('c3','general')
    mark('old_path')
    emit('f1 e5 42 4b 1e 10 cd 43 1d')
    emit('c3 e5 2b')             # resume original path at 2BE5

    for (kind,pos),target in fixes.items():
        delta=labels[target]-(pos+1 if kind=='jr' else pos+2)
        if kind=='jr':
            if not -128<=delta<=127: raise ValueError((target,delta))
            code[pos]=delta&255
        else:
            code[pos:pos+2]=struct.pack('<H',0x3cd0+labels[target])
    return bytes(code),labels

def renderer():
    return program()[0]

def install(put,src,pages):
    code,labels=program()
    put(0x2bfd,bytes.fromhex('c3 d0 3c'),bytes.fromhex('c1 2e 00'))
    stub=0x3cd0+labels['stub']
    put(0x2bdd,bytes([0xc3,stub&255,stub>>8]),bytes.fromhex('e5 42 4b'))
    put(0x3cd0,code)
    glyphs={c:0x6200+8*i for i,c in enumerate(COLUMNS)}
    put(0x3fe200,glyph_table())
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
