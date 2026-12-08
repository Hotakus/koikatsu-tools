"""Minimal MessagePack decoder/encoder used by the card parser.

The decoder covers the subset produced by Koikatsu card serializers
(MessagePack-CSharp). The encoder exists for building test fixtures and
is not used against real card data.
"""

import struct


class DecodeError(ValueError):
    """Raised when the byte stream is not valid MessagePack."""


class Unpacker:
    """Sequential MessagePack decoder operating on a bytes object."""

    def __init__(self, buf, pos=0):
        self.buf = buf
        self.pos = pos

    def _byte(self):
        if self.pos >= len(self.buf):
            raise DecodeError("unexpected end of data at %d" % self.pos)
        value = self.buf[self.pos]
        self.pos += 1
        return value

    def _take(self, n):
        end = self.pos + n
        if end > len(self.buf):
            raise DecodeError("unexpected end of data at %d (+%d)" % (self.pos, n))
        value = self.buf[self.pos:end]
        self.pos = end
        return value

    def _decode_str(self, n):
        return self._take(n).decode("utf-8", "replace")

    def _decode_map(self, n):
        result = {}
        for _ in range(n):
            key = self.unpack()
            value = self.unpack()
            try:
                result[key] = value
            except TypeError:
                raise DecodeError("unhashable map key at %d" % self.pos)
        return result

    def unpack(self):
        tag = self._byte()
        if tag <= 0x7F:
            return tag
        if 0xE0 <= tag <= 0xFF:
            return tag - 0x100
        if 0x80 <= tag <= 0x8F:
            return self._decode_map(tag & 0x0F)
        if 0x90 <= tag <= 0x9F:
            return [self.unpack() for _ in range(tag & 0x0F)]
        if 0xA0 <= tag <= 0xBF:
            return self._decode_str(tag & 0x1F)
        if tag == 0xC0:
            return None
        if tag == 0xC2:
            return False
        if tag == 0xC3:
            return True
        if tag == 0xC4:
            return self._take(self._byte())
        if tag == 0xC5:
            return self._take(struct.unpack(">H", self._take(2))[0])
        if tag == 0xC6:
            return self._take(struct.unpack(">I", self._take(4))[0])
        if tag == 0xC7:
            n = self._byte()
            ext_type = self._byte()
            return ("ext8", ext_type, self._take(n))
        if tag == 0xC8:
            n = struct.unpack(">H", self._take(2))[0]
            ext_type = self._byte()
            return ("ext16", ext_type, self._take(n))
        if tag == 0xC9:
            n = struct.unpack(">I", self._take(4))[0]
            ext_type = self._byte()
            return ("ext32", ext_type, self._take(n))
        if tag == 0xCA:
            return struct.unpack(">f", self._take(4))[0]
        if tag == 0xCB:
            return struct.unpack(">d", self._take(8))[0]
        if tag == 0xCC:
            return self._byte()
        if tag == 0xCD:
            return struct.unpack(">H", self._take(2))[0]
        if tag == 0xCE:
            return struct.unpack(">I", self._take(4))[0]
        if tag == 0xCF:
            return struct.unpack(">Q", self._take(8))[0]
        if tag == 0xD0:
            return struct.unpack(">b", self._take(1))[0]
        if tag == 0xD1:
            return struct.unpack(">h", self._take(2))[0]
        if tag == 0xD2:
            return struct.unpack(">i", self._take(4))[0]
        if tag == 0xD3:
            return struct.unpack(">q", self._take(8))[0]
        if tag == 0xD4:
            return ("fixext1", self._byte(), self._take(1))
        if tag == 0xD5:
            return ("fixext2", self._byte(), self._take(2))
        if tag == 0xD6:
            return ("fixext4", self._byte(), self._take(4))
        if tag == 0xD7:
            return ("fixext8", self._byte(), self._take(8))
        if tag == 0xD8:
            return ("fixext16", self._byte(), self._take(16))
        if tag == 0xD9:
            return self._decode_str(self._byte())
        if tag == 0xDA:
            return self._decode_str(struct.unpack(">H", self._take(2))[0])
        if tag == 0xDB:
            return self._decode_str(struct.unpack(">I", self._take(4))[0])
        if tag in (0xDC, 0xDD):
            n = struct.unpack(">H", self._take(2))[0] if tag == 0xDC else struct.unpack(">I", self._take(4))[0]
            return [self.unpack() for _ in range(n)]
        if tag in (0xDE, 0xDF):
            n = struct.unpack(">H", self._take(2))[0] if tag == 0xDE else struct.unpack(">I", self._take(4))[0]
            return self._decode_map(n)
        raise DecodeError("unknown msgpack tag 0x%02x at %d" % (tag, self.pos - 1))


def loads(buf):
    """Decode one MessagePack value from ``buf``."""
    return Unpacker(buf).unpack()


def dumps(obj):
    """Encode a small Python object as MessagePack (fixture helper)."""
    out = bytearray()
    _encode(obj, out)
    return bytes(out)


def _encode(obj, out):
    if obj is None:
        out.append(0xC0)
    elif obj is True:
        out.append(0xC3)
    elif obj is False:
        out.append(0xC2)
    elif isinstance(obj, int):
        if 0 <= obj <= 0x7F:
            out.append(obj)
        elif -32 <= obj < 0:
            out.append(obj & 0xFF)
        elif 0 <= obj <= 0xFF:
            out.extend((0xCC, obj))
        elif 0 <= obj <= 0xFFFF:
            out.append(0xCD)
            out.extend(struct.pack(">H", obj))
        elif 0 <= obj <= 0xFFFFFFFF:
            out.append(0xCE)
            out.extend(struct.pack(">I", obj))
        elif obj >= 0:
            out.append(0xCF)
            out.extend(struct.pack(">Q", obj))
        else:
            out.append(0xD3)
            out.extend(struct.pack(">q", obj))
    elif isinstance(obj, float):
        out.append(0xCB)
        out.extend(struct.pack(">d", obj))
    elif isinstance(obj, str):
        raw = obj.encode("utf-8")
        if len(raw) <= 0x1F:
            out.append(0xA0 | len(raw))
        elif len(raw) <= 0xFF:
            out.extend((0xD9, len(raw)))
        else:
            out.append(0xDA)
            out.extend(struct.pack(">H", len(raw)))
        out.extend(raw)
    elif isinstance(obj, (bytes, bytearray)):
        raw = bytes(obj)
        if len(raw) <= 0xFF:
            out.extend((0xC4, len(raw)))
        else:
            out.append(0xC5)
            out.extend(struct.pack(">H", len(raw)))
        out.extend(raw)
    elif isinstance(obj, (list, tuple)):
        if len(obj) <= 0x0F:
            out.append(0x90 | len(obj))
        else:
            out.append(0xDC)
            out.extend(struct.pack(">H", len(obj)))
        for item in obj:
            _encode(item, out)
    elif isinstance(obj, dict):
        if len(obj) <= 0x0F:
            out.append(0x80 | len(obj))
        else:
            out.append(0xDE)
            out.extend(struct.pack(">H", len(obj)))
        for key, value in obj.items():
            _encode(key, out)
            _encode(value, out)
    else:
        raise TypeError("cannot encode %r" % (obj,))
