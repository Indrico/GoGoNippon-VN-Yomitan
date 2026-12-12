"""Exercise the generated instruction streams without launching or advancing the game."""
from program import *
import re

class Machine:
    def __init__(self,program,files):
        self.d=program
        self.files=files
        self.sp=0x10000
        self.m=bytearray(0x60000)
        self.stack=[]
        self.heap=0
        self.draws=[]
    def write(self,a,v,n=4):
        self.m[a:a+n]=(v&0xffffffff).to_bytes(4,'little')[:n]
    def string(self,a):
        return bytes(self.m[a:self.m.index(0,a)])
    def run(self,i,stop):
        d=self.d
        s=self.stack
        pop=s.pop
        push=s.append
        for step in range(50000):
            if i in stop:return i
            op=d[i]
            a=d[i+1]
            if op<=2:
                size=1<<op
                push(int.from_bytes(d[i+1:i+1+size],'little',signed=True))
                i+=size
            elif op==4:
                push(self.sp-int.from_bytes(d[i+1:i+3],'little'))
                i+=2
            elif op in (5,6):
                addr=rel(d,i)
                push(d[addr:d.index(0,addr)+1] if op==5 else addr)
                i+=2
            elif op in (8,9,10):
                size=1<<a
                if op==8:
                    x=pop()
                    push(int.from_bytes(self.m[x:x+size],'little',signed=True))
                else:
                    y,x=pop(),pop()
                    self.write(x,y,size) if op==9 else self.write(y,x,size)
                    # BGI assignment expressions return the assigned value.
                    if op==9:push(y)
                i+=1
            elif op==12:
                size,count=1<<a,d[i+2]
                values=[pop() for _ in range(count)]
                dest=pop()
                for j,v in enumerate(reversed(values)):self.write(dest+j*size,v,size)
                i+=2
            elif op==16:push(self.sp)
            elif op==17:self.sp=pop()
            elif op==20:i=pop()-1
            elif op==21:
                dest=pop()
                i=dest-1 if bool(pop())!=bool(a) else i+1
            elif op==22:
                self.write(self.sp,i+1)
                self.sp+=4
                i=pop()-1
            elif op==23:
                self.sp-=4
                i=u32(self.m,self.sp)-1
            elif op==0x23:
                y,x=pop(),pop()
                push(int(x/y))
            elif op==0x28:push(~pop())
            elif op==0x3a:push(int(not pop()))
            elif op==0x40:
                no,yes,cond=pop(),pop(),pop()
                push(yes if cond else no)
            elif op==0x60:
                size,src,dest=pop(),pop(),pop()
                self.m[dest:dest+size]=self.m[src:src+size]
            elif op==0x61:
                size,dest=pop(),pop()
                self.m[dest:dest+size]=bytes(size)
            elif op==0x68:push(len(self.string(pop())))
            elif op==0x69:push(int(self.string(pop())==self.string(pop())))
            elif op==0x6a:
                value=self.string(pop())+b'\0'
                dest=pop()
                self.m[dest:dest+len(value)]=value
            elif op==0x80:
                if a==0x31:
                    size,offset,f,archive,dest=pop(),pop(),pop(),pop(),pop()
                    assert archive==0 and f in (MODE,DB)
                    data=self.files.get(f,b'')[offset:offset+size]
                    if len(data)==size:self.m[dest:dest+size]=data
                    push(int(len(data)!=size))
                elif a==0x32:
                    size,src,f=pop(),pop(),pop()
                    assert size==16 and f==MODE
                    self.files[f]=bytes(self.m[src:src+size])
                    push(1)
                elif a==0x20:
                    size=pop()
                    assert 0<size<0x10000 and not self.heap
                    self.heap=0x20000
                    push(self.heap)
                elif a==0x21:
                    assert self.heap==pop()
                    self.heap=0
                    push(1)
                else:raise ValueError(hex(a))
                i+=1
            elif op>=0x90:
                count={(0x90,0xb6):2,(0x90,0):1,(0x91,0x8c):3,(0x92,0x91):11,(0x92,0x90):15}[op,a]
                assert len(s)>=count
                self.draws.append(s[-count:])
                del s[-count:]
                i+=1
            else:
                y,x=pop(),pop()
                push(int({0x20:x+y,0x21:x-y,0x22:x*y,0x30:x==y,0x31:x!=y,
                          0x32:x<=y,0x33:x>=y,0x34:x<y,0x35:x>y,0x38:bool(x and y)}[op]))
            i+=1
        raise RuntimeError('Instruction limit exceeded')

def records(db):
    for n in range(256):
        offset,size=struct.unpack_from('<II',db,n*8)
        assert offset>=2048 and size>=1 and offset+size<=len(db)
        block=db[offset:offset+size]
        assert block[-1:]==b'\0'
        parts=block[:-1].split(b'\0')
        assert len(parts)%2==1 and parts[-1]==b''
        for k,v in zip(parts[::2],parts[1::2]):
            assert len(k)==n and len(v)<=900
            assert re.sub(rb'<r [^>]+>|</r>',b'',v)==k
            yield k,v

def check(scripts,db):
    data=dict(records(db))
    files={MODE:b'\1',DB:db}
    assert len(data)>3000
    # Exercise the full call from the Japanese window load through the draw.
    # 0xefe in BGIError.txt is 0xf0e in the file (16-byte header).
    sites=[('scrmsgsub',0xc0,0x157,-16),('scrmsg',0xe9c,0xf10,0x10040),
           ('msgwndctrl',0x978,0x9da,-0x81c),('msgwndctrl',0xa5e,0xac0,-0x81c),
           ('msgwndctrl',0xec0,0xf10,-12)]
    for name,start,end,location in sites:
        vm=Machine(scripts[name+'._bp'],files)
        vm.write(0xe718,999)
        vm.write(vm.sp-4,0x19000)
        vm.write(0x19000+12,0x13579)
        vm.write(vm.sp-0x184c,0x13579)
        vm.write(0x106d4+0x2f5a4+12,0x13579)
        def case(key,want=None):
            z=vm.sp
            addr=location if location>0 else z+location
            if location in (-12,-16):
                vm.write(addr,0x18000)
                addr=0x18000
            vm.m[addr:addr+len(key)+1]=key+b'\0'
            vm.stack=[123,456]
            vm.draws.clear()
            vm.run(start,{end})
            draw,=vm.draws
            assert draw[0]==999, f'{name} {end-18:#x}: invalid window handle {draw[0]}'
            assert vm.sp==z and vm.heap==0 and vm.stack==[123,456]
            assert draw[2:6]==[0x13579,int(want is not None),0x13579,1]
            assert vm.string(draw[1])==(key if want is None else want)
            assert vm.string(addr)==key
        for key in (next(iter(data)),max(data,key=len),max(data,key=lambda k:len(data[k])),list(data)[-1]):
            case(key,data[key])
            case(b'\x04'+key,b'\x04'+data[key])
            files[MODE]=b'\0'
            case(key)
            files[MODE]=b'\1'
            files[DB]=b''
            case(b'\x04'+key)
            files[DB]=db
        for key in (b'',b'\x03',b'Missing',b'\x03Missing',b'x'*256):case(key)
    for choice in (0,1):
        panel=Machine(scripts['msgwndctrl._bp'],{MODE:bytes([choice])+bytes(15)})
        z=panel.sp
        panel.stack=[9,8,7,6]
        panel.run(0x44,{0x49})
        assert panel.stack==[9,8,7] and u32(panel.m,z-0x128)==6
        assert u32(panel.m,z-0x138)==choice
        panel.stack.clear()
        for start,end in [(0x324,0x337),(0x383,0x396),(0x3e2,0x3ec),(0x4bf,0x4c7)]:
            panel.run(start,{end})
        height=60 if choice else 56
        top=430 if choice else 435
        assert panel.stack==[height,height,top]
        assert struct.unpack_from('<II',panel.m,z-0x10)==(58 if choice else 48,20)
        vm=Machine(scripts['cnfgwnd._bp'],files)
        z=vm.sp
        vm.write(z-0x20,13)
        vm.write(z-0x1c,choice)
        vm.run(0x7c3,{0x4a7})
        assert files[MODE]==bytes([choice])+bytes(15) and not vm.stack
        vm.run(0x130,{0x13a})
        assert not vm.stack
        vm.run(0x13a,{0x145})
        assert vm.stack==[z-0xd40]
        vm.stack.clear()
        assert u32(vm.m,z-0xaa)==14
        vm.run(0x20c,{0x216})
        assert not vm.stack and vm.draws[-2][1]==b'FURIGANA\0'
        vm.sp+=4+0xa4
        vm.write(z,99)
        vm.write(vm.sp-0xa4,z-0xaa)
        vm.run(0x1d13,{99})
        group=z-0xd40+13*52
        # The stock button template contains seventeen assignment expressions.
        assert vm.sp==z and len(vm.stack)==17 and u32(vm.m,group)==2
        assert u32(vm.m,group+8)==choice
        for j,x in enumerate((128,48)):
            assert struct.unpack_from('<III',vm.m,z-0xa68+60*j)==(1,x,43)
    print(f'Checked {len(data)} records, 5 simulated display sites, menu on/off and fallback paths.')
