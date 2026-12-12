"""Generate BGI system program extensions for the 2011 build only."""
from bgi import *
from inspectbp import ins

def num(x):
    if 0<=x<128:return bytes((0,x))
    if 0<=x<=32767:return b'\x01'+p16(x)
    return b'\x02'+p32(x)
def var(x):return b'\x04'+p16(x)
load=b'\x08\x02'
# 09 pushes the assigned value back onto the operand stack. Use a
# one-element array write (0C) for side effects in generated code so a
# pending renderer argument cannot be displaced by an assignment.
set32=b'\x0c\x02\x01'
set8=b'\x0c\x00\x01'
put=b'\x0a\x02'
def get(x):return var(x)+load
def plus(n):return num(n)+b'\x20'
def hx(s):return bytes.fromhex(s)
MODE=b'Furigana\\mode.bin\0'
DB=b'Furigana\\readings.bin\0'

class Program:
    def __init__(self,name):
        self.orig=bp(name)
        self.base=ins(self.orig)
        self.d=bytearray(self.orig)
        self.refs=[]
        self.labels={}
        self.data={}
    def add(self,*args):
        for a in args:self.d.extend(a)
    def label(self,key):
        if key in self.labels:raise ValueError(key)
        self.labels[key]=len(self.d)
    def ref(self,dest,op=6):
        self.refs.append((len(self.d),dest))
        self.add(bytes([op,0,0]))
    def string(self,b):
        self.data[b]=b
        self.ref(b,5)
    def jump(self,dest,cond=None):
        self.ref(dest)
        self.add(b'\x14' if cond is None else bytes([21,cond]))
    def edit(self,at,old,new):
        if len(new)!=len(old) or self.d[at:at+len(old)]!=old:raise ValueError(f'Unexpected bytes at {at:x}')
        self.d[at:at+len(old)]=new
    def redirect(self,start,end):
        if start not in self.base or end not in self.base or end-start<4:raise ValueError(hex(start))
        if any(s.startswith('>') and start<int(s[1:],16)<end for s in self.base.values()):raise ValueError('interior target')
        self.refs.append((start,len(self.d)))
        self.edit(start,self.orig[start:end],b'\x06\0\0\x14'+bytes(end-start-4))
    def finish(self):
        for name,raw in self.data.items():
            self.label(name)
            self.add(raw)
        for at,target in self.refs:
            dest=target if isinstance(target,int) else self.labels[target]
            self.d[at+1:at+3]=struct.pack('<h',dest-at)
        self.add(bytes(-len(self.d)%16))
        self.d[4:8]=p32(len(self.d)-16)
        return bytes(self.d)
    def readmode(self,slot):
        # A missing or invalid settings file defaults to enabled.
        self.add(var(slot),num(1),set32,var(slot),num(0))
        self.string(MODE)
        self.add(num(0),num(1),hx('80 31'),var(slot+4),put)
        self.add(var(slot),get(slot),num(0),hx('31'),set32)

def dialogue(name,high):
    p=Program(name)
    # Preserve all existing local offsets relative to the top of the frame.
    # Temporary memory is separate for every invocation, including redraws.
    if name=='scrmsg':
        frame=0x864
        sites=[(0xea3,0xeb8),(0xa93,None)]
        p.edit(0x3d7,num(frame),num(frame+0x440))
        p.edit(0x143c,num(frame),num(frame+0x440))
    elif name=='scrmsgsub':
        frame=0x38
        sites=[(0xc7,0xdc)]
        # The original task frame uses a two-byte push. Extend in a new block.
        p.redirect(0x10,0x15)
        p.add(hx('10'),num(frame+0x440),hx('20 11'))
        p.jump(0x15)
        p.redirect(0x1ac,0x1b1)
        p.add(hx('10'),num(frame+0x440),hx('21 11 17'))
    else:
        frame=0x185c
        sites=[(0x97f,0x98a),(0xa65,0xa70),(0xec7,0xed6)]
        p.edit(0x7b2,num(frame),num(frame+0x440))
        p.edit(0xfec,num(frame),num(frame+0x440))
        # Adjust line height only when creating the panel with furigana on.
        # Keep the stock geometry for OFF and the alternate text window.
        for a in (0x3f,0x706):p.edit(a,num(0x134),num(0x13c))
        p.redirect(0x44,0x49)
        p.add(p.orig[0x44:0x49])
        p.readmode(0x138)
        p.jump(0x49)
        for start,end in [(0x324,0x337),(0x383,0x396),(0x3e2,0x3ec),(0x4bf,0x4c7)]:
            p.redirect(start,end)
            block=p.orig[start:end]
            old,new=(435,430) if start==0x4bf else (48,58)
            if block.count(num(old))!=1:raise ValueError('Panel geometry')
            p.add(block.replace(num(old),get(0x138)+num(new)+num(old)+hx('40')))
            p.jump(end)
    src,enabled,rc,length,index,ptr,cursor,limit,buf=[frame+i for i in (4,8,12,16,24,28,32,36,0x440)]
    for at,flag in sites:
        if flag is None:continue  # The animated task consumes this pointer in scrmsgsub.
        end=flag+2
        if p.orig[flag:end]!=num(0):raise ValueError('ruby flag')
        pos={0xea3:0xea8,0xc7:0xcc,0x97f:0x982,0xa65:0xa68,0xec7:0xecc}[at]
        p.redirect(at,end)
        p.add(var(src),p.orig[at:pos],set32)
        p.ref('lookup')
        p.add(hx('16'),get(src),p.orig[pos:flag],get(enabled))
        p.jump(end)
    # CALL stores its four-byte return address on the local stack.
    src,enabled,rc,length,index,ptr,cursor,limit,buf=[
        i+4 for i in (src,enabled,rc,length,index,ptr,cursor,limit,buf)]
    p.label('lookup')
    p.readmode(enabled)
    p.add(get(enabled))
    p.jump('done',1)
    p.add(var(enabled),num(0),set32)
    # The engine sometimes supplies a leading indentation control byte.
    p.add(var(length),get(src),hx('68'),set32,get(length),num(0),hx('35'))
    p.jump('done',1)
    p.add(get(src),hx('08 00'),num(3),hx('33'),get(src),hx('08 00'),num(8),hx('32 38'))
    p.jump('plain',1)
    p.add(var(buf),get(src),hx('08 00'),set8,var(src),get(src),plus(1),set32)
    p.jump('key')
    p.label('plain')
    p.add(var(buf),num(0),set8)
    p.label('key')
    p.add(var(length),get(src),hx('68'),set32,get(length),num(256),hx('34'))
    p.jump('fallback',1)
    p.add(var(index),num(0))
    p.string(DB)
    p.add(get(length),num(8),hx('22'),num(8),hx('80 31'),var(rc),put,get(rc))
    p.jump('fallback',0)
    p.add(get(index-4),num(1),hx('35'),get(index-4),num(high),hx('32 38'))
    p.jump('fallback',1)
    p.add(get(index-4),num(1),hx('20 80 20'),var(ptr),put,get(ptr))
    p.jump('fallback',1)
    p.add(get(ptr),num(0))
    p.string(DB)
    p.add(get(index),get(index-4),hx('80 31'),var(rc),put,get(rc))
    p.jump('free',0)
    p.add(var(limit),get(ptr),get(index-4),hx('20'),set32,get(limit),num(0),set8)
    p.add(var(cursor),get(ptr),set32)
    p.label('loop')
    p.add(get(cursor),get(limit),hx('34'),get(cursor),hx('08 00'),num(0),hx('31 38'))
    p.jump('free',1)
    p.add(get(cursor),get(src),hx('69'))
    p.jump('found',0)
    p.add(var(cursor),get(cursor),get(length),hx('20'),plus(1),set32)
    p.add(var(cursor),get(cursor),get(cursor),hx('68 20'),plus(1),set32)
    p.jump('loop')
    p.label('found')
    p.add(var(cursor),get(cursor),get(length),hx('20'),plus(1),set32)
    p.add(get(cursor),hx('68'),num(900),hx('32'))
    p.jump('free',1)
    p.add(var(src),var(buf),var(buf),hx('08 00 3a 3a 20'),set32)
    p.add(get(src),get(cursor),hx('6a'),var(src),var(buf),set32,var(enabled),num(1),set32)
    p.label('free')
    p.add(get(ptr),hx('80 21'),var(rc),put)
    p.label('fallback')
    p.add(get(enabled))
    p.jump('done',0)
    p.add(var(buf),hx('08 00'))
    p.jump('done',1)
    p.add(var(src),get(src),num(1),hx('21'),set32)
    p.label('done')
    p.add(hx('17'))
    return p.finish()

def menu():
    p=Program('cnfgwnd')
    # Move the array of option groups into extra local space. The original
    # items and all existing settings keep their old offsets and indices.
    for at in (0x11,0xa28):p.edit(at,num(0x9c2),num(0xd40))
    for at,op in p.base.items():
        if at<0xa2e and op=='var:34e':p.edit(at,var(0x34e),var(0xd40))
    p.redirect(0x130,0x13a)
    p.add(var(0xd40),plus(13*52+4),var(0xa68),set32,var(0xaa),num(14),set32)
    p.jump(0x13a)

    # Reuse the game's two-state choice template and sprite identifiers.
    p.redirect(0x1d13,0x1d1a)
    p.readmode(0x14)
    row=bytearray(p.orig[0x123f:0x1393])
    for at,old,new in [(0x124c,4,13),(0x1291,4,13),(0x12ad,512,128),
                       (0x1328,432,48),(0x12b8,250,43),(0x1333,250,43)]:
        offset=at-0x123f
        if not row[offset:].startswith(num(old)):raise ValueError('Button template')
        row[offset:offset+len(num(old))]=num(new) if old==4 else b'\x01'+p16(new)
    p.add(row,p.orig[0x1d13:0x1d1a])

    p.redirect(0x7c3,0x7cb)
    p.add(get(0x20),num(13),hx('30'))
    p.jump('original',1)
    p.add(p.orig[0x887:0x895])
    # The file reader checks a 16-byte format signature. Pad this tiny file.
    p.add(var(0x9dc),num(16),hx('61'),var(0x9dc),get(0x1c),set32)
    p.string(MODE)
    p.add(var(0x9dc),num(16),hx('80 32'),var(0x9be),put)
    p.jump(0x4a7)
    p.label('original')
    p.add(p.orig[0x7c3:0x7cb])
    p.jump(0x7cb)

    p.redirect(0x20c,0x216)
    p.add(get(0x8a),num(75),num(14),hx('91 8c'),get(0x8a))
    p.string(b'FURIGANA\0')
    p.add(num(0x12394f),num(0),num(0xffffff),num(1),num(2),num(5),num(5),
          num(0),num(192),hx('92 91'),p.orig[0x20c:0x216])
    p.jump(0x216)
    return p.finish()
