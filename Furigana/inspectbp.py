from bgi import *
ops=dict(enumerate('push push push ? var str ptr ? load set put bytes setN'.split()))
for i,s in [(16,'sp sp= ? ? jmp branch call ret'),(32,'+ - * div mod and or xor not shl shr sar'),(48,'eq ne le ge lt gt ? ? && || !'),(96,'copy clear fill eqmem mcopy cmp find replace len seq strcpy cat char lower quote fmt alloc free')]:
    ops.update(enumerate(s.split(),i))
def decode(d,i):
    op=d[i]; a=d[i+1] if i+1<len(d) else 0
    n={0:2,1:3,2:5,4:3,5:3,6:3,8:2,9:2,10:2,11:a+2,12:3,21:2}.get(op,2 if op>=128 else 1)
    s=ops.get(op,'%02x'%op)
    if op==5:s='@%x'%rel(d,i)
    elif op==6:s='>%x'%rel(d,i)
    elif op<=2:s=hex(int.from_bytes(d[i+1:i+n],'little'))[2:]
    elif n>1:s+=':'+('%x'%int.from_bytes(d[i+1:i+n],'little') if n<6 else '...')
    return n,s
def ins(d):
    todo=[16];seen={}
    while todo:
        i=todo.pop()
        while i not in seen and 16<=i<len(d):
            n,s=decode(d,i)
            seen[i]=s
            if d[i]==6:todo.append(rel(d,i))
            if d[i] in (0x14,0x17):break
            i+=n
    return dict(sorted(seen.items()))
def show(name,start=0,end=99999,per=9):
    d=bp(name);x=ins(d)
    l=[(k,v) for k,v in x.items() if start<=k<end]
    for i in range(0,len(l),per):
        print('%04x'%l[i][0],' '.join(v for k,v in l[i:i+per]))
