# Donut Tools

AI-written tools for optimizing Rainbow Donut recipes in Pokemon Legends Z-A.

See: [Make EVERY BERRY USEFUL with RAINBOW DONUTS in the Pokemon Legends ZA Mega Dimension DLC](https://www.youtube.com/watch?v=QOY5FLolJlU) by Papa Jefe

## Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```bash
uv sync
uv run donut-solver --help
```

## Usage

```bash
uv run donut-solver [options]
```

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `-i, --input-file` | `4star` | Input file: `4star` for 4star_berries.csv, `all` for all_berries.csv |
| `-n, --max-results` | `10` | Maximum number of results to find |
| `-s, --scores` | `All` | Score types to match: `Sour`, `Sweet`, `Bitter`, `Spicy`, `Fresh`, or `All` |

### Examples

```bash
# Run with defaults (4-star berries, 10 results, all scores)
uv run donut-solver

# Find 50 recipes using 4-star berries, matching on Sour scores
uv run donut-solver -i 4star -n 50 -s Sour

# Find 10 recipes using all berries, matching on Sweet and Spicy scores
uv run donut-solver -i all -n 10 -s Sweet Spicy

# Find 5 recipes matching any score type
uv run donut-solver -i 4star -n 5 -s All
```

## Files

- `donut_solver.py` - Finds optimal berry combinations that produce matching flavor scores above a threshold.
- `donut_finder.py` - GUI app with OCR to capture and log donut data from screen regions.
- `donut_finder_prototype.py` - Simpler snipping tool prototype for OCR text extraction.
