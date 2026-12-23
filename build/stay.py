# usage: python3 build/stay.py LIBRARY.so     marks it to stay loaded until its program ends (DF_1_NODELETE)
# Blood's runtime leaves a function behind for threads that end, and PAM unloads its modules.
import struct, sys
b = bytearray(open(sys.argv[1], "rb").read())
word = lambda at: struct.unpack_from("<Q", b, at)[0]
at, (size, n) = word(32), struct.unpack_from("<HH", b, 54)
part = next(p for p in range(at, at + size * n, size) if struct.unpack_from("<I", b, p)[0] == 2)
flags = next(k for k in range(word(part + 8), word(part + 8) + word(part + 32), 16) if word(k) == 0x6ffffffb)
struct.pack_into("<Q", b, flags + 8, word(flags + 8) | 8)
open(sys.argv[1], "wb").write(b)
