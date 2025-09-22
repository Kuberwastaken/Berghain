"""Main script for the Berghain Challenge AI Agent - Focused on Advanced Strategies."""

import typer
from typing import Optional
from rich.console import Console
from rich.panel import Panel

from src.berghain_agent.api.client import BerghainAPIClient
from src.berghain_agent.game.engine import GameEngine
from src.berghain_agent.strategies.advanced import (
    BanditOptimizationStrategy
)
from src.berghain_agent.strategies.bandit_variants import (
    BanditThompsonStrategy,
    BanditGittinsStrategy,
    BanditGreedyStrategy
)
from src.berghain_agent.strategies.persistent_bandit import (
    PersistentBanditStrategy
)

console = Console()
app = typer.Typer(help="Berghain Challenge AI Agent - Advanced Mathematical Strategies")


@app.command("test-api")
def test_api():
    """Test the API connection."""
    console.print("[blue]🔗 Testing API connection...[/blue]")
    
    try:
        with BerghainAPIClient() as client:
            # Try to create a game to test the connection
            response = client.client.get("https://berghain.challenges.listenlabs.ai/health")
            if response.status_code == 200:
                console.print("[green]✅ API connection successful![/green]")
            else:
                console.print(f"[yellow]⚠️ API responded with status: {response.status_code}[/yellow]")
    except Exception as e:
        console.print(f"[red]❌ API connection failed: {e}[/red]")


@app.command("list")
def list_strategies():
    """List all available strategies."""
    console.print("[blue]📋 Available Advanced Strategies:[/blue]")
    
    strategies = {
        "bandit": "Bandit Optimization Strategy (UCB-based)",
        "bandit-persistent": "Persistent Bandit Strategy (learns across games)",
        "bandit-thompson": "Thompson Sampling Bandit Strategy (Bayesian)",
        "bandit-gittins": "Gittins Index Bandit Strategy (Optimal Stopping)",
        "bandit-greedy": "Epsilon-Greedy Bandit Strategy (Simple Exploration)"
    }
    
    for name, description in strategies.items():
        console.print(f"  • [green]{name}[/green]: {description}")


@app.command("play")
def play_game(
    strategy: str = typer.Argument(help="Strategy name (bandit, bandit-persistent, bandit-thompson, bandit-gittins, bandit-greedy)"),
    scenario: int = typer.Option(1, help="Scenario number (1-3)"),
    verbose: bool = typer.Option(True, help="Show detailed progress"),
    loop: bool = typer.Option(False, help="Keep running games continuously")
):
    """Play a single game with the specified strategy."""
    
    # Create strategy instance
    strategy_map = {
        # Multi-Armed Bandit strategies
        "bandit": BanditOptimizationStrategy(),                    # UCB-based (original)
        "bandit-persistent": PersistentBanditStrategy(),           # UCB with memory across games
        "bandit-thompson": BanditThompsonStrategy(),              # Thompson Sampling
        "bandit-gittins": BanditGittinsStrategy(),                # Gittins Index  
        "bandit-greedy": BanditGreedyStrategy(),                  # Epsilon-Greedy
    }
    
    if strategy not in strategy_map:
        console.print(f"[red]❌ Unknown strategy: {strategy}[/red]")
        console.print(f"Available strategies: {', '.join(strategy_map.keys())}")
        return
    
    selected_strategy = strategy_map[strategy]
    
    console.print(f"[blue]🎮 Playing scenario {scenario} with {selected_strategy.name} strategy[/blue]")
    
    if loop:
        console.print("[yellow]🔄 CONTINUOUS LOOP MODE - Press Ctrl+C to stop[/yellow]")
        game_count = 0
        best_rejection_count = float('inf')
        successful_runs = 0
        
        try:
            while True:
                game_count += 1
                console.print(f"\n[cyan]--- GAME #{game_count} ---[/cyan]")
                
                with BerghainAPIClient() as client:
                    engine = GameEngine(client)
                    
                    # Initialize strategy for new game if it's persistent
                    if hasattr(selected_strategy, 'start_new_game'):
                        selected_strategy.start_new_game(scenario)
                    
                    session = engine.play_game(selected_strategy, scenario, verbose=verbose)
                    
                    # End game cleanup for persistent strategies
                    if hasattr(selected_strategy, 'end_game'):
                        selected_strategy.end_game()
                    
                    # Track results
                    if session.isComplete:
                        successful_runs += 1
                        if session.rejectedCount < best_rejection_count:
                            best_rejection_count = session.rejectedCount
                            console.print(f"[green]🏆 NEW BEST: {best_rejection_count} rejections![/green]")
                        
                        console.print(f"[green]✅ SUCCESS: {session.rejectedCount} rejections[/green]")
                    else:
                        console.print(f"[red]❌ FAILED: {session.rejectedCount} rejections[/red]")
                    
                    # Running statistics
                    success_rate = (successful_runs / game_count) * 100
                    console.print(f"[blue]📊 Stats: {successful_runs}/{game_count} wins ({success_rate:.1f}%), Best: {best_rejection_count if best_rejection_count != float('inf') else 'None'}[/blue]")
                    
                    # Save each result with game number
                    filename = f"loop_results_scenario_{scenario}_{strategy}_game_{game_count}.json"
                    engine.save_results(filename)
                
        except KeyboardInterrupt:
            console.print(f"\n[yellow]🛑 Loop stopped by user after {game_count} games[/yellow]")
            console.print(f"[blue]Final stats: {successful_runs}/{game_count} wins, Best: {best_rejection_count if best_rejection_count != float('inf') else 'None'}[/blue]")
    
    else:
        with BerghainAPIClient() as client:
            engine = GameEngine(client)
            session = engine.play_game(selected_strategy, scenario, verbose=verbose)
            
            # Save results
            filename = f"results_scenario_{scenario}_{strategy}.json"
            engine.save_results(filename)


@app.command("benchmark")
def benchmark_strategies(
    scenario: int = typer.Option(1, help="Scenario number (1-3)"),
    runs: int = typer.Option(3, help="Number of runs per strategy")
):
    """Benchmark all advanced strategies against each other."""
    
    # Available bandit strategies with different configurations for comprehensive testing
    all_strategies = [
        # UCB Bandit variants
        BanditOptimizationStrategy(confidence=1.0),
        BanditOptimizationStrategy(confidence=1.5),
        BanditOptimizationStrategy(confidence=2.0),
        # Persistent Bandit (learns across games)
        PersistentBanditStrategy(confidence=1.9),
        # Thompson Sampling variants
        BanditThompsonStrategy(window_size=150),
        BanditThompsonStrategy(window_size=200),
        # Gittins Index variants
        BanditGittinsStrategy(discount_factor=0.95),
        BanditGittinsStrategy(discount_factor=0.99),
        # Epsilon-Greedy variants
        BanditGreedyStrategy(epsilon=0.05),
        BanditGreedyStrategy(epsilon=0.1),
        BanditGreedyStrategy(epsilon=0.15),
    ]
    
    console.print(Panel(
        f"[bold green]🏆 ADVANCED STRATEGY BENCHMARK[/bold green]\n"
        f"Scenario: {scenario}\n"
        f"Strategies: {len(all_strategies)}\n"
        f"Runs per strategy: {runs}",
        title="🤖 Benchmark Testing",
        border_style="green"
    ))
    
    results = {}
    
    with BerghainAPIClient() as client:
        engine = GameEngine(client)
        
        for strategy in all_strategies:
            console.print(f"\n[yellow]🎯 Testing {strategy.name}...[/yellow]")
            
            strategy_results = []
            for run in range(runs):
                console.print(f"  Run {run + 1}/{runs}")
                try:
                    session = engine.play_game(strategy, scenario, verbose=False)
                    
                    result = {
                        'run': run + 1,
                        'success': session.isComplete and session.admittedCount == 1000,
                        'admitted': session.admittedCount,
                        'rejected': session.rejectedCount,
                        'strategy': strategy.name
                    }
                    strategy_results.append(result)
                    
                    status = "✅ SUCCESS" if result['success'] else "❌ FAILED"
                    console.print(f"    {status}: {result['rejected']} rejections")

                except Exception as e:
                    console.print(f"    [red]💥 Error: {e}[/red]")
                    strategy_results.append({
                        'run': run + 1,
                        'success': False,
                        'error': str(e),
                        'strategy': strategy.name
                    })
            
            results[strategy.name] = strategy_results
    
    # Display summary
    console.print("\n[bold blue]📊 BENCHMARK SUMMARY[/bold blue]")
    for strategy_name, strategy_results in results.items():
        successful = [r for r in strategy_results if r.get('success', False)]
        success_rate = len(successful) / len(strategy_results) * 100
        
        if successful:
            avg_rejections = sum(r['rejected'] for r in successful) / len(successful)
            best_rejections = min(r['rejected'] for r in successful)
            console.print(f"  • {strategy_name}: {success_rate:.1f}% success, "
                         f"avg {avg_rejections:.1f} rejections, best {best_rejections}")
        else:
            console.print(f"  • {strategy_name}: 0% success")


@app.command("multi-scenario")
def multi_scenario_test(
    strategies: str = typer.Option("bandit", help="Comma-separated strategy names"),
    runs_per_scenario: int = typer.Option(1, help="Number of runs per scenario")
):
    """Test strategies across all scenarios (S1, S2, S3)."""
    
    console.print(Panel(
        f"[bold green]🌟 MULTI-SCENARIO TESTING[/bold green]\n"
        f"Strategies: {strategies}\n"
        f"Scenarios: 1, 2, 3\n"
        f"Runs per scenario: {runs_per_scenario}",
        title="🚀 Cross-Scenario Analysis", 
        border_style="blue"
    ))
    
    strategy_names = [s.strip() for s in strategies.split(",")]
    
    # Build strategy map
    all_strategies = {
        "bandit": BanditOptimizationStrategy(),
        "bandit-persistent": PersistentBanditStrategy(),
        "bandit-thompson": BanditThompsonStrategy(),
        "bandit-gittins": BanditGittinsStrategy(),
        "bandit-greedy": BanditGreedyStrategy()
    }
    
    # Filter requested strategies
    test_strategies = []
    for name in strategy_names:
        if name in all_strategies:
            test_strategies.append((name, all_strategies[name]))
        else:
            console.print(f"[red]⚠️ Unknown strategy: {name}[/red]")
    
    if not test_strategies:
        console.print("[red]❌ No valid strategies specified![/red]")
        return
    
    results = {}
    
    with BerghainAPIClient() as client:
        engine = GameEngine(client)
        
        for strategy_name, strategy in test_strategies:
            console.print(f"\n[bold cyan]🎯 Testing {strategy.name}[/bold cyan]")
            results[strategy_name] = {}
            
            for scenario in [1, 2, 3]:
                console.print(f"  [yellow]Scenario {scenario}[/yellow]")
                scenario_results = []
                
                for run in range(runs_per_scenario):
                    console.print(f"    Run {run + 1}/{runs_per_scenario}")
                    try:
                        session = engine.play_game(strategy, scenario, verbose=False)
                        
                        result = {
                            'run': run + 1,
                            'scenario': scenario,
                            'success': session.isComplete and session.admittedCount == 1000,
                            'admitted': session.admittedCount,
                            'rejected': session.rejectedCount,
                            'strategy': strategy.name
                        }
                        scenario_results.append(result)
                        
                        status = "✅ SUCCESS" if result['success'] else "❌ FAILED"
                        console.print(f"      {status}: {result['rejected']} rejections")
                        
                    except Exception as e:
                        console.print(f"      [red]💥 Error: {e}[/red]")
                        scenario_results.append({
                            'run': run + 1,
                            'scenario': scenario,
                            'success': False,
                            'error': str(e),
                            'strategy': strategy.name
                        })
                
                results[strategy_name][f'S{scenario}'] = scenario_results
    
    # Display cross-scenario summary
    console.print("\n[bold blue]🌟 CROSS-SCENARIO SUMMARY[/bold blue]")
    for strategy_name, strategy_data in results.items():
        console.print(f"\n[cyan]{strategy_name.upper()}:[/cyan]")
        total_success = 0
        total_runs = 0
        
        for scenario_key, scenario_results in strategy_data.items():
            successful = [r for r in scenario_results if r.get('success', False)]
            success_rate = len(successful) / len(scenario_results) * 100
            total_success += len(successful)
            total_runs += len(scenario_results)
            
            if successful:
                avg_rejections = sum(r['rejected'] for r in successful) / len(successful)
                console.print(f"  {scenario_key}: {success_rate:.1f}% success, avg {avg_rejections:.1f} rejections")
            else:
                console.print(f"  {scenario_key}: 0% success")
        
        overall_success = total_success / total_runs * 100 if total_runs > 0 else 0
        console.print(f"  [bold]OVERALL: {overall_success:.1f}% success rate[/bold]")


if __name__ == "__main__":
    app()
