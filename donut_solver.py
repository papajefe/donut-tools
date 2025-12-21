import argparse
import itertools
import os
import sys
import time
from collections import Counter

import numpy as np
import pandas as pd
from scipy.special import comb as combinations_with_replacement

# --- CONFIGURATION ---
SELECTION_SIZE = 8                  # Number of items to pick (r)
MIN_THRESHOLD = 400                 # Threshold ONLY applies to the value(s) that match
TARGET_MATCH_COUNT = 2              # E.g., 2 means we need at least 2 identical scores
REPORT_INTERVAL = 10000             # Report progress every N combinations checked
# ---------------------


VALID_SCORES = {"Sour", "Sweet", "Bitter", "Spicy", "Fresh"}


def validate_scores(values: list[str]) -> list[str] | str:
    """Validate score names, returning either 'All' or a list of score column names."""
    if len(values) == 1 and values[0].lower() == "all":
        return "All"

    invalid = [s for s in values if s not in VALID_SCORES]
    if invalid:
        raise argparse.ArgumentTypeError(
            f"Invalid score(s): {invalid}. Valid scores are: {sorted(VALID_SCORES)} or 'All'"
        )

    return [f"{s} Score" for s in values]


def solve_recipes(input_file: str, max_results: int, scores: list[str] | str):
    """Find donut recipes matching score criteria."""
    # Map input file choice to actual filename
    input_path = "4star_berries.csv" if input_file == "4star" else "all_berries.csv"

    # 1. Load and Prepare Data
    if not os.path.exists(input_path):
        sys.exit(f"Error: '{input_path}' not found.")

    df = pd.read_csv(input_path)
    score_columns = ["Sweet Score", "Spicy Score", "Sour Score", "Bitter Score", "Fresh Score"]

    # 1a. Set up Target Scores
    if scores == "All":
        target_score_indices = list(range(len(score_columns)))
        target_score_names_display = "ALL"
    else:
        target_score_indices = [score_columns.index(name) for name in scores]
        target_score_names_display = scores

    # Extract data
    items = []
    for _, row in df.iterrows():
        items.append({
            "name": row["Berry Name"],
            "scores": row[score_columns].to_numpy(dtype=int)
        })

    N = len(items) 
    R = SELECTION_SIZE 
    total_combinations = int(combinations_with_replacement(N + R - 1, R))
    
    print("-" * 50)
    print(f"Data: {N} entries | Selection Size: {R}")
    print(f"Total Combinations to check: {total_combinations:,}")
    print(f"Goal: Find {TARGET_MATCH_COUNT} identical scores (>= {MIN_THRESHOLD})")
    print(f"Filter: The match MUST involve one of these scores: {target_score_names_display}")
    print("-" * 50)


    # 2. Setup Generator and Timer
    comb_gen = itertools.combinations_with_replacement(items, R)
    matches_found = 0
    combinations_checked = 0
    start_time = time.time()
    
    # Time formatting helper (simplified)
    def format_time(seconds):
        if seconds == float('inf'):
            return "Calculating..."
        m, s = divmod(int(seconds), 60)
        h, m = divmod(m, 60)
        return f"{h:02d}h {m:02d}m {s:02d}s"

    
    for combo in comb_gen:
        combinations_checked += 1
        
        # --- PROGRESS REPORTING ---
        if combinations_checked % REPORT_INTERVAL == 0:
            elapsed_time = time.time() - start_time
            progress_percent = (combinations_checked / total_combinations) * 100
            
            if progress_percent > 0:
                estimated_total_time = elapsed_time / (combinations_checked / total_combinations)
                time_remaining = estimated_total_time - elapsed_time
            else:
                time_remaining = float('inf')

            print(f"| Progress: {progress_percent:6.2f}% | Checked: {combinations_checked:,} | Time Remaining: {format_time(time_remaining)}", end='\r')


        # 3. Solver Logic (Check ALL 5 scores for a match)
        vectors = np.array([item['scores'] for item in combo])
        total_scores = np.sum(vectors, axis=0)
        
        # We now check all 5 scores for duplicates
        score_counts = Counter(total_scores)
        
        # Find all values that meet the criteria (MATCH COUNT & THRESHOLD)
        all_potential_match_values = [
            val for val, count in score_counts.items() 
            if count >= TARGET_MATCH_COUNT and val >= MIN_THRESHOLD
        ]
        
        if not all_potential_match_values:
            continue # No match was found anywhere, skip to next combination

        # 4. Filter Logic (Does the match include a target score?)
        
        # Get the actual scores in the combination that are targeted (Sweet, Spicy, etc.)
        target_score_values = total_scores[target_score_indices]
        
        # Check if ANY of the potential match values is present in the target score values
        valid_match_values = [
            match_val for match_val in all_potential_match_values
            if match_val in target_score_values
        ]
        
        # If valid_match_values is not empty, it means we found a match AND the value
        # is present in one of the required target scores.
        if valid_match_values:
            matches_found += 1
            
            # Print the final result
            print("\n" + "=" * 50)
            print(f"✨ RECIPE #{matches_found} FOUND!")
            
            names = [item['name'] for item in combo]
            ingredient_counts = Counter(names)
            quantity_str = ", ".join([f"{qty}x {name}" for name, qty in ingredient_counts.items()])
            
            # Full score map for clarity
            full_score_map = dict(zip(score_columns, total_scores))

            print(f"Ingredients: {quantity_str}")
            print(f"Final Scores: {full_score_map}")
            print(f"Success Logic: The value(s) {valid_match_values} appeared {TARGET_MATCH_COUNT}+ times (incl. a targeted score) and met the threshold.")
            print("=" * 50)
            
            # Optional: Stop after hitting max results
            if matches_found >= max_results:
                print(f"\n(Stopping after {max_results} results.)")
                break

    # Final Summary
    print("\n" + "#" * 50)
    print(f"Scan complete. Total time taken: {format_time(time.time() - start_time)}")
    print(f"Total combinations checked: {combinations_checked:,}")
    print(f"Total recipes found: {matches_found}")
    print("#" * 50)

def main():
    parser = argparse.ArgumentParser(description="Find donut recipes matching score criteria.")
    parser.add_argument(
        "--input-file", "-i",
        choices=["4star", "all"],
        default="4star",
        help="Input file: '4star' for 4star_berries.csv, 'all' for all_berries.csv (default: 4star)",
    )
    parser.add_argument(
        "--max-results", "-n",
        type=int,
        default=10,
        help="Maximum number of results to find (default: 10)",
    )
    parser.add_argument(
        "--scores", "-s",
        nargs="+",
        default=["All"],
        help="Score types to match (Sour/Sweet/Bitter/Spicy/Fresh) or 'All' (default: All)",
    )

    args = parser.parse_args()

    if args.max_results < 1:
        parser.error("--max-results must be >= 1")

    scores = validate_scores(args.scores)
    solve_recipes(args.input_file, args.max_results, scores)


if __name__ == "__main__":
    main()