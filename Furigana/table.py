"""Generate exact-match display substitutions. All game text stays on this PC."""
from bgi import *
import json, re, subprocess, collections

def lines():
    for name,packed in arc('data01000').items():
        if not name.startswith('_'): continue
        data=unpack(packed)
        if len(data)<40 or u32(data,32)!=0x7f:continue
        end=u32(data,36)
        for pc in range(8,end,4):
            if u32(data,pc)!=0x166 or u32(data,pc-8)!=3:continue
            start=u32(data,pc-4)
            if not end<=start<len(data):continue
            text=data[start:data.index(b'\0',start)].decode('cp932')
            yield text.removesuffix('@')

def make_table():
    source=list(lines())
    unique=sorted(set(source))
    if len(source)!=4998:raise ValueError('Unexpected scenario version')
    worker=subprocess.run(['node',str(BASE/'readings.cjs')],input=json.dumps(unique).encode(),
                          stdout=subprocess.PIPE,check=True)
    annotated=json.loads(worker.stdout.decode('utf8'))
    groups=collections.defaultdict(bytearray)
    spans=0
    records=0
    for original,marked in zip(unique,annotated,strict=True):
        if original==marked:continue
        if re.sub(r'<r [ぁ-ゖー]+>|</r>', '',marked)!=original:raise ValueError('Source changed')
        if any(len(t.encode('cp932'))>=240 for t in re.findall('<r (.*?)>',marked)):raise ValueError('Reading too large')
        key=original.encode('cp932')
        value=marked.encode('cp932')
        if not 0<len(key)<256 or len(value)>900:raise ValueError('Line too large')
        groups[len(key)].extend(key+b'\0'+value+b'\0')
        spans+=marked.count('<r ')
        records+=1
    index=bytearray()
    body=bytearray()
    for n in range(256):
        block=groups[n]+b'\0'
        index+=p32(2048+len(body))+p32(len(block))
        body+=block
    high=max(map(len,groups.values()))+1
    print(f'{len(source)} dialogue calls, {len(unique)} distinct, {records} annotated, {spans} readings, max block {high}')
    return bytes(index+body),high
