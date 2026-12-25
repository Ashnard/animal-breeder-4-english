"""Bank FF proportional renderer and page linker for the game's 16-bit text stream."""
from font import COLUMNS,glyph,record,width
import struct

COMPOSE=0x6600
# Calls that print a name straight from WRAM: (file offset of LD DE, box).
NAME_CALLS=((0x8298,1),(0x29866,1),(0x542A3,0),(0x5848D,10),(0x58531,11),(0x5C1A5,1))

def word(x):
    return struct.pack('<H',x)

def glyph_table():
    """The shared 8-byte glyph records for every proportional character."""
    return b''.join(record(glyph(c)) for c in COLUMNS)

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
    emit('af ea fb c1')          # native cells keep the 8px grid
    emit('2e 00 c3 00 2c')       # native loop branches back to $2c00
    mark('vwf')
    # C1FB holds the blank pixels left after the previous text on this line.
    # Move this tile that far left, stepping back a cell when it is 8 or more.
    emit('fa ca c1 b7')          # column 0 always starts flush
    jr('28','flush')
    emit('fa fb c1 fe 08')
    jr('38','flush')
    emit('d6 08 21 ca c1 35 f5 7b d6 10 5f 30 01 15 f1')
    mark('flush')
    emit('ea fb c1')
    emit('d5 21 00 00 e5 e5 e5 e5') # save DE and allocate eight zero rows
    emit('0a 03 5f')             # E = signed origin of first glyph
    mark('next')
    emit('0a 03 6f 0a 03 67 b7') # HL = next glyph address or null
    jr('28','copy')
    emit('c5 7e e6 0f 57')       # save cursor, D = advance (low nibble)
    emit('e5 f8 04 44 4d e1')    # BC = buffer
    emit('2a e6 f0')             # the high nibble is the accent row
    jr('18','loaded')
    mark('row')
    emit('2a')                   # read row
    mark('loaded')
    emit('d5 cb 7b')             # save DE, bit 7,e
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
    emit('3e 08 93 30 01 af 57') # D = blank pixels after the last glyph
    emit('21 fb c1 7e 4f 82 77') # C = shift for this tile, add D for the next
    emit('f8 08 2a 56 5f 79 b7') # restore DE
    jr('20','shifted')
    emit('f8 00 06 08')          # HL = buffer
    mark('write')
    emit('2a cd cc 1d 12 13 cd cc 1d 12 13 05') # store both planes in HBlank
    jr('20','write')
    mark('done')
    emit('e8 0a c3 10 2c')       # balance stack, rejoin bank restore

    mark('shifted')              # OR the first C columns into the previous tile
    emit('d5 7b d6 10 5f 30 01 15 f8 02 06 08')
    mark('spill')
    emit('2a c5 e5 6f 26 00')
    mark('spill_bit')
    emit('29 0d')
    jr('20','spill_bit')
    emit('44 e1')                # B = pixels that belong to the previous tile
    emit('cd cc 1d 1a b0 cd cc 1d 12 13'*2)
    emit('c1 05')
    jr('20','spill')
    emit('d1 f8 00 06 08')
    mark('rest')
    emit('2a c5')
    mark('rest_bit')
    emit('cb 27 0d')
    jr('20','rest_bit')
    emit('c1 cd cc 1d 12 13 cd cc 1d 12 13 05')
    jr('20','rest')
    jr('18','done')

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

    # Names live in WRAM as native letter codes. compose() in bank FF turns
    # them into proportional records; carry means it cannot (kana, items).
    mark('name_c0')              # player, control C0
    emit('01 4f 29 21 0e d0')
    jr('18','name')
    mark('name_d0')              # pet, control D0
    emit('01 15 29 21 bc d0')
    jr('18','name')
    mark('name_50')              # copied text, control 50
    emit('01 b1 2b 21 e4 c1')
    mark('name')
    emit('c5')                   # native resume address
    jp('cd','compose')
    jr('38','name_native')
    jr('28','name_end')
    emit('cd 90 2c')             # DE = destination, BC = record
    jp('c3','vwf')
    mark('name_native')
    jp('cd','unbank')
    emit('d1 e5 fa ce c1 f5 d5 c9') # replay the displaced instructions
    mark('name_end')
    jp('cd','unbank')
    emit('d1 c3 33 29')

    # Control 60: the number C1D6 as text, without its leading spaces. It is
    # written at C1D9, just ahead of the record that replaces it, so the byte
    # it borrows from C1E4 is put back.
    mark('number')
    emit('fa d6 c1 5f fa d7 c1 57 01 d9 c1 fa e4 c1 67 e5 cd 5a 2d 21 d9 c1')
    mark('blank')
    emit('2a b6 23')
    jr('28','blank')
    emit('2b 2b')
    jp('cd','compose')
    emit('e1 f5 7c ea e4 c1 f1 e5')
    jr('28','name_end')
    emit('cd 90 2c')
    jp('c3','vwf')

    # Streams that are only a name in WRAM are called with bank FE.
    mark('direct')
    emit('c5 fa cd c1 b7')       # states 10+ are word pairs in progress
    jp('c2','pair')
    emit('fa cc c1 fe fe')
    jr('20','not_direct')
    emit('60 69')
    jp('cd','compose')
    jr('38','direct_native')
    jr('28','direct_end')
    emit('e5 cd 90 2c')
    jp('c3','vwf')
    mark('direct_native')
    jp('cd','unbank')
    emit('af ea cc c1')
    mark('not_direct')
    emit('c3 c7 28')
    mark('direct_end')
    jp('cd','unbank')
    emit('c1 c3 3e 2c')

    # Control A0nn: pair nn of the table after this code, feminine form when
    # the player is a girl and masculine when a boy. C1CD = 10+nn meanwhile.
    mark('first_pair')
    emit('7b c6 10 ea cd c1')
    mark('pair')
    emit('e5 fa cd c1 d6 10 87 4f fa 1c d0 b7 28 01 0c 06 00') # C = 2*nn + boy
    emit('21')
    table=len(code); emit('00 00')
    emit('09 09 2a 66 6f fa ce c1 87 4f 09 fa ce c1 3c ea ce c1 c3 d7 2a')

    mark('compose')
    emit('cd 29 22 3e ff ea 35 c6 ea 00 20 af ea 00 30')
    emit('c3')
    code.extend(struct.pack('<H',COMPOSE))
    mark('unbank')
    emit('fa 36 c6 06 00 4f c5 cd 13 22 e8 02 cd 4d 22 c9')

    labels['pairs']=(0x3cd0+len(code)+15)&~15
    code[table:table+2]=struct.pack('<H',labels['pairs'])
    for (kind,pos),target in fixes.items():
        delta=labels[target]-(pos+1 if kind=='jr' else pos+2)
        if kind=='jr':
            if not -128<=delta<=127: raise ValueError((target,delta))
            code[pos]=delta&255
        else:
            code[pos:pos+2]=struct.pack('<H',0x3cd0+labels[target])
    return bytes(code),labels

NAME_CODES={0x00:' ',0x11:'ñ',0x1D:'-',0x27:'☆',0x114:'♡',
    **{0x2A+i:c for i,c in enumerate('0123456789')},
    **{0x34+i:c for i,c in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')}}

def compose():
    """Bank FF routine: HL = native words ending F000, C1CE = tile number.

    Returns carry for text that must stay native, zero past the last tile, or
    BC = a renderer record in C1D8 with C1CE advanced.
    """
    index={c:i for i,c in enumerate(COLUMNS)}
    code=bytearray(); labels={}; fixes={}
    def emit(s): code.extend(bytes.fromhex(s))
    def mark(s): labels[s]=COMPOSE+len(code)
    def jr(op,s): emit(op); fixes[len(code)]=(s,1); emit('00')
    def call(s): emit('cd'); fixes[len(code)]=(s,2); emit('00 00')
    emit('2a b6 2b 37 c8')       # leading space: a right-aligned number
    emit('e5 16 00')             # D = total width
    mark('measure')
    call('letter')
    jr('38','native')
    emit('fe fe')
    jr('28','measured')
    call('glyph')
    emit('82 57')
    jr('18','measure')
    mark('native')
    emit('e1 c9')
    mark('measured')
    emit('e1 fa ce c1 87 87 87 5f ba')
    jr('38','inside')
    emit('af c9')
    mark('inside')
    emit('fa ce c1 3c ea ce c1 af 93 57 1e d9') # D = x in this tile, E = output
    mark('next')
    call('letter')
    emit('fe fe')
    jr('28','finish')
    call('glyph')
    emit('82 f5 cb 7f')          # keep the next x
    jr('20','skip')
    emit('b7')
    jr('28','skip')
    emit('3d')
    jr('20','keep')
    emit('23 7e 2b fe f0')       # only its blank column shows: keep if last
    jr('20','skip')
    mark('keep')
    emit('cb 7a')
    jr('20','visible')
    emit('7a fe 08')
    jr('30','beyond')
    mark('visible')
    emit('7b fe d9')
    jr('20','store')
    emit('7a ea d8 c1')
    mark('store')
    emit('e5 26 c1 6b 71 2c 70 2c 5d e1')
    mark('skip')
    emit('f1 57')
    jr('18','next')
    mark('beyond')
    emit('f1')
    mark('finish')
    emit('26 c1 6b af 22 77 01 d8 c1 3c c9')
    mark('letter')               # A = glyph number, FE at the end, or carry
    emit('2a 4f 2a fe f0')
    jr('20','high')
    emit('3e fe b7 c9')
    mark('high')
    emit('b7')
    jr('28','low')
    emit('3d')
    jr('20','bad')
    emit('79 fe 14')
    jr('20','bad')
    emit(f'3e {index["♡"]:02x} b7 c9')
    mark('low')
    emit('79 fe 68')
    jr('30','bad')
    emit('e5 21')
    fixes[len(code)]=('codes',2); emit('00 00')
    emit('06 00 09 7e e1 fe ff')
    jr('28','bad')
    emit('b7 c9')
    mark('bad')
    emit('37 c9')
    mark('glyph')                # BC = glyph record, A = advance
    emit('e5 6f 26 00 29 29 29 01 00 62 09 44 4d 7e e6 0f e1 c9')
    mark('codes')
    code.extend(index[NAME_CODES[i]] if i in NAME_CODES else 255 for i in range(0x68))
    for pos,(s,n) in fixes.items():
        if n==1:
            delta=labels[s]-(COMPOSE+pos+1)
            assert -128<=delta<=127,s
            code[pos]=delta&255
        else: code[pos:pos+2]=struct.pack('<H',labels[s])
    return bytes(code)

def renderer():
    return program()[0]

def install(put,src,pages):
    code,labels=program()
    put(0x2bfd,bytes.fromhex('c3 d0 3c'),bytes.fromhex('c1 2e 00'))
    stub=0x3cd0+labels['stub']
    put(0x2bdd,bytes([0xc3,stub&255,stub>>8]),bytes.fromhex('e5 42 4b'))
    put(0x3cd0,code)
    for at,name,old in [(0x294a,'name_c0','e5 fa ce'),(0x2910,'name_d0','e5 fa ce'),
                        (0x2bac,'name_50','e5 fa ce'),(0x2b5c,'number','e5 fa ce'),(0x28c3,'direct','c5 fa cc'),(0x2ab7,'first_pair','3e 06 ea')]:
        put(at,b'\xc3'+word(0x3cd0+labels[name]),bytes.fromhex(old))
    for at,box in NAME_CALLS:
        assert src[at]==0x11 and src[at+2:at+6]==bytes([box,0xcd,0x45,0x28]),hex(at)
        put(at+1,b'\xfe')
    routine=compose()
    put(0x3f8000+COMPOSE,routine,bytes(len(routine)))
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
