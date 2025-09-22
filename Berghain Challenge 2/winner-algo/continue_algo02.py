#!/usr/bin/env python3
"""
Simple continuation script that imports algo_02_decision directly.
Usage: 
1. python continue_algo02.py <game_id> <person_index>
2. python continue_algo02.py "Error during decision for person 1873: 504 Server Error..."
"""
import sys
import re
import importlib.util
import os
from base import decide_and_next_with_retry, log, log_data, init_logging, close_logging

def import_algo_02_decision():
    """Import algo_02_decision from algo-02.py"""
    algo_file = os.path.join(os.path.dirname(__file__), "algo-02.py")
    spec = importlib.util.spec_from_file_location("algo_02", algo_file)
    algo_02 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(algo_02)
    return algo_02.algo_02_decision

def parse_error_message(error_msg):
    """Parse error message to extract game ID and person index"""
    pattern = r"gameId=([a-f0-9-]+)&personIndex=(\d+)"
    match = re.search(pattern, error_msg)
    
    if match:
        game_id = match.group(1)
        person_index = int(match.group(2))
        return game_id, person_index
    return None, None

def continue_with_algo02(game_id, start_person_index, max_iterations=20000):
    """Continue using the exact algo_02_decision function"""
    log_filename = init_logging(algo_name=f"algo_02_continue_{start_person_index}", scenario="continue")
    print(f"Continuing with algo-02.py algorithm from person {start_person_index}")
    print(f"Game ID: {game_id}")
    print(f"Logs will be written to: {log_filename}")
    
    log(f"Continuing game {game_id} from person {start_person_index} using algo_02_decision")

    # Import the algorithm function
    try:
        algo_02_decision = import_algo_02_decision()
        print("Successfully imported algo_02_decision from algo-02.py")
    except Exception as e:
        print(f"Failed to import algo_02_decision: {e}")
        return

    try:
        # Try to continue directly with a decision to get game state
        print("Attempting to resume game...")
        
        constraints = []
        attribute_statistics = {}
        correlations = {}
        admitted_count = 0
        rejected_count = 0
        status = "running"
        accepted_count = {}

        person_index = start_person_index
        current_person = None
        restart_count = 0
        max_restarts = 5

        while restart_count <= max_restarts and person_index <= max_iterations and status == "running":
            try:
                # First call to get game state
                accept = True  # Start with accept to get initial data
                print(f"Resuming from person {person_index}")
                
                decision_data = decide_and_next_with_retry(game_id, person_index, accept=accept)
                
                if decision_data:
                    admitted_count = decision_data.get("admittedCount", admitted_count)
                    rejected_count = decision_data.get("rejectedCount", rejected_count)
                    status = decision_data.get("status", "running")
                    
                    # Extract constraints from response if available
                    if "constraints" in decision_data:
                        constraints = decision_data["constraints"]
                        accepted_count = {constraint["attribute"]: 0 for constraint in constraints}
                    
                    if "attributeStatistics" in decision_data:
                        attribute_statistics = decision_data["attributeStatistics"]
                        correlations = attribute_statistics.get("correlations", {})
                    
                    next_person = decision_data.get("nextPerson")
                    
                    print(f"Resumed! Status: {status}, admitted: {admitted_count}, rejected: {rejected_count}")
                    log_data(decision_data, f"P{start_person_index:05d} RESUME")
                    
                    if not next_person:
                        print("No next person - game complete")
                        break
                    
                    current_person = next_person
                    person_index = next_person["personIndex"]
                else:
                    print("No decision data received")
                    break

                # Continue with the normal algorithm loop using the imported function
                while person_index <= max_iterations and status == "running":
                    try:
                        if not current_person:
                            print("No current person data")
                            break

                        # Use the imported algo_02_decision function
                        if constraints:
                            accept = algo_02_decision(
                                constraints=constraints,
                                attribute_statistics=attribute_statistics,
                                correlations=correlations,
                                admitted_count=admitted_count,
                                rejected_count=rejected_count,
                                next_person=current_person,
                                accepted_count=accepted_count
                            )
                        else:
                            accept = True  # Fallback

                        print(f"Person {person_index}: {'ACCEPT' if accept else 'REJECT'}")
                        
                        decision_data = decide_and_next_with_retry(game_id, person_index, accept=accept)
                        next_person = decision_data.get("nextPerson")

                        admitted_count = decision_data.get("admittedCount", admitted_count)
                        rejected_count = decision_data.get("rejectedCount", rejected_count)

                        if accept and current_person and current_person.get("attributes"):
                            for attr_id, has_attr in current_person.get("attributes", {}).items():
                                if has_attr and attr_id in accepted_count:
                                    accepted_count[attr_id] += 1

                        log_data(decision_data, f"P{person_index:05d} {'ACCEPT' if accept else 'REJECT'}")

                        status = decision_data.get("status", "running")
                        if person_index % 10 == 0:  # Print every 10th person
                            print(f"Status: {status}, admitted: {admitted_count}, rejected: {rejected_count}")

                        if not next_person:
                            print("No next person - game complete")
                            break

                        current_person = next_person
                        person_index = next_person["personIndex"]

                    except Exception as e:
                        error_msg = str(e)
                        log(f"Error during decision for person {person_index}: {error_msg}")
                        print(f"Error during decision for person {person_index}: {error_msg}")
                        
                        if "Persistent server errors" in error_msg and "restarting game" in error_msg:
                            restart_count += 1
                            if restart_count <= max_restarts:
                                log(f"Restarting due to persistent errors (attempt {restart_count}/{max_restarts})")
                                print(f"Restarting due to persistent errors (attempt {restart_count}/{max_restarts})")
                                break
                            else:
                                print(f"Maximum restarts reached. Giving up.")
                                return
                        else:
                            return
                
                break  # Exit restart loop if successful

            except Exception as e:
                error_msg = str(e)
                log(f"Error during initial continuation: {error_msg}")
                print(f"Error during initial continuation: {error_msg}")
                
                if "Persistent server errors" in error_msg and "restarting game" in error_msg:
                    restart_count += 1
                    if restart_count <= max_restarts:
                        continue
                    else:
                        break
                else:
                    break

        # Final status
        if status in ["completed", "failed"] and 'decision_data' in locals():
            log_data(decision_data, f"FINAL ({status.upper()})")

        log(f"Game continuation ended with status: {status}, final person: {person_index}")
        print(f"Game continuation ended with status: {status}, final person: {person_index}")

    except Exception as e:
        log(f"Unexpected error: {e}")
        print(f"Unexpected error: {e}")
    finally:
        close_logging()

if __name__ == "__main__":
    if len(sys.argv) != 2 and len(sys.argv) != 3:
        print("Usage:")
        print("  python continue_algo02.py <game_id> <person_index>")
        print("  python continue_algo02.py \"<error_message>\"")
        sys.exit(1)
    
    if len(sys.argv) == 3:
        game_id = sys.argv[1]
        try:
            person_index = int(sys.argv[2])
        except ValueError:
            print("Person index must be a number")
            sys.exit(1)
    else:
        error_msg = sys.argv[1]
        game_id, person_index = parse_error_message(error_msg)
        
        if not game_id or person_index is None:
            print("Could not parse game ID and person index from error message")
            sys.exit(1)
        
        print(f"Parsed: Game ID: {game_id}, Person Index: {person_index}")
    
    print(f"Continuing with algo-02.py algorithm...")
    continue_with_algo02(game_id, person_index)
