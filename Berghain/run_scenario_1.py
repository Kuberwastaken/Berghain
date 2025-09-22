#!/usr/bin/env python3
from runner_1 import run_game_scenario_1
import time

# Your specific parameters for Scenario 1
base_url = "https://berghain.challenges.listenlabs.ai"
scenario = 1
player_id = "9c1a5884-2918-4c15-bb5d-f6b783d1df1b"
seed = 42
samples = 300_000

run_counter = 0

while True:
    run_counter += 1
    print(f"Starting SCENARIO {scenario} (run #{run_counter})")
    print(f"Player ID: {player_id}")
    print(f"Base URL: {base_url}")
    print("-" * 50)

    try:
        result = run_game_scenario_1(
            base_url=base_url,
            scenario=scenario,
            player_id=player_id,
            seed=seed,
            samples=samples
        )
        print("Game completed!")
        print(f"Status: {result['status']}")
        if result['status'] == 'completed':
            print(f"Rejected count: {result.get('rejectedCount')}")
            print("SUCCESS: All constraints satisfied!")
        elif result['status'] == 'failed':
            print(f"Reason: {result.get('reason')}")
            if 'rejectedCount' in result:
                print(f"Rejected count: {result['rejectedCount']}")
    except KeyboardInterrupt:
        print("Interrupted by user. Exiting loop.")
        break
    except Exception as e:
        print(f"Error running game: {e}")
        import traceback
        traceback.print_exc()

    # short delay to avoid hammering API
    time.sleep(2)
