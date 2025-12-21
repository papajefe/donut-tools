# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "loguru",
# ]
# ///

"""
Query the donut combinations database and generate a Markdown report.

Usage:
    uv run combo_query.py --output results.md
"""

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from combo_storage import read_binary, ComboRecord
from combinatorics import unrank_combination

logger.remove()
logger.add(
    sys.stderr,
    format=lambda r: f"<green>{{time:HH:mm:ss}}</green> | <level>{r['level'].name.lower():8}</level> | {{message}}\n",
)

FLAVORS = ["Sweet", "Spicy", "Sour", "Bitter", "Fresh"]
FLAVOR_INDEX = {name.lower(): i for i, name in enumerate(FLAVORS)}

# Four-star berries (high-value berries to optionally exclude)
FOUR_STAR_BERRIES = {
    "Hyper Coba Berry",
    "Hyper Payapa Berry",
    "Hyper Tanga Berry",
    "Hyper Charti Berry",
    "Hyper Kasib Berry",
    "Hyper Haban Berry",
    "Hyper Colbur Berry",
    "Hyper Babiri Berry",
    "Hyper Chilan Berry",
    "Hyper Roseli Berry",
}


@dataclass
class QueryResult:
    combo_index: int
    scores: tuple[int, int, int, int, int]
    berry_names: list[str]
    berry_counts: dict[str, int]
    uses_four_star: bool


def load_data(data_dir: Path) -> tuple[list[ComboRecord], dict]:
    """Load the binary data and metadata."""
    meta_path = data_dir / "donut_combos.meta.json"
    bin_path = data_dir / "donut_combos.bin.gz"

    with open(meta_path) as f:
        meta = json.load(f)

    logger.info(f"Loading {meta['filtered_count']:,} records from {bin_path}...")
    records, _ = read_binary(bin_path)
    logger.info(f"Loaded {len(records):,} records")

    return records, meta


def record_to_result(record: ComboRecord, meta: dict) -> QueryResult:
    """Convert a record to a query result with berry names."""
    n = meta["berry_count"]
    berry_indices = unrank_combination(record.combo_index, n, 8)
    berry_names = [meta["berries"][i]["name"] for i in berry_indices]
    berry_counts = Counter(berry_names)
    uses_four_star = any(name in FOUR_STAR_BERRIES for name in berry_names)

    return QueryResult(
        combo_index=record.combo_index,
        scores=record.scores,
        berry_names=berry_names,
        berry_counts=dict(berry_counts),
        uses_four_star=uses_four_star,
    )


def is_rainbow_with_flavor(scores: tuple, flavor_idx: int, min_score: int = 420) -> bool:
    """Check if the specified flavor matches another flavor, both >= min_score."""
    target_score = scores[flavor_idx]
    if target_score < min_score:
        return False

    for i, score in enumerate(scores):
        if i != flavor_idx and score == target_score and score >= min_score:
            return True
    return False


def get_matching_flavors(scores: tuple, flavor_idx: int, min_score: int = 420) -> list[str]:
    """Get the names of flavors that match the target flavor."""
    target_score = scores[flavor_idx]
    matches = []
    for i, score in enumerate(scores):
        if i != flavor_idx and score == target_score and score >= min_score:
            matches.append(FLAVORS[i])
    return matches


def format_berry_recipe(berry_counts: dict[str, int]) -> str:
    """Format berry counts as a readable recipe."""
    parts = [f"{count}x {name.replace('Hyper ', '').replace(' Berry', '')}"
             for name, count in sorted(berry_counts.items(), key=lambda x: (-x[1], x[0]))]
    return ", ".join(parts)


def format_scores(scores: tuple, highlight_idx: int | None = None, highlight_idxs: list[int] | None = None) -> str:
    """Format scores with optional highlighting."""
    highlight_set = set()
    if highlight_idx is not None:
        highlight_set.add(highlight_idx)
    if highlight_idxs is not None:
        highlight_set.update(highlight_idxs)

    parts = []
    for i, (name, score) in enumerate(zip(FLAVORS, scores)):
        if i in highlight_set:
            parts.append(f"**{name}: {score}**")
        else:
            parts.append(f"{name}: {score}")
    return " | ".join(parts)


def generate_table(results: list[QueryResult], title: str, highlight_flavor: str | None = None,
                   rainbow_flavor: str | None = None, max_rows: int = 20) -> str:
    """Generate a Markdown table from results."""
    if not results:
        return f"### {title}\n\n*No results found.*\n"

    lines = [f"### {title}"]
    lines.append(f"\n*Found {len(results):,} combinations. Showing top {min(len(results), max_rows)}.*\n")
    lines.append("| Recipe | Sweet | Spicy | Sour | Bitter | Fresh | Notes |")
    lines.append("|--------|-------|-------|------|--------|-------|-------|")

    # Sort by the relevant score (descending)
    if highlight_flavor:
        sort_idx = FLAVOR_INDEX[highlight_flavor.lower()]
        results = sorted(results, key=lambda r: r.scores[sort_idx], reverse=True)
    elif rainbow_flavor:
        sort_idx = FLAVOR_INDEX[rainbow_flavor.lower()]
        results = sorted(results, key=lambda r: r.scores[sort_idx], reverse=True)

    for result in results[:max_rows]:
        recipe = format_berry_recipe(result.berry_counts)

        # Determine which scores to bold
        bold_idxs = []
        notes = []

        if highlight_flavor:
            bold_idxs.append(FLAVOR_INDEX[highlight_flavor.lower()])
        if rainbow_flavor:
            idx = FLAVOR_INDEX[rainbow_flavor.lower()]
            bold_idxs.append(idx)
            matches = get_matching_flavors(result.scores, idx)
            for match in matches:
                bold_idxs.append(FLAVOR_INDEX[match.lower()])
            if matches:
                notes.append(f"Rainbow: {rainbow_flavor}={','.join(matches)}")

        # Format each score
        score_cells = []
        for i, score in enumerate(result.scores):
            if i in bold_idxs:
                score_cells.append(f"**{score}**")
            else:
                score_cells.append(str(score))

        note_text = "; ".join(notes) if notes else ""
        lines.append(f"| {recipe} | {' | '.join(score_cells)} | {note_text} |")

    return "\n".join(lines) + "\n"


def run_queries(records: list[ComboRecord], meta: dict) -> str:
    """Run all queries and generate the Markdown report."""
    logger.info("Converting records to results...")

    # Pre-filter and convert to results
    all_results: list[QueryResult] = []
    for record in records:
        result = record_to_result(record, meta)
        all_results.append(result)

    no_4star = [r for r in all_results if not r.uses_four_star]
    logger.info(f"Converted {len(all_results):,} results ({len(no_4star):,} without four-star)")

    sections = []
    sections.append("# Donut Combination Report\n")
    sections.append(f"*Generated from {meta['filtered_count']:,} valid combinations (threshold: {meta['threshold']})*\n")
    sections.append("""
## Key Insight

Without four-star berries, the **max possible score is 480** per flavor (8 × 60), and the **best rainbow score is only 300**. Four-star berries are essential for high-effectiveness donuts.

| Berry Type | Max Single Score | Example Berries |
|------------|------------------|-----------------|
| Four-star | 65-95 | Tanga (95 Sweet), Coba (95 Spicy), Kasib (95 Sour), Charti (95 Bitter), Payapa (95 Fresh) |
| Non-four-star | 60 | Occa (60 Sweet), Grepa (60 Spicy), Wacan (60 Sour), Passho (60 Bitter), Tamato (60 Fresh) |

**Four-star berries**: Coba, Payapa, Tanga, Charti, Kasib, Haban, Colbur, Babiri, Chilan, Roseli
""")
    sections.append("---\n")

    # Query 1: Sweet > 720
    sections.append("## High Sweet Score (> 720)\n")
    sweet_high = [r for r in all_results if r.scores[0] > 720]
    sections.append(generate_table(sweet_high, "All Berries", highlight_flavor="sweet"))

    # Query 1b: Sweet > 450 (no four-star)
    sections.append("## High Sweet Score (> 450, No Four-Star)\n")
    sections.append("*Max possible without four-star berries is 480*\n")
    sweet_high_no4star = [r for r in no_4star if r.scores[0] > 450]
    sections.append(generate_table(sweet_high_no4star, "Excluding Four-Star Berries", highlight_flavor="sweet"))

    # Query 2: Sour > 720
    sections.append("## High Sour Score (> 720)\n")
    sour_high = [r for r in all_results if r.scores[2] > 720]
    sections.append(generate_table(sour_high, "All Berries", highlight_flavor="sour"))

    # Query 2b: Sour > 450 (no four-star)
    sections.append("## High Sour Score (> 450, No Four-Star)\n")
    sections.append("*Max possible without four-star berries is 480*\n")
    sour_high_no4star = [r for r in no_4star if r.scores[2] > 450]
    sections.append(generate_table(sour_high_no4star, "Excluding Four-Star Berries", highlight_flavor="sour"))

    # Query 3: Sour + something else rainbow, both > 420
    sections.append("## Sour Rainbow (Sour matches another flavor, both > 420)\n")
    sour_rainbow = [r for r in all_results if is_rainbow_with_flavor(r.scores, 2, 420)]
    sections.append(generate_table(sour_rainbow, "All Berries", rainbow_flavor="sour"))

    # Query 3b: Sour rainbow > 250 (no four-star) - max achievable is ~300
    sections.append("## Sour Rainbow (> 250, No Four-Star)\n")
    sections.append("*Best achievable rainbow without four-star berries is ~300*\n")
    sour_rainbow_no4star = [r for r in no_4star if is_rainbow_with_flavor(r.scores, 2, 250)]
    sections.append(generate_table(sour_rainbow_no4star, "Excluding Four-Star Berries", rainbow_flavor="sour"))

    # Query 4: Sweet + something else rainbow, both > 420
    sections.append("## Sweet Rainbow (Sweet matches another flavor, both > 420)\n")
    sweet_rainbow = [r for r in all_results if is_rainbow_with_flavor(r.scores, 0, 420)]
    sections.append(generate_table(sweet_rainbow, "All Berries", rainbow_flavor="sweet"))

    # Query 4b: Sweet rainbow > 250 (no four-star) - max achievable is ~300
    sections.append("## Sweet Rainbow (> 250, No Four-Star)\n")
    sections.append("*Best achievable rainbow without four-star berries is ~300*\n")
    sweet_rainbow_no4star = [r for r in no_4star if is_rainbow_with_flavor(r.scores, 0, 250)]
    sections.append(generate_table(sweet_rainbow_no4star, "Excluding Four-Star Berries", rainbow_flavor="sweet"))

    # Summary stats
    sections.append("## Summary Statistics\n")
    sections.append("| Query | Count |")
    sections.append("|-------|-------|")
    sections.append(f"| Sweet > 720 (all) | {len(sweet_high):,} |")
    sections.append(f"| Sweet > 450 (no four-star) | {len(sweet_high_no4star):,} |")
    sections.append(f"| Sour > 720 (all) | {len(sour_high):,} |")
    sections.append(f"| Sour > 450 (no four-star) | {len(sour_high_no4star):,} |")
    sections.append(f"| Sour Rainbow > 420 (all) | {len(sour_rainbow):,} |")
    sections.append(f"| Sour Rainbow > 250 (no four-star) | {len(sour_rainbow_no4star):,} |")
    sections.append(f"| Sweet Rainbow > 420 (all) | {len(sweet_rainbow):,} |")
    sections.append(f"| Sweet Rainbow > 250 (no four-star) | {len(sweet_rainbow_no4star):,} |")
    sections.append("")

    return "\n".join(sections)


def main():
    parser = argparse.ArgumentParser(description="Query donut combinations and generate report")
    parser.add_argument(
        "--data-dir",
        "-d",
        type=Path,
        default=Path("data"),
        help="Directory containing the generated data files",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("results.md"),
        help="Output Markdown file",
    )
    args = parser.parse_args()

    records, meta = load_data(args.data_dir)
    report = run_queries(records, meta)

    with open(args.output, "w") as f:
        f.write(report)

    logger.info(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
