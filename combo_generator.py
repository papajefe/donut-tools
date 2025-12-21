# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "numpy",
#     "pandas",
#     "loguru",
# ]
# ///

"""
Generate and store all valid donut combinations.

A combination is stored if it meets EITHER:
  1. Rainbow donut: 2+ flavors have identical scores (any value)
  2. High-effectiveness: Any single flavor >= threshold

Usage:
    uv run combo_generator.py --input all_berries.backup.csv --output data/
    uv run combo_generator.py --input 4star_berries.csv --output data/ --threshold 300
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger

from combo_storage import ComboRecord, ComboWriter, compress_file, compute_flags
from combinatorics import count_combinations_with_replacement, unrank_combination

logger.remove()
logger.add(
    sys.stderr,
    format=lambda r: f"<green>{{time:HH:mm:ss}}</green> | <level>{r['level'].name.lower():8}</level> | <cyan>{{name}}</cyan>:<cyan>{{function}}</cyan>:<cyan>{{line}}</cyan> - {{message}}\n",
)

SELECTION_SIZE = 8
BATCH_SIZE = 100_000
FLAVORS = ["sweet", "spicy", "sour", "bitter", "fresh"]


@dataclass
class Berry:
    index: int
    name: str
    scores: tuple[int, int, int, int, int]


def load_berries(csv_path: Path) -> list[Berry]:
    df = pd.read_csv(csv_path)
    berries = []
    for idx, row in df.iterrows():
        berries.append(
            Berry(
                index=idx,
                name=row["Berry Name"],
                scores=(
                    int(row["Sweet Score"]),
                    int(row["Spicy Score"]),
                    int(row["Sour Score"]),
                    int(row["Bitter Score"]),
                    int(row["Fresh Score"]),
                ),
            )
        )
    return berries


def is_rainbow(scores: np.ndarray) -> bool:
    """Check if 2+ flavors have identical scores."""
    return len(set(scores)) < 5


def has_high_score(scores: np.ndarray, threshold: int) -> bool:
    """Check if any flavor >= threshold."""
    return np.any(scores >= threshold)


def generate_combinations(
    berries: list[Berry], threshold: int, output_dir: Path
) -> tuple[int, int]:
    """Generate all valid combinations and write to binary file."""
    n = len(berries)
    r = SELECTION_SIZE
    total = count_combinations_with_replacement(n, r)

    logger.info(f"Berries: {n}, Combinations: {total:,}, Threshold: {threshold}")

    # Precompute berry scores as numpy array for vectorized access
    berry_scores = np.array([b.scores for b in berries], dtype=np.int16)

    output_dir.mkdir(parents=True, exist_ok=True)
    bin_path = output_dir / "donut_combos.bin"

    valid_count = 0
    start_time = time.time()

    with ComboWriter(bin_path, berry_count=n, threshold=threshold) as writer:
        for batch_start in range(0, total, BATCH_SIZE):
            batch_end = min(batch_start + BATCH_SIZE, total)
            batch_size = batch_end - batch_start

            # Unrank all combinations in this batch
            combos = [unrank_combination(i, n, r) for i in range(batch_start, batch_end)]

            # Vectorized score computation
            # Shape: (batch_size, 8) -> indices into berry_scores
            combo_indices = np.array(combos, dtype=np.int32)
            # Shape: (batch_size, 8, 5) -> scores for each berry in combo
            combo_berry_scores = berry_scores[combo_indices]
            # Shape: (batch_size, 5) -> summed scores per flavor
            batch_scores = combo_berry_scores.sum(axis=1)

            # Filter and write valid combinations
            for i in range(batch_size):
                scores = batch_scores[i]
                combo_idx = batch_start + i
                rainbow = is_rainbow(scores)
                high = has_high_score(scores, threshold)

                if rainbow or high:
                    flags = compute_flags(tuple(scores), threshold, rainbow)
                    record = ComboRecord(combo_idx, tuple(scores), flags)
                    writer.write_record(record)
                    valid_count += 1

            # Progress reporting
            elapsed = time.time() - start_time
            progress = batch_end / total
            if progress > 0:
                eta = elapsed / progress - elapsed
            else:
                eta = 0
            logger.info(
                f"Progress: {progress*100:5.1f}% | "
                f"Valid: {valid_count:,} | "
                f"ETA: {eta/60:.1f}m"
            )

    elapsed = time.time() - start_time
    logger.info(f"Generation complete in {elapsed/60:.1f}m")
    logger.info(f"Total valid: {valid_count:,} ({valid_count/total*100:.1f}%)")

    # Compress
    logger.info("Compressing...")
    compressed_path = compress_file(bin_path)
    original_size = bin_path.stat().st_size
    compressed_size = compressed_path.stat().st_size
    logger.info(
        f"Compressed: {original_size/1024/1024:.1f}MB -> {compressed_size/1024/1024:.1f}MB "
        f"({compressed_size/original_size*100:.0f}%)"
    )

    # Remove uncompressed file
    bin_path.unlink()

    # Write metadata
    meta = {
        "version": 1,
        "berry_count": n,
        "total_combinations": total,
        "filtered_count": valid_count,
        "threshold": threshold,
        "berries": [{"name": b.name, "scores": list(b.scores)} for b in berries],
        "flavors": FLAVORS,
    }
    meta_path = output_dir / "donut_combos.meta.json"
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)
    logger.info(f"Metadata written to {meta_path}")

    return total, valid_count


def main():
    parser = argparse.ArgumentParser(description="Generate donut combination database")
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        default=Path("all_berries.backup.csv"),
        help="Input CSV file with berry data",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("data"),
        help="Output directory for generated files",
    )
    parser.add_argument(
        "--threshold",
        "-t",
        type=int,
        default=420,
        help="Minimum score threshold for high-effectiveness filter",
    )
    args = parser.parse_args()

    if not args.input.exists():
        logger.error(f"Input file not found: {args.input}")
        sys.exit(1)

    berries = load_berries(args.input)
    logger.info(f"Loaded {len(berries)} berries from {args.input}")

    total, valid = generate_combinations(berries, args.threshold, args.output)
    logger.info(f"Done! {valid:,} / {total:,} combinations stored")


if __name__ == "__main__":
    main()
