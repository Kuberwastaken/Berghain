import hashlib
import platform
import json
if platform.system() != "Windows":
    import fcntl
# --- Multi-terminal coordination helpers ---
def get_terminal_id():
    pid = os.getpid()
    return hashlib.md5(f"{pid}{time.time()}".encode()).hexdigest()[:8]

def safe_read_json(filename):
    max_retries = 10
    for attempt in range(max_retries):
        try:
            with open(filename, 'r') as f:
                if platform.system() != "Windows":
                    fcntl.flock(f.fileno(), fcntl.LOCK_SH)
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            if attempt == 0:
                return []
            time.sleep(random.uniform(0.1, 0.5))
    return []

def safe_append_json(filename, new_data):
    max_retries = 10
    for attempt in range(max_retries):
        try:
            with open(filename, 'a+') as f:
                if platform.system() != "Windows":
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                f.seek(0)
                try:
                    existing_data = json.load(f)
                except (json.JSONDecodeError, ValueError):
                    existing_data = []
                existing_data.extend(new_data)
                existing_data.sort(key=lambda x: x.get('results', [{}])[0][0] if x.get('results') else 0)
                f.seek(0)
                f.truncate()
                json.dump(existing_data, f, indent=2)
                return
        except Exception as e:
            print(f"JSON write attempt {attempt + 1} failed: {e}")
            time.sleep(random.uniform(0.1, 1.0))

def get_bounds_from_history(previous_rounds):
    # Use all results to narrow bounds
    all_results = []
    for round_data in previous_rounds:
        all_results.extend(round_data.get("results", []))
    successful_rates = [rate for rate, success in all_results if success]
    failed_rates = [rate for rate, success in all_results if not success]
    low = max(successful_rates) if successful_rates else 0.0
    high = min(failed_rates) if failed_rates else 0.6
    return low, high

def pick_rates_for_terminal(possible_rates, terminal_id, num_terminals=3):
    terminal_hash = int(hashlib.md5(terminal_id.encode()).hexdigest(), 16)
    terminal_index = terminal_hash % num_terminals
    my_rates = [possible_rates[i] for i in range(terminal_index, len(possible_rates), num_terminals)]
    return my_rates[:1]

def pick_next_rates(terminal_id, filename="error-percent.json", num_terminals=3):
    previous_rounds = safe_read_json(filename)
    lower_bound, upper_bound = get_bounds_from_history(previous_rounds)
    window = upper_bound - lower_bound
    if window > 0.2: step = 0.2
    elif window > 0.1: step = 0.1
    elif window > 0.05: step = 0.05
    elif window > 0.02: step = 0.02
    elif window > 0.01: step = 0.01
    else: step = window / 3 if window > 0 else 0.01
    possible_rates = [round(lower_bound + i * step, 3) for i in range(int((upper_bound - lower_bound) / step) + 1)]
    tested_rates = set()
    for round_data in previous_rounds:
        for rate, _ in round_data.get("results", []):
            tested_rates.add(rate)
    untested_rates = [r for r in possible_rates if r not in tested_rates]
    return pick_rates_for_terminal(untested_rates, terminal_id, num_terminals)

#!/usr/bin/env python3
import random
import os
import time
from typing import Dict, List, Any, Callable
from base import run_algorithm, log, close_logging

def algo_03_decision(
    constraints: List[Dict[str, Any]],
    attribute_statistics: Dict[str, Any],
    correlations: Dict[str, Dict[str, float]],
    admitted_count: int,
    rejected_count: int,
    next_person: Dict[str, Any],
    accepted_count: Dict[str, int],
    random_acceptance_rate: float = 0.0,
    seed: int = None
) -> bool:
    # Use person-specific random generator for reproducibility
    if seed is not None:
        person_rng = random.Random(seed * 10000 + admitted_count + rejected_count)
    else:
        person_rng = random
    remaining_spots = 1000 - admitted_count
    values = {}
    for constraint in constraints:
        attr_id = constraint["attribute"]
        min_count = constraint["minCount"]
        current_accepted = accepted_count.get(attr_id, 0)
        remaining_needed = min_count - current_accepted
        if remaining_needed <= 0:
            values[attr_id] = 0.0
        else:
            values[attr_id] = remaining_needed / remaining_spots
    person_attributes = next_person.get("attributes", {})
    total_value = 0.0
    for attr_id in values:
        if not person_attributes.get(attr_id, False):
            total_value += values[attr_id]
    if total_value >= 1.0:
        if person_rng.random() < random_acceptance_rate:
            return True
        else:
            return False
    return True

def run_parallel_games(scenario, rates, max_iterations=20000, algo_name="algo_03"):
    from base import run_algorithm, init_logging, close_logging
    import glob
    results = []
    num_trials = 3
    for rate in rates:
        trial_successes = []
        trial_logs = []
        for trial in range(num_trials):
            def algo_with_rate(*args, **kwargs):
                return algo_03_decision(*args, **kwargs, random_acceptance_rate=rate, seed=trial)
            print(f"Running with random acceptance rate: {rate*100:.2f}% (trial {trial+1})")
            run_algorithm(algo_with_rate, scenario=scenario, max_iterations=max_iterations, algo_name=f"{algo_name}_{int(rate*100)}_trial{trial+1}")
            log_files = sorted(glob.glob(f"logs/{algo_name}_{int(rate*100)}_trial{trial+1}_scenario_{scenario}_*.json"), reverse=True)
            log_file = log_files[0] if log_files else None
            trial_logs.append(log_file)
            success = False
            if log_file:
                success = check_success_from_log(log_file)
            trial_successes.append(success)
        # Majority voting for success
        overall_success = trial_successes.count(True) > (num_trials // 2)
        results.append((rate, overall_success, trial_logs))
    return results



def check_success_from_log(log_file):
    import json
    with open(log_file, "r") as f:
        data = json.load(f)
    for entry in data[::-1]:
        if "Game ended with status" in entry.get("message", ""):
            return "completed" in entry["message"]
    return False

def self_adjusting_algo(scenario, initial_rates=[0.2, 0.4], step=0.01, max_iterations=20000, max_rounds=10):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--num-terminals', type=int, default=3, help='Number of parallel terminals')
    parser.add_argument('--converge-threshold', type=float, default=0.001, help='Convergence threshold for bounds')
    args, _ = parser.parse_known_args()
    terminal_id = get_terminal_id()
    num_terminals = args.num_terminals
    converge_threshold = args.converge_threshold
    round_num = 0
    filename = "error-percent.json"
    while round_num < max_rounds:
        print(f"\n--- Round {round_num+1} --- Terminal {terminal_id}")
        previous_rounds = safe_read_json(filename)
        low, high = get_bounds_from_history(previous_rounds)
        window = high - low
        if window < converge_threshold:
            print(f"Converged! Window: {window:.5f} (low={low:.5f}, high={high:.5f})")
            break
        test_rates = pick_next_rates(terminal_id, filename, num_terminals)
        if not test_rates:
            print("No untested rates left for this terminal in current bounds.")
            break
        results = []
        for rate in test_rates:
            run_results = run_parallel_games(scenario, [rate], max_iterations=max_iterations)
            overall_success = run_results[0][1] if run_results else False
            trial_logs = run_results[0][2] if run_results else []
            num_failed = sum(1 for log_file in trial_logs if log_file and not check_success_from_log(log_file))
            print(f"Rate {rate*100:.2f}%: {'SUCCESS' if overall_success else 'FAILURE'} | Failed trials: {num_failed} / {len(trial_logs)}")
            results.append((rate, overall_success))
        # Update bounds after adding this round
        updated_rounds = previous_rounds + [{"results": results}]
        updated_low, updated_high = get_bounds_from_history(updated_rounds)
        round_data = {"round": round_num+1, "results": results, "bounds": {"low": updated_low, "high": updated_high}, "terminal": terminal_id}
        safe_append_json(filename, [round_data])
        round_num += 1
    print(f"\nTerminal {terminal_id} finished. Final bounds: low={updated_low:.5f}, high={updated_high:.5f}")

if __name__ == "__main__":
    # Prompt user for error rate
    while True:
        try:
            rate_str = input("Enter error rate to run with (in %, e.g. 8 for 8%): ").strip()
            error_rate = float(rate_str) / 100.0
        except Exception:
            print("Invalid input. Please enter a number.")
            continue
        print(f"Running algo-03 with error rate: {error_rate*100:.2f}%")
        try:
            run_parallel_games(scenario=2, rates=[error_rate], max_iterations=20000, algo_name="algo_03_manual")
            break
        except Exception as e:
            print(f"Run failed with error: {e}. Restarting...")
