"""Local BGI PackFile / DSC reader. Format references and attribution in README."""
from pathlib import Path
import struct
from functools import lru_cache
BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
def u32(d,i=0):return struct.unpack_from('<I',d,i)[0]
def p32(x):return struct.pack('<I',x)
def p16(x):return struct.pack('<H',x&65535)
def rel(d,i):return i+struct.unpack_from('<h',d,i+1)[0]
def masks(key):
    for _ in range(512):
        product=key*0x15a4e35
        yield (product>>16)&255
        key=(product+1)&0xffffffff
def unpack(d):
    if not d.startswith(b'DSC FORMAT 1.00\0'):return d
    key,size,count=struct.unpack_from('<III',d,16)
    lengths=[]
    for j,(v,mask) in enumerate(zip(d[32:544],masks(key))):
        depth=(v-mask)&255
        if depth:lengths.append((depth,j))
    tree={}
    prev=code=0
    for bits,sym in sorted(lengths):
        code<<=bits-prev
        tree[(1<<bits)+code]=sym
        code+=1
        prev=bits
    data=''.join(format(v,'08b') for v in d[544:])
    pos=0
    out=bytearray()
    for _ in range(count):
        k=1
        while k not in tree:
            k=2*k+(data[pos]=='1')
            pos+=1
        s=tree[k]
        if s<256:out.append(s)
        else:
            offset=int(data[pos:pos+12],2)+2
            pos+=12
            for _ in range(s-254):out.append(out[-offset])
    if len(out)!=size:raise ValueError('DSC length')
    return bytes(out)
def entries(data):
    if data[:12]!=b'PackFile    ':raise ValueError('PackFile')
    start=16+32*u32(data,12)
    for i in range(16,start,32):
        name=data[i:i+16].split(b'\0')[0].decode('ascii')
        a=start+u32(data,i+16)
        yield name,data[a:a+u32(data,i+20)]
@lru_cache(None)
def arc(file):
    return dict(entries((ROOT/(file+'.arc')).read_bytes()))
def bp(name):return unpack(arc('sysprg')[name+'._bp'])

def pack(raw,key):
    # A complete 8-bit literal tree needs no back references.
    table=bytes((mask+(8 if j<256 else 0))&255 for j,mask in enumerate(masks(key)))
    return b'DSC FORMAT 1.00\0'+struct.pack('<IIII',key,len(raw),len(raw),0)+table+raw

def rebuild(original,changes):
    header=bytearray(original[:16+32*u32(original,12)])
    payload=bytearray()
    old=dict(entries(original))
    if not changes.keys()<=old.keys():raise ValueError('Unknown script')
    for i,(name,raw) in enumerate(old.items()):
        if name in changes:raw=pack(changes[name],u32(raw,16))
        struct.pack_into('<II',header,32+i*32,len(payload),len(raw))
        payload+=raw
    result=bytes(header+payload)
    new=dict(entries(result))
    if old.keys()!=new.keys():raise ValueError('Archive directory')
    for name,raw in new.items():
        if name in changes:
            if unpack(raw)!=changes[name]:raise ValueError('DSC verification')
        elif raw!=old[name]:raise ValueError('Changed unrelated entry')
    return result
