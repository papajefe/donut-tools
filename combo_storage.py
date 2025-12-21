# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///

"""
Binary storage format for donut combinations.

File format:
  Header (16 bytes):
    magic: "DNUT" (4 bytes)
    version: uint8 (1 byte)
    berry_count: uint8 (1 byte)
    record_count: uint32 (4 bytes)
    threshold: uint16 (2 bytes)
    reserved: 4 bytes

  Records (15 bytes each, sorted by combo_index):
    combo_index: uint32 (4 bytes)
    sweet: uint16 (2 bytes)
    spicy: uint16 (2 bytes)
    sour: uint16 (2 bytes)
    bitter: uint16 (2 bytes)
    fresh: uint16 (2 bytes)
    flags: uint8 (1 byte)
"""

import gzip
import json
import struct
from dataclasses import dataclass
from pathlib import Path

MAGIC = b"DNUT"
VERSION = 1
HEADER_SIZE = 16
RECORD_SIZE = 15
HEADER_FORMAT = "<4sBBI H 4x"  # magic, version, berry_count, record_count, threshold, reserved
RECORD_FORMAT = "<I 5H B"  # combo_index, 5 scores, flags


@dataclass
class ComboRecord:
    combo_index: int
    scores: tuple[int, int, int, int, int]  # sweet, spicy, sour, bitter, fresh
    flags: int


def compute_flags(scores: tuple[int, ...], threshold: int, is_rainbow: bool) -> int:
    """
    Compute flags byte:
      bits 0-4: which flavors >= threshold (sweet=0, spicy=1, sour=2, bitter=3, fresh=4)
      bit 5: is rainbow (2+ matching flavors)
    """
    flags = 0
    for i, score in enumerate(scores):
        if score >= threshold:
            flags |= 1 << i
    if is_rainbow:
        flags |= 1 << 5
    return flags


class ComboWriter:
    """Write combo records to binary format."""

    def __init__(self, path: Path, berry_count: int, threshold: int):
        self.path = path
        self.berry_count = berry_count
        self.threshold = threshold
        self.record_count = 0
        self._file = open(path, "wb")
        self._write_header_placeholder()

    def _write_header_placeholder(self):
        header = struct.pack(
            HEADER_FORMAT, MAGIC, VERSION, self.berry_count, 0, self.threshold
        )
        self._file.write(header)

    def write_record(self, record: ComboRecord):
        data = struct.pack(
            RECORD_FORMAT, record.combo_index, *record.scores, record.flags
        )
        self._file.write(data)
        self.record_count += 1

    def close(self):
        # Rewrite header with actual record count
        self._file.seek(0)
        header = struct.pack(
            HEADER_FORMAT,
            MAGIC,
            VERSION,
            self.berry_count,
            self.record_count,
            self.threshold,
        )
        self._file.write(header)
        self._file.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def compress_file(input_path: Path) -> Path:
    """Gzip compress a file, returning the compressed file path."""
    output_path = input_path.with_suffix(input_path.suffix + ".gz")
    with open(input_path, "rb") as f_in:
        with gzip.open(output_path, "wb", compresslevel=9) as f_out:
            while chunk := f_in.read(1024 * 1024):  # 1MB chunks
                f_out.write(chunk)
    return output_path


def read_binary(path: Path) -> tuple[list[ComboRecord], dict]:
    """Read combo records from binary file (handles both .bin and .bin.gz)."""
    if path.suffix == ".gz":
        opener = gzip.open
    else:
        opener = open

    with opener(path, "rb") as f:
        # Read header
        header_data = f.read(HEADER_SIZE)
        magic, version, berry_count, record_count, threshold = struct.unpack(
            HEADER_FORMAT, header_data
        )

        if magic != MAGIC:
            raise ValueError(f"Invalid magic: {magic}")
        if version != VERSION:
            raise ValueError(f"Unsupported version: {version}")

        meta = {
            "version": version,
            "berry_count": berry_count,
            "record_count": record_count,
            "threshold": threshold,
        }

        # Read records
        records = []
        for _ in range(record_count):
            record_data = f.read(RECORD_SIZE)
            combo_index, *scores, flags = struct.unpack(RECORD_FORMAT, record_data)
            records.append(ComboRecord(combo_index, tuple(scores), flags))

    return records, meta


def write_metadata(path: Path, meta: dict):
    """Write metadata JSON file."""
    with open(path, "w") as f:
        json.dump(meta, f, indent=2)


def read_metadata(path: Path) -> dict:
    """Read metadata JSON file."""
    with open(path) as f:
        return json.load(f)


if __name__ == "__main__":
    import tempfile

    # Test write/read round-trip
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.bin"

        # Write some test records
        with ComboWriter(path, berry_count=33, threshold=420) as writer:
            writer.write_record(ComboRecord(0, (100, 200, 300, 400, 500), 0b100000))
            writer.write_record(ComboRecord(100, (420, 300, 300, 200, 100), 0b100001))
            writer.write_record(ComboRecord(1000, (500, 500, 200, 100, 50), 0b100011))

        # Read back
        records, meta = read_binary(path)
        print(f"Meta: {meta}")
        print(f"Records ({len(records)}):")
        for r in records:
            print(f"  {r}")

        # Test compression
        compressed = compress_file(path)
        print(f"\nCompressed: {compressed}")
        print(f"Original size: {path.stat().st_size} bytes")
        print(f"Compressed size: {compressed.stat().st_size} bytes")

        # Read compressed
        records2, meta2 = read_binary(compressed)
        assert records == records2
        assert meta == meta2
        print("Compression round-trip: OK")
