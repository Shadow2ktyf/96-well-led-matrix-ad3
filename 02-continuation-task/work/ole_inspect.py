import argparse
import json
import struct
from pathlib import Path


FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
NO_STREAM = 0xFFFFFFFF


class CompoundFile:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        if self.data[:8] != bytes.fromhex("D0CF11E0A1B11AE1"):
            raise ValueError(f"Not an OLE compound file: {path}")

        self.sector_size = 1 << struct.unpack_from("<H", self.data, 0x1E)[0]
        self.mini_sector_size = 1 << struct.unpack_from("<H", self.data, 0x20)[0]
        self.first_dir_sector = self.u32(0x30)
        self.mini_cutoff = self.u32(0x38)
        self.first_minifat_sector = self.u32(0x3C)
        self.num_minifat_sectors = self.u32(0x40)
        first_difat_sector = self.u32(0x44)
        num_difat_sectors = self.u32(0x48)

        fat_sector_ids = [
            sid
            for sid in struct.unpack_from("<109I", self.data, 0x4C)
            if sid not in (FREESECT, ENDOFCHAIN)
        ]
        difat_sid = first_difat_sector
        for _ in range(num_difat_sectors):
            if difat_sid in (FREESECT, ENDOFCHAIN):
                break
            raw = self.sector(difat_sid)
            values = struct.unpack(f"<{self.sector_size // 4}I", raw)
            fat_sector_ids.extend(
                sid for sid in values[:-1] if sid not in (FREESECT, ENDOFCHAIN)
            )
            difat_sid = values[-1]

        self.fat = []
        for sid in fat_sector_ids:
            self.fat.extend(struct.unpack(f"<{self.sector_size // 4}I", self.sector(sid)))

        dir_bytes = self.read_chain(self.first_dir_sector, self.fat)
        self.entries = []
        for offset in range(0, len(dir_bytes), 128):
            raw = dir_bytes[offset : offset + 128]
            if len(raw) < 128:
                break
            name_len = struct.unpack_from("<H", raw, 64)[0]
            name = raw[: max(0, name_len - 2)].decode("utf-16le", errors="replace")
            self.entries.append(
                {
                    "id": len(self.entries),
                    "name": name,
                    "type": raw[66],
                    "left": struct.unpack_from("<I", raw, 68)[0],
                    "right": struct.unpack_from("<I", raw, 72)[0],
                    "child": struct.unpack_from("<I", raw, 76)[0],
                    "start": struct.unpack_from("<I", raw, 116)[0],
                    "size": struct.unpack_from("<Q", raw, 120)[0],
                }
            )

        root = next(e for e in self.entries if e["type"] == 5)
        self.root_stream = self.read_chain(root["start"], self.fat)[: root["size"]]
        minifat_bytes = b""
        if self.first_minifat_sector not in (FREESECT, ENDOFCHAIN):
            minifat_bytes = self.read_chain(self.first_minifat_sector, self.fat)
        self.minifat = list(
            struct.unpack(f"<{len(minifat_bytes) // 4}I", minifat_bytes)
        ) if minifat_bytes else []

        self.paths = {}
        self._walk_tree(root["child"], "")

    def u32(self, offset):
        return struct.unpack_from("<I", self.data, offset)[0]

    def sector(self, sid):
        start = (sid + 1) * self.sector_size
        return self.data[start : start + self.sector_size]

    def read_chain(self, start_sid, table):
        chunks = []
        sid = start_sid
        seen = set()
        while sid not in (FREESECT, ENDOFCHAIN):
            if sid in seen or sid >= len(table):
                raise ValueError(f"Invalid or cyclic sector chain at {sid}")
            seen.add(sid)
            chunks.append(self.sector(sid))
            sid = table[sid]
        return b"".join(chunks)

    def _walk_tree(self, entry_id, parent):
        if entry_id == NO_STREAM or entry_id >= len(self.entries):
            return
        entry = self.entries[entry_id]
        self._walk_tree(entry["left"], parent)
        path = f"{parent}/{entry['name']}" if parent else entry["name"]
        self.paths[path] = entry
        if entry["type"] == 1:
            self._walk_tree(entry["child"], path)
        self._walk_tree(entry["right"], parent)

    def read_stream(self, entry):
        size = entry["size"]
        if size == 0:
            return b""
        if size >= self.mini_cutoff:
            return self.read_chain(entry["start"], self.fat)[:size]

        chunks = []
        sid = entry["start"]
        seen = set()
        while sid not in (FREESECT, ENDOFCHAIN):
            if sid in seen or sid >= len(self.minifat):
                raise ValueError(f"Invalid or cyclic mini-sector chain at {sid}")
            seen.add(sid)
            start = sid * self.mini_sector_size
            chunks.append(self.root_stream[start : start + self.mini_sector_size])
            sid = self.minifat[sid]
        return b"".join(chunks)[:size]


def printable_records(data: bytes):
    records = []
    start = None
    for i, value in enumerate(data):
        if 0x20 <= value <= 0x7E:
            if start is None:
                start = i
        elif start is not None:
            if i - start >= 20:
                records.append(data[start:i].decode("ascii", errors="replace"))
            start = None
    if start is not None and len(data) - start >= 20:
        records.append(data[start:].decode("ascii", errors="replace"))
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--records", metavar="REGEX")
    parser.add_argument("--stream", metavar="PATH")
    args = parser.parse_args()

    compound = CompoundFile(args.file)
    if args.list:
        rows = []
        for path, entry in sorted(compound.paths.items()):
            if entry["type"] == 2:
                rows.append({"path": path, "size": entry["size"]})
        print(json.dumps(rows, indent=2))

    if args.records:
        import re

        pattern = re.compile(args.records, re.IGNORECASE)
        for path, entry in sorted(compound.paths.items()):
            if entry["type"] != 2:
                continue
            if args.stream and path != args.stream:
                continue
            for record in printable_records(compound.read_stream(entry)):
                if pattern.search(record):
                    print(json.dumps({"stream": path, "record": record}))


if __name__ == "__main__":
    main()
