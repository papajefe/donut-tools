# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "loguru",
# ]
# ///

"""
Generate a detailed Sour donut report with sections for each score value.

Usage:
    uv run sour_report.py --output sour_donuts.md --min-score 400
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from loguru import logger

from combo_storage import read_binary
from combinatorics import unrank_combination

logger.remove()
logger.add(
    sys.stderr,
    format=lambda r: f"<green>{{time:HH:mm:ss}}</green> | <level>{r['level'].name.lower():8}</level> | {{message}}\n",
)

FLAVORS = ["Sweet", "Spicy", "Sour", "Bitter", "Fresh"]
SOUR_INDEX = 2

FOUR_STAR_BERRIES = {
    "Hyper Coba Berry", "Hyper Payapa Berry", "Hyper Tanga Berry",
    "Hyper Charti Berry", "Hyper Kasib Berry", "Hyper Haban Berry",
    "Hyper Colbur Berry", "Hyper Babiri Berry", "Hyper Chilan Berry",
    "Hyper Roseli Berry",
}


def format_recipe(berry_names: list[str]) -> str:
    """Format berry names as a recipe string."""
    counts = Counter(berry_names)
    parts = [f"{c}x {name[6:-6]}" for name, c in sorted(counts.items(), key=lambda x: (-x[1], x[0]))]
    return ", ".join(parts)


def has_four_star(berry_names: list[str]) -> bool:
    return any(name in FOUR_STAR_BERRIES for name in berry_names)


def has_kasib(berry_names: list[str]) -> bool:
    return "Hyper Kasib Berry" in berry_names


def generate_report(data_dir: Path, min_score: int) -> str:
    meta_path = data_dir / "donut_combos.meta.json"
    bin_path = data_dir / "donut_combos.bin.gz"

    with open(meta_path) as f:
        meta = json.load(f)

    logger.info(f"Loading records from {bin_path}...")
    records, _ = read_binary(bin_path)
    logger.info(f"Loaded {len(records):,} records")

    # Group by Sour score
    by_sour_score: dict[int, list] = defaultdict(list)

    logger.info("Grouping by Sour score (excluding Kasib recipes)...")
    for record in records:
        sour_score = record.scores[SOUR_INDEX]
        if sour_score >= min_score:
            berry_indices = unrank_combination(record.combo_index, meta["berry_count"], 8)
            berry_names = [meta["berries"][i]["name"] for i in berry_indices]

            # Skip recipes with Kasib (always use 8x Kasib instead)
            if has_kasib(berry_names):
                continue

            by_sour_score[sour_score].append({
                "recipe": format_recipe(berry_names),
                "scores": record.scores,
                "has_four_star": has_four_star(berry_names),
            })

    # Filter: if a section has non-4* recipes, exclude all 4* recipes from that section
    logger.info("Filtering sections with non-4* alternatives...")
    for score in by_sour_score:
        combos = by_sour_score[score]
        has_non_4star = any(not c["has_four_star"] for c in combos)
        if has_non_4star:
            by_sour_score[score] = [c for c in combos if not c["has_four_star"]]

    # Remove empty sections
    by_sour_score = {k: v for k, v in by_sour_score.items() if v}

    logger.info(f"Found {len(by_sour_score)} unique Sour scores >= {min_score}")

    # Build report
    lines = []
    lines.append("# Sour Donut Combinations\n")
    lines.append(f"*All combinations with Sour score >= {min_score}*\n")
    lines.append("""
## Filtering Rules

1. **Kasib excluded**: All recipes with Kasib are excluded (use 8x Kasib for max Sour = 760)
2. **Prefer non-4★**: If a score has any non-four-star recipes, only those are shown
3. **Four-star only**: Sections showing four-star recipes have no non-4★ alternatives

## Key

- **Bold scores** indicate rainbow donuts (Sour matches another flavor)
- Scores shown as: Sweet | Spicy | **Sour** | Bitter | Fresh
""")
    lines.append("---\n")

    # Table of contents
    lines.append("## Contents\n")
    for score in sorted(by_sour_score.keys(), reverse=True):
        count = len(by_sour_score[score])
        lines.append(f"- [Sour = {score}](#{score}) ({count} combinations)")
    lines.append("")

    # Each score section
    for score in sorted(by_sour_score.keys(), reverse=True):
        combos = by_sour_score[score]
        lines.append(f"---\n")
        lines.append(f"## Sour = {score} <a id=\"{score}\"></a>\n")
        lines.append(f"*{len(combos)} combinations*\n")

        # Sort: non-four-star first, then by recipe name
        combos.sort(key=lambda c: (c["has_four_star"], c["recipe"]))

        lines.append("| Recipe | Sweet | Spicy | Sour | Bitter | Fresh | Rainbow |")
        lines.append("|--------|-------|-------|------|--------|-------|---------|")

        for combo in combos:
            recipe = combo["recipe"]
            scores = combo["scores"]
            sour = scores[SOUR_INDEX]

            # Check for rainbow (sour matches another flavor)
            rainbow_flavors = []
            for i, s in enumerate(scores):
                if i != SOUR_INDEX and s == sour:
                    rainbow_flavors.append(FLAVORS[i])

            # Format scores, bold sour and matching flavors
            score_cells = []
            for i, s in enumerate(scores):
                if i == SOUR_INDEX or (s == sour and i != SOUR_INDEX):
                    score_cells.append(f"**{s}**")
                else:
                    score_cells.append(str(s))

            rainbow_text = ", ".join(rainbow_flavors) if rainbow_flavors else ""

            lines.append(f"| {recipe} | {' | '.join(score_cells)} | {rainbow_text} |")

        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Generate Sour donut report")
    parser.add_argument(
        "--data-dir", "-d",
        type=Path,
        default=Path("data"),
        help="Directory containing the generated data files",
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=Path("sour_donuts.md"),
        help="Output Markdown file",
    )
    parser.add_argument(
        "--min-score", "-m",
        type=int,
        default=400,
        help="Minimum Sour score to include",
    )
    args = parser.parse_args()

    report = generate_report(args.data_dir, args.min_score)

    with open(args.output, "w") as f:
        f.write(report)

    logger.info(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
