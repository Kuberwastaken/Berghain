#!/usr/bin/env python3
"""
Continuation script to resume a game from a specific person index.
Usage: python continue_game.py <game_id> <person_index>
"""
import sys
import requests
from typing import Dict, List, Any
from base import decide_and_next_with_retry, log, log_data, init_logging, close_logging

# Import the actual algorithm from algo-02.py
import importlib.util
import os

def import_algo_02_decision():
    """Dynamically import the algo_02_decision function from algo-02.py"""
    algo_file = os.path.join(os.path.dirname(__file__), "algo-02.py")
    spec = importlib.util.spec_from_file_location("algo_02", algo_file)
    algo_02 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(algo_02)
    return algo_02.algo_02_decision

BASE_URL = "https://berghain.challenges.listenlabs.ai"

def get_game_state(game_id):
    """Get current game state from the API"""
    url = f"{BASE_URL}/game-state?gameId={game_id}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error getting game state: {e}")
        return None

def continue_algorithm(game_id, start_person_index, max_iterations=20000):
    """Continue the algorithm from a specific person index"""
    log_filename = init_logging(algo_name=f"algo_02_continue_{start_person_index}", scenario="continue")
    print(f"Continuing Berghain Bouncer Challenge from person {start_person_index}")
    print(f"Game ID: {game_id}")
    print(f"Logs will be written to: {log_filename}")
    
    log(f"Continuing game {game_id} from person {start_person_index}")

    # Import the actual algorithm function from algo-02.py
    try:
        algo_02_decision = import_algo_02_decision()
        print("Successfully imported algo_02_decision from algo-02.py")
    except Exception as e:
        print(f"Failed to import algo_02_decision: {e}")
        return

    try:
        # Since we can't get game state, we'll need to make some assumptions
        # and try to continue directly
        print("Attempting to continue without game state...")
        
        # Make reasonable assumptions for constraints (common Berghain challenge setup)
        # These will be updated as we get responses from the API
        constraints = []  # Will be populated from API responses
        attribute_statistics = {}
        correlations = {}
        
        admitted_count = 0  # Will be updated from API responses
        rejected_count = 0
        status = "running"
        
        # Initialize accepted_count - will be estimated
        accepted_count = {}

        print(f"Starting continuation from person {start_person_index}")
        
        person_index = start_person_index
        decision_data = None
        current_person = None

        restart_count = 0
        max_restarts = 5

        while restart_count <= max_restarts and person_index <= max_iterations and status == "running":
            try:
                # Try to make a decision to get the current state
                # We'll start with accepting to get game data
                accept = True  # Start with accept to get initial data
                
                print(f"Attempting to continue from person {person_index}")
                
                # Use retry logic for API calls
                decision_data = decide_and_next_with_retry(game_id, person_index, accept=accept)
                
                # Update our knowledge from the API response
                if decision_data:
                    admitted_count = decision_data.get("admittedCount", admitted_count)
                    rejected_count = decision_data.get("rejectedCount", rejected_count)
                    status = decision_data.get("status", "running")
                    
                    # Try to extract constraints if available
                    if "constraints" in decision_data:
                        constraints = decision_data["constraints"]
                        accepted_count = {constraint["attribute"]: 0 for constraint in constraints}
                    
                    if "attributeStatistics" in decision_data:
                        attribute_statistics = decision_data["attributeStatistics"]
                        correlations = attribute_statistics.get("correlations", {})
                    
                    next_person = decision_data.get("nextPerson")
                    
                    print(f"Resumed successfully! Status: {status}, admitted: {admitted_count}, rejected: {rejected_count}")
                    
                    if not next_person:
                        print("No next person - game may be complete")
                        break
                    
                    current_person = next_person
                    person_index = next_person["personIndex"]
                    
                    log_data(decision_data, f"P{start_person_index:05d} RESUME")
                else:
                    print("No decision data received")
                    break

                # Now continue with the normal algorithm loop
                while person_index <= max_iterations and status == "running":
                    try:
                        if not current_person:
                            print("No current person data available")
                            break

                        # Use the algorithm to make decisions
                        if constraints:  # Only use algorithm if we have constraints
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
                            # Fallback decision if no constraints
                            accept = True

                        print(f"Making decision for person {person_index}: {'ACCEPT' if accept else 'REJECT'}")
                        
                        # Use retry logic for API calls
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
                        print(f"Status: {status}, admitted: {admitted_count}, rejected: {rejected_count}")

                        if not next_person:
                            print("No next person - game may be complete")
                            break

                        current_person = next_person
                        person_index = next_person["personIndex"]

                    except Exception as e:
                        error_msg = str(e)
                        log(f"Error during decision for person {person_index}: {error_msg}")
                        print(f"Error during decision for person {person_index}: {error_msg}")
                        
                        # Check if this is a persistent server error that requires restart
                        if "Persistent server errors" in error_msg and "restarting game" in error_msg:
                            restart_count += 1
                            if restart_count <= max_restarts:
                                log(f"Restarting continuation due to persistent server errors (attempt {restart_count}/{max_restarts})...")
                                print(f"Restarting continuation due to persistent server errors (attempt {restart_count}/{max_restarts})...")
                                break  # Break inner loop to restart
                            else:
                                print(f"Maximum restarts ({max_restarts}) reached during continuation. Giving up.")
                                return
                        else:
                            # For other errors, just break out
                            return
                
                # If we completed successfully, exit the restart loop
                break

            except Exception as e:
                error_msg = str(e)
                log(f"Error during initial continuation for person {person_index}: {error_msg}")
                print(f"Error during initial continuation for person {person_index}: {error_msg}")
                
                # Check if this is a persistent server error that requires restart
                if "Persistent server errors" in error_msg and "restarting game" in error_msg:
                    restart_count += 1
                    if restart_count <= max_restarts:
                        log(f"Restarting continuation due to persistent server errors (attempt {restart_count}/{max_restarts})...")
                        print(f"Restarting continuation due to persistent server errors (attempt {restart_count}/{max_restarts})...")
                        continue
                    else:
                        print(f"Maximum restarts ({max_restarts}) reached during continuation. Giving up.")
                        break
                else:
                    # For other errors, just break out
                    break

        # Final status
        if status in ["completed", "failed"] and decision_data:
            log_data(decision_data, f"FINAL ({status.upper()})")

        log(f"Game continuation ended with status: {status}, final person: {person_index}")
        print(f"Game continuation ended with status: {status}, final person: {person_index}")

    except Exception as e:
        log(f"Unexpected error during continuation: {e}")
        print(f"Unexpected error during continuation: {e}")
    finally:
        close_logging()

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python continue_game.py <game_id> <person_index>")
        print("Example: python continue_game.py 332eabb4-1d59-46cc-9a4e-8f7841da2e82 1091")
        sys.exit(1)
    
    game_id = sys.argv[1]
    try:
        person_index = int(sys.argv[2])
    except ValueError:
        print("Person index must be a number")
        sys.exit(1)
    
    continue_algorithm(game_id, person_index)
