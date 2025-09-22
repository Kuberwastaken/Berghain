#!/usr/bin/env python3
"""
Multi-threaded script to run all 4 bandit strategies on Scenario 1 SIMULTANEOUSLY
using direct Python imports for reliable threading.

Strategies:
1. BanditOptimizationStrategy (UCB-based) - Original successful strategy  
2. BanditThompsonStrategy (Thompson Sampling) - Bayesian approach
3. BanditGittinsStrategy (Gittins Index) - Optimal stopping theory
4. BanditGreedyStrategy (Epsilon-Greedy) - Simple exploration
"""

import threading
import time
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
import traceback

# Import strategies directly
from src.berghain_agent.api.client import BerghainAPIClient
from src.berghain_agent.game.engine import GameEngine
from src.berghain_agent.strategies.advanced import BanditOptimizationStrategy
from src.berghain_agent.strategies.bandit_variants import (
    BanditThompsonStrategy,
    BanditGittinsStrategy, 
    BanditGreedyStrategy
)

def run_bandit_strategy_thread(strategy, strategy_name: str, results_dict: Dict[str, Any], thread_id: int):
    """Run a specific bandit strategy on Scenario 1 in a separate thread."""
    print(f"🚀 [Thread {thread_id}] [{strategy_name}] Starting test...")
    
    start_time = time.time()
    
    try:
        # Each thread gets its own API client to avoid conflicts
        with BerghainAPIClient() as client:
            engine = GameEngine(client)
            
            print(f"⚡ [Thread {thread_id}] [{strategy_name}] Connected to API, starting game...")
            
            # Run the strategy on Scenario 1
            session = engine.play_game(strategy, scenario=1, verbose=False)
            
            end_time = time.time()
            duration = end_time - start_time
            
            # Extract results safely
            admitted = getattr(session, 'admittedCount', 0)
            rejected = getattr(session, 'rejectedCount', 0)
            success = getattr(session, 'isComplete', False)
            
            # Calculate performance metrics
            total_people = admitted + rejected
            acceptance_rate = (admitted / total_people * 100) if total_people > 0 else 0
            
            # Estimate constraint satisfaction
            # For S1: need 600 young, 600 well_dressed, venue capacity 1000
            constraints_satisfied = success and admitted >= 900  # Rough heuristic
            
            result_data = {
                "strategy": strategy_name,
                "thread_id": thread_id,
                "success": success,
                "admitted": admitted,
                "rejected": rejected,
                "total_people": total_people,
                "acceptance_rate": acceptance_rate,
                "constraints_satisfied": constraints_satisfied,
                "duration_seconds": duration,
                "timestamp": datetime.now().isoformat(),
                "error": None
            }
            
            print(f"✅ [Thread {thread_id}] [{strategy_name}] COMPLETED in {duration:.1f}s")
            print(f"    📊 Admitted: {admitted} | Rejected: {rejected} | Success: {success}")
            print(f"    🎯 Rate: {acceptance_rate:.1f}% | Constraints: {'✅' if constraints_satisfied else '❌'}")
            
            # Thread-safe result storage
            results_dict[strategy_name] = result_data
            
    except Exception as e:
        end_time = time.time()
        duration = end_time - start_time
        
        error_msg = str(e)
        print(f"❌ [Thread {thread_id}] [{strategy_name}] FAILED after {duration:.1f}s: {error_msg}")
        
        result_data = {
            "strategy": strategy_name,
            "thread_id": thread_id,
            "success": False,
            "error": error_msg,
            "duration_seconds": duration,
            "timestamp": datetime.now().isoformat(),
            "traceback": traceback.format_exc()
        }
        
        # Thread-safe result storage
        results_dict[strategy_name] = result_data

def main():
    print("🎯 4-BANDIT THREADED COMPARISON ON SCENARIO 1")
    print("=" * 70)
    print("Running all 4 Multi-Armed Bandit strategies SIMULTANEOUSLY...")
    print()
    
    # Define the 4 bandit strategies to test
    strategies = [
        (BanditOptimizationStrategy(confidence=1.9), "UCB Bandit (Original)"),
        (BanditThompsonStrategy(window_size=175), "Thompson Sampling"),
        (BanditGittinsStrategy(discount_factor=0.93), "Gittins Index"),
        (BanditGreedyStrategy(epsilon=0.2), "Epsilon-Greedy") #really good at 
    ]
    
    print("🤖 Strategies to test in parallel:")
    for i, (_, name) in enumerate(strategies, 1):
        print(f"  Thread {i}: {name}")
    print()
    
    # Create results directory if it doesn't exist
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    
    # Thread-safe results container
    results = {}
    threads = []
    
    total_start_time = time.time()
    
    print("🚀 Starting all threads simultaneously...")
    print("-" * 50)
    
    # Create and start all threads
    for i, (strategy, strategy_name) in enumerate(strategies):
        thread = threading.Thread(
            target=run_bandit_strategy_thread,
            args=(strategy, strategy_name, results, i+1),
            name=f"BanditThread-{i+1}-{strategy_name.replace(' ', '')}"
        )
        threads.append(thread)
        thread.start()
        
        # Small delay to stagger API connections
        time.sleep(1)
    
    print(f"⚡ All {len(threads)} threads started! Waiting for completion...")
    print()
    
    # Wait for all threads to complete
    for i, thread in enumerate(threads):
        thread.join()
        print(f"🔄 Thread {i+1} finished")
    
    total_duration = time.time() - total_start_time
    
    print("\n" + "=" * 70)
    print("🏆 THREADED COMPARISON RESULTS")
    print("=" * 70)
    
    # Analyze and rank results
    successful_results = []
    failed_results = []
    
    for strategy_name, result in results.items():
        if result.get("success", False):
            successful_results.append(result)
        else:
            failed_results.append(result)
    
    # Sort successful results by rejection count (ascending = better)
    successful_results.sort(key=lambda x: x.get("rejected", float('inf')))
    
    print(f"\n📊 PERFORMANCE RANKING (Scenario 1):")
    print("-" * 60)
    
    if successful_results:
        for i, result in enumerate(successful_results, 1):
            strategy = result["strategy"]
            thread_id = result["thread_id"]
            admitted = result.get("admitted", 0)
            rejected = result.get("rejected", 0)
            acceptance_rate = result.get("acceptance_rate", 0)
            constraints = "✅" if result.get("constraints_satisfied") else "❌"
            duration = result.get("duration_seconds", 0)
            
            print(f"🥇 RANK #{i}: {strategy} (Thread {thread_id})")
            print(f"    📊 Admitted: {admitted} | Rejected: {rejected}")
            print(f"    🎯 Acceptance Rate: {acceptance_rate:.1f}% | Constraints: {constraints}")
            print(f"    ⏱️  Duration: {duration:.1f}s")
            print()
        
        # Highlight the champion
        winner = successful_results[0]
        print(f"🏆 CHAMPION: {winner['strategy']}")
        print(f"    🎯 BEST SCORE: {winner.get('rejected', 'N/A')} rejections")
        print(f"    📈 Acceptance Rate: {winner.get('acceptance_rate', 0):.1f}%")
        print(f"    ✅ Constraints: {'Satisfied' if winner.get('constraints_satisfied') else 'Failed'}")
        
        # Compare to leaderboard (target: < 787 rejections)
        best_rejection = winner.get('rejected', float('inf'))
        if best_rejection < 787:
            improvement = 787 - best_rejection
            print(f"    🎉 LEADERBOARD READY! Beats leader by {improvement} rejections!")
        elif best_rejection < 900:
            needed = best_rejection - 787
            print(f"    📊 Close! Need {needed} fewer rejections to beat leaderboard")
        else:
            needed = best_rejection - 787
            print(f"    📊 Need {needed} fewer rejections to beat leaderboard")
    
    else:
        print("❌ No strategies completed successfully!")
    
    if failed_results:
        print(f"\n💥 FAILED STRATEGIES ({len(failed_results)}):")
        print("-" * 40)
        for result in failed_results:
            strategy = result["strategy"]
            thread_id = result["thread_id"]
            error = result.get("error", "Unknown error")
            duration = result.get("duration_seconds", 0)
            print(f"   ❌ {strategy} (Thread {thread_id}): {error}")
            print(f"      Duration: {duration:.1f}s")
    
    # Calculate summary statistics
    total_strategies = len(strategies)
    success_count = len(successful_results)
    success_rate = (success_count / total_strategies) * 100
    
    print(f"\n📈 EXECUTION SUMMARY:")
    print("-" * 30)
    print(f"   Total Strategies: {total_strategies}")
    print(f"   Successful: {success_count} ({success_rate:.1f}%)")
    print(f"   Failed: {len(failed_results)}")
    print(f"   Total Execution Time: {total_duration:.1f} seconds")
    print(f"   Average per Strategy: {total_duration/total_strategies:.1f} seconds")
    
    # Save comprehensive results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = results_dir / f"threaded_4_bandits_s1_{timestamp}.json"
    
    comprehensive_results = {
        "timestamp": datetime.now().isoformat(),
        "scenario": 1,
        "execution_type": "threaded",
        "total_strategies": total_strategies,
        "successful_strategies": success_count,
        "success_rate": success_rate,
        "total_duration_seconds": total_duration,
        "strategies_tested": [{"name": name, "thread": i+1} for i, (_, name) in enumerate(strategies)],
        "results": results,
        "ranking": [r["strategy"] for r in successful_results],
        "champion": successful_results[0]["strategy"] if successful_results else None,
        "leaderboard_target": 787,
        "champion_beats_leaderboard": successful_results[0].get("rejected", float('inf')) < 787 if successful_results else False
    }
    
    with open(results_file, 'w') as f:
        json.dump(comprehensive_results, f, indent=2)
    
    print(f"\n💾 Detailed results saved to: {results_file}")
    
    return comprehensive_results

if __name__ == "__main__":
    try:
        print("🎬 Starting threaded bandit comparison...")
        results = main()
        
        print("\n" + "=" * 70)
        print("🎯 THREADED 4-BANDIT COMPARISON COMPLETED!")
        print("=" * 70)
        
        # Final summary
        if results.get("champion"):
            champion = results["champion"]
            print(f"🏆 Champion Strategy: {champion}")
            if results.get("champion_beats_leaderboard"):
                print("🎉 READY FOR LEADERBOARD SUBMISSION!")
            else:
                print("📊 Continue optimizing for leaderboard")
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Test interrupted by user")
    except Exception as e:
        print(f"\n\n💥 Unexpected error: {e}")
        traceback.print_exc()
