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
uv run donut-solver -i <input-file> -n <max-results> -s <scores>
```

### Options

| Option | Description |
|--------|-------------|
| `-i, --input-file` | Input file: `4star` for 4star_berries.csv, `all` for all_berries.csv |
| `-n, --max-results` | Maximum number of results to find (must be >= 1) |
| `-s, --scores` | Score types to match. Can be specified multiple times. Valid values: `Sour`, `Sweet`, `Bitter`, `Spicy`, `Fresh`, or `All` |

### Examples

```bash
# Find 50 recipes using 4-star berries, matching on Sour scores
uv run donut-solver -i 4star -n 50 -s Sour

# Find 10 recipes using all berries, matching on Sweet and Spicy scores
uv run donut-solver -i all -n 10 -s Sweet -s Spicy

# Find 5 recipes matching any score type
uv run donut-solver -i 4star -n 5 -s All
```

## Files

- `donut_solver.py` - Finds optimal berry combinations that produce matching flavor scores above a threshold.
- `donut_finder.py` - GUI app with OCR to capture and log donut data from screen regions.
- `donut_finder_prototype.py` - Simpler snipping tool prototype for OCR text extraction.
