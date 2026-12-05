"""Minimal, strict TES4 (Oblivion, 20-byte headers) record reader."""
import struct
import zlib
from pathlib import Path


def records(path):
    data = Path(path).read_bytes()
    def walk(start, end):
        pos = start
        while pos < end:
            assert pos + 20 <= end, (pos, end)
            sig, size = struct.unpack_from('<4sI', data, pos)
            if sig == b'GRUP':
                assert size >= 20 and pos + size <= end
                yield from walk(pos + 20, pos + size)
                pos += size
            else:
                flags, fid = struct.unpack_from('<II', data, pos + 8)
                assert pos + 20 + size <= end
                payload = data[pos + 20:pos + 20 + size]
                if flags & 0x40000:
                    expected = struct.unpack_from('<I', payload)[0]
                    payload = zlib.decompress(payload[4:])
                    assert len(payload) == expected
                yield sig.decode('ascii'), fid, flags, subrecords(payload)
                pos += 20 + size
        assert pos == end
    yield from walk(0, len(data))


def subrecords(data):
    pos, result, extended = 0, [], None
    while pos < len(data):
        assert pos + 6 <= len(data)
        sig, size = struct.unpack_from('<4sH', data, pos)
        pos += 6
        if sig == b'XXXX':
            assert size == 4
            extended = struct.unpack_from('<I', data, pos)[0]
            pos += 4
            continue
        if extended is not None:
            size, extended = extended, None
        assert pos + size <= len(data)
        result.append((sig.decode('ascii'), data[pos:pos + size]))
        pos += size
    assert extended is None
    return result


def text(data):
    return data.rstrip(b'\0').decode('cp1252')
