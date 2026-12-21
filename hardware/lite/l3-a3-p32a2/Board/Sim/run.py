import ctypes as c,sys,os
lib=c.CDLL('libngspice.so.0')
cb=c.CFUNCTYPE(c.c_int,c.c_char_p,c.c_int,c.c_void_p)
@cb
def pr(line,*arg):
 print(line.decode(errors='replace'))
 return 0
lib.ngSpice_Init(pr,None,None,None,None,None,None)
for file in sys.argv[1:]:
 lib.ngSpice_Command(('source '+file).encode())
 lib.ngSpice_Command(b'destroy all')
 lib.ngSpice_Command(b'remcirc')
