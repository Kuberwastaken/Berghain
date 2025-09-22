import argparse
import time
from constants import get_constraints, get_corr, get_distribution, get_frequencies
from dual_solver import DualThresholdSolver
from solvers import RejectAllSolver, GreedySolver, ConservativeSolver, BaseSolver

# DEFAULT_PLAYER_ID = "e44d1e27-daad-4003-bc7d-fbd97d992269" # david
DEFAULT_PLAYER_ID = "9c1a5884-2918-4c15-bb5d-f6b783d1df1b" # davidheineman.com

from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm

def run_single_trial(solver: BaseSolver, scenario, player_id, early_stop, thresholds):
    """Run a single trial of the game."""
    return solver.play_game(scenario, player_id, verbose=False, early_stop=early_stop, rejection_thresholds=thresholds)


def parse_thresholds(threshold_str: str):
    if not threshold_str:
        return None
    mapping = {}
    # Format like: 1=790,2=3260
    parts = [p.strip() for p in threshold_str.split(',') if p.strip()]
    for part in parts:
        if '=' in part:
            k, v = part.split('=', 1)
            try:
                mapping[int(k.strip())] = int(v.strip())
            except ValueError:
                pass
    return mapping or None


def main():
    """Main function with command line interface."""
    parser = argparse.ArgumentParser(description="Berghain Challenge Solver")
    parser.add_argument(
        "--scenario",
        type=int,
        choices=[1, 2, 3],
        default=1,
        help="Scenario to run (1, 2, or 3)",
    )
    parser.add_argument(
        "--player-id",
        type=str,
        default=DEFAULT_PLAYER_ID,
        help="Player ID for the game",
    )
    parser.add_argument("--trials", type=int, default=1, help="Number of trials to run")
    parser.add_argument(
        "--solver",
        type=str,
        choices=["greedy", "conservative", "lp", "dual", "rejectall"],
        default="dual",
        help="Solver strategy to use",
    )
    parser.add_argument(
        "--no-early-stop",
        action="store_true",
        help="Disable early stopping on rejection threshold exceed",
    )
    parser.add_argument(
        "--thresholds",
        type=str,
        default="",
        help="Override rejection thresholds e.g. '1=780,2=3200,3=4300' (strict upper bounds)",
    )

    args = parser.parse_args()

    early_stop = not args.no_early_stop
    custom_thresholds = parse_thresholds(args.thresholds)

    constraints = get_constraints(scenario=args.scenario)

    def create_solver():
        if args.solver == "dual":
            return DualThresholdSolver(
                attribute_frequencies=get_frequencies(scenario=args.scenario),
                correlation_matrix=get_corr(scenario=args.scenario),
                constraints=constraints,
                distribution=get_distribution(scenario=args.scenario),
                scenario=args.scenario,
            )
        elif args.solver == "rejectall":
            return RejectAllSolver()
        elif args.solver == "greedy":
            return GreedySolver()
        elif args.solver == "conservative":
            return ConservativeSolver()
        else:
            raise ValueError(args.solver)

    if args.trials == 1:
        # Single trial - run directly
        solver = create_solver()
        result = solver.play_game(args.scenario, args.player_id, verbose=True, early_stop=early_stop, rejection_thresholds=custom_thresholds)
        print(f"Result: {result} rejections")
    else:
        # Multiple trials - keep running until interrupted
        all_results = []
        batch_num = 1

        try:
            while True:
                print(f"\n=== Batch {batch_num} ===")
                batch_results = []

                with ThreadPoolExecutor() as executor:
                    futures = []
                    for i in range(args.trials):
                        solver = create_solver()
                        future = executor.submit(run_single_trial, solver, args.scenario, args.player_id, early_stop, custom_thresholds)
                        futures.append(future)

                    for future in tqdm(futures, desc=f"Running batch {batch_num}"):
                        try:
                            result = future.result()
                            batch_results.append(result)
                        except Exception as e:
                            print(f"Trial failed with error: {e}")
                            batch_results.append(float('-inf'))

                all_results.extend(batch_results)

                # Print batch statistics
                valid_batch_results = [r for r in batch_results if r != float('-inf')]
                if valid_batch_results:
                    avg_rejections = sum(valid_batch_results) / len(valid_batch_results)
                    min_rejections = min(valid_batch_results)
                    max_rejections = max(valid_batch_results)
                    success_rate = len(valid_batch_results) / len(batch_results)

                    print(f"Batch {batch_num} - Trials: {len(batch_results)}, Success: {success_rate:.1%}, Avg: {avg_rejections:.1f}, Min: {min_rejections}, Max: {max_rejections}")
                else:
                    print(f"Batch {batch_num} - All {len(batch_results)} trials failed")

                # Print cumulative statistics
                valid_all_results = [r for r in all_results if r != float('-inf')]
                if valid_all_results:
                    cumulative_avg = sum(valid_all_results) / len(valid_all_results)
                    cumulative_min = min(valid_all_results)
                    cumulative_max = max(valid_all_results)
                    cumulative_success_rate = len(valid_all_results) / len(all_results)

                    print(f"Cumulative - Trials: {len(all_results)}, Success: {cumulative_success_rate:.1%}, Avg: {cumulative_avg:.1f}, Min: {cumulative_min}, Max: {cumulative_max}")

                batch_num += 1

                # Wait 3 minutes before starting the next batch
                cooldown = 180
                for _ in tqdm(range(cooldown), desc="Cooldown before next batch", unit="s"):
                    time.sleep(1)

        except KeyboardInterrupt:
            print(f"\nStopped after {len(all_results)} total trials across {batch_num - 1} batches")

            # Final summary
            valid_results = [r for r in all_results if r != float('-inf')]
            if valid_results:
                final_avg = sum(valid_results) / len(valid_results)
                final_min = min(valid_results)
                final_max = max(valid_results)
                final_success_rate = len(valid_results) / len(all_results)

                print(f"Final Summary:")
                print(f"  Total trials: {len(all_results)}")
                print(f"  Success rate: {final_success_rate:.1%} ({len(valid_results)}/{len(all_results)})")
                print(f"  Average rejections: {final_avg:.1f}")
                print(f"  Min rejections: {final_min}")
                print(f"  Max rejections: {final_max}")
            else:
                print(f"All {len(all_results)} trials failed")


if __name__ == "__main__":
    main()
