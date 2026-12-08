"""Generate the geometric app mark as PNG with only the Python standard library."""
import struct
import zlib
from pathlib import Path

def line_distance(x, y, x1, y1, x2, y2):
    t = max(0, min(1, ((x-x1)*(x2-x1)+(y-y1)*(y2-y1))/((x2-x1)**2+(y2-y1)**2)))
    return ((x-x1-t*(x2-x1))**2+(y-y1-t*(y2-y1))**2)**.5

def png(size):
    segments = [(49,94,96,53),(96,53,143,94),(55,91,55,141),(55,141,137,141),(137,141,137,91),(84,141,84,106),(84,106,108,106),(108,106,108,141)]
    raw = bytearray()
    for row in range(size):
        raw.append(0)
        for col in range(size):
            x,y = col*192/size,row*192/size
            ink = min(line_distance(x,y,*s) for s in segments) < 4.5
            raw.extend((255,255,255) if ink else (8,127,91))
    def chunk(name,data):
        return struct.pack('!I',len(data))+name+data+struct.pack('!I',zlib.crc32(name+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b'')

for size in (192,512):
    (Path(__file__).resolve().parents[1]/'frontend'/'static'/f'icon-{size}.png').write_bytes(png(size))
