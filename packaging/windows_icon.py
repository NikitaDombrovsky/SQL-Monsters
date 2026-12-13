"""Set the application icon in the unsigned Electron x64 launcher during packaging."""
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
SIZES = (16, 32, 48, 256)


def artwork():
    raw = (HERE.parent / 'payload/resources/app/assets/rosinka.ico').read_bytes()
    images = {}
    for i in range(struct.unpack_from('<H', raw, 4)[0]):
        size, length, offset = struct.unpack_from('<B7xII', raw, 6 + 16*i)
        images[size or 256] = raw[offset:offset+length]
    images[256] = (HERE / 'rosinka-256.png').read_bytes()
    for size in SIZES:
        png = images[size]
        if png[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack_from('>II', png, 16) != (size, size):
            raise ValueError(f'Некорректная иконка {size}')
    return images


def resources(data):
    def u32(pos):
        return struct.unpack_from('<I',data,pos)[0]

    def u16(pos):
        return struct.unpack_from('<H',data,pos)[0]

    pe = u32(60)
    header = pe + 24
    if data[pe:pe+4] != b'PE\0\0' or u16(pe+4) != 0x8664 or u16(header) != 0x20b:
        raise ValueError('Ожидался Electron x64')
    if u32(header+144) or u32(header+148) or u32(header+64):
        raise ValueError('Нужен исходный неподписанный Electron без контрольной суммы')
    sections = header + u16(pe+20)
    section, = [s for s in range(sections,sections+40*u16(pe+6),40) if data[s:s+8]==b'.rsrc\0\0\0']
    rva, length, base = struct.unpack_from('<III', data, section+12)
    if rva != u32(header+128) or base+length>len(data):
        raise ValueError('Неподдерживаемая таблица ресурсов')
    def entries(pos):
        for i in range(u16(pos+12)+u16(pos+14)):
            yield struct.unpack_from('<II',data,pos+16+8*i)
    slots = {}
    for kind, branch in entries(base):
        if kind not in (3,14):
            continue
        for key, leaf in entries(base+(branch & 0x7fffffff)):
            for language, ref in entries(base+(leaf & 0x7fffffff)):
                entry = base+ref
                pos = base+u32(entry)-rva
                size = u32(entry+4)
                if language!=1033 or not base<=pos<pos+size<=base+length:
                    raise ValueError('Неизвестный формат значка')
                slots[kind,key] = (entry,pos,size)
    if set(slots)!={(3,1),(3,2),(3,3),(3,4),(14,1)}:
        raise ValueError('Проверьте ресурсы новой версии Electron')
    return slots


def expected():
    icons = artwork()
    group = bytearray(struct.pack('<HHH',0,1,len(SIZES)))
    for index,size in enumerate(SIZES,1):
        icon = icons[size]
        group.extend(struct.pack('<BBBBHHIH',size%256,size%256,0,0,1,32,len(icon),index))
        yield (3,index),icon
    yield (14,1),group


def verify_icon(exe):
    data = exe.read_bytes()
    slots = resources(data)
    for key,image in expected():
        _,pos,size = slots[key]
        if data[pos:pos+size]!=image:
            raise ValueError(f'Не совпадает ресурс иконки {key}')


def install_icon(exe):
    data = bytearray(exe.read_bytes())
    slots = resources(data)
    for key,image in expected():
        entry,pos,size = slots[key]
        if len(image)>size:
            raise ValueError(f'Значок не помещается в ресурс {key}')
        data[pos:pos+size] = image.ljust(size,b'\0')
        struct.pack_into('<I',data,entry+4,len(image))
    exe.write_bytes(data)
    verify_icon(exe)
