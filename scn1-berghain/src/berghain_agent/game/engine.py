"""Game engine for running Berghain Challenge strategies."""

import time
from typing import Dict, List, Optional, Tuple
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
import json

from ..api.client import BerghainAPIClient
from ..api.models import GameSession, GameDecision, Person, GameStateRunning
from ..strategies.base import Strategy

console = Console()


class GameEngine:
    """Engine for running games with different strategies."""
    
    def __init__(self, api_client: BerghainAPIClient):
        self.api_client = api_client
        self.session_history: List[GameSession] = []
    
    def play_game(
        self, 
        strategy: Strategy, 
        scenario: int, 
        max_moves: int = 20000,
        verbose: bool = True
    ) -> GameSession:
        """
        Play a single game using the specified strategy.
        
        Args:
            strategy: The strategy to use for decisions
            scenario: Scenario number (1, 2, or 3)
            max_moves: Maximum number of moves before giving up
            verbose: Whether to show detailed progress
            
        Returns:
            Complete GameSession with results
        """
        if verbose:
            console.print(Panel(
                f"[bold blue]🎮 Starting Game - Scenario {scenario}[/bold blue]\n"
                f"Strategy: [bold]{strategy.name}[/bold]\n"
                f"Target: Fill venue with 1000 people while satisfying constraints",
                title="🎭 Berghain Challenge",
                border_style="blue"
            ))
        
        # Reset strategy state
        strategy.reset()
        
        # Create new game
        game_response = self.api_client.create_game(scenario)
        
        # Initialize session tracking
        session = GameSession(
            gameId=game_response.gameId,
            scenario=scenario,
            playerId=self.api_client.player_id,
            constraints=game_response.constraints,
            attributeStatistics=game_response.attributeStatistics
        )
        
        if verbose:
            self._display_game_info(session)
        
        # Get first person
        game_state = self.api_client.get_first_person(session.gameId)
        
        move_count = 0
        current_stats = {attr: 0 for attr in session.attributeStatistics.relativeFrequencies}
        
        # Main game loop
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console if verbose else None,
            disable=not verbose
        ) as progress:
            
            if verbose:
                task = progress.add_task("Playing game...", total=1000)
            
            while game_state.status == "running" and move_count < max_moves:
                if not isinstance(game_state, GameStateRunning):
                    break
                
                person = game_state.nextPerson
                
                # Make decision using strategy
                accept, reasoning = strategy.make_decision(person, session, current_stats)
                
                # Record decision
                decision = GameDecision(accept=accept, reasoning=reasoning)
                session.decisions.append(decision)
                session.people.append(person)
                
                # Update local stats tracking
                if accept:
                    session.admittedCount += 1
                    for attr, value in person.attributes.items():
                        if value:
                            current_stats[attr] = current_stats.get(attr, 0) + 1
                else:
                    session.rejectedCount += 1
                
                # Make API call
                game_state = self.api_client.make_decision_and_get_next(
                    session.gameId, person.personIndex, accept
                )
                
                # Update session with API response
                if hasattr(game_state, 'admittedCount'):
                    session.admittedCount = game_state.admittedCount
                if hasattr(game_state, 'rejectedCount'):
                    session.rejectedCount = game_state.rejectedCount
                
                move_count += 1
                
                # Update progress
                if verbose and move_count % 50 == 0:
                    progress.update(
                        task,
                        completed=session.admittedCount,
                        description=f"Admitted: {session.admittedCount}, Rejected: {session.rejectedCount}"
                    )
                
                # Safety break for very long games
                if session.rejectedCount > 19000:
                    if verbose:
                        console.print("[red]⚠️  Approaching rejection limit, may need to abort soon...[/red]")
        
        # Finalize session
        session.isComplete = (game_state.status == "completed")
        session.finalReason = getattr(game_state, 'reason', None) if game_state.status == "failed" else None
        
        if verbose:
            self._display_game_results(session, strategy)
        
        # Store in history
        self.session_history.append(session)
        
        return session
    
    def _display_game_info(self, session: GameSession):
        """Display game setup information."""
        # Constraints table
        constraints_table = Table(title="📋 Game Constraints")
        constraints_table.add_column("Attribute", style="cyan")
        constraints_table.add_column("Min Required", style="magenta", justify="right")
        constraints_table.add_column("Population %", style="green", justify="right")
        
        for constraint in session.constraints:
            freq = session.attributeStatistics.relativeFrequencies.get(constraint.attribute, 0.0)
            constraints_table.add_row(
                constraint.attribute,
                str(constraint.minCount),
                f"{freq:.1%}"
            )
        
        console.print(constraints_table)
    
    def _display_game_results(self, session: GameSession, strategy: Strategy):
        """Display final game results."""
        # Results panel
        status_color = "green" if session.isComplete else "red"
        status_text = "🎉 COMPLETED!" if session.isComplete else "💀 FAILED"
        
        if session.isComplete:
            result_text = f"[bold {status_color}]{status_text}[/bold {status_color}]\n\n"
            result_text += f"Final Score: [bold]{session.rejectedCount}[/bold] rejections\n"
            result_text += f"Successfully filled venue with 1000 people!"
        else:
            result_text = f"[bold {status_color}]{status_text}[/bold {status_color}]\n\n"
            result_text += f"Rejected: [bold]{session.rejectedCount}[/bold] people\n"
            result_text += f"Admitted: [bold]{session.admittedCount}[/bold] people\n"
            if session.finalReason:
                result_text += f"Reason: {session.finalReason}"
        
        console.print(Panel(
            result_text,
            title=f"🎯 Final Results - {strategy.name}",
            border_style=status_color
        ))
    
    def run_strategy_comparison(
        self, 
        strategies: List[Strategy], 
        scenario: int, 
        runs_per_strategy: int = 1
    ) -> Dict[str, List[GameSession]]:
        """
        Run multiple strategies and compare their performance.
        
        Args:
            strategies: List of strategies to test
            scenario: Scenario number to test on
            runs_per_strategy: How many times to run each strategy
            
        Returns:
            Dictionary mapping strategy names to their game sessions
        """
        console.print(Panel(
            f"[bold blue]🏆 Strategy Comparison - Scenario {scenario}[/bold blue]\n"
            f"Testing {len(strategies)} strategies with {runs_per_strategy} run(s) each",
            title="🔬 Benchmark",
            border_style="blue"
        ))
        
        results = {}
        
        for strategy in strategies:
            console.print(f"\n[yellow]Testing strategy: [bold]{strategy.name}[/bold][/yellow]")
            strategy_results = []
            
            for run in range(runs_per_strategy):
                if runs_per_strategy > 1:
                    console.print(f"  Run {run + 1}/{runs_per_strategy}")
                
                session = self.play_game(strategy, scenario, verbose=False)
                strategy_results.append(session)
                
                # Brief summary
                status = "✅" if session.isComplete else "❌"
                console.print(f"    {status} Rejections: {session.rejectedCount}")
            
            results[strategy.name] = strategy_results
        
        # Display comparison table
        self._display_comparison_results(results)
        
        return results
    
    def _display_comparison_results(self, results: Dict[str, List[GameSession]]):
        """Display comparison table of strategy performance."""
        table = Table(title="🏆 Strategy Performance Comparison")
        table.add_column("Strategy", style="cyan")
        table.add_column("Success Rate", style="green", justify="center")
        table.add_column("Avg Rejections", style="magenta", justify="right")
        table.add_column("Best Score", style="yellow", justify="right")
        table.add_column("Worst Score", style="red", justify="right")
        
        strategy_stats = []
        
        for strategy_name, sessions in results.items():
            successful_sessions = [s for s in sessions if s.isComplete]
            success_rate = len(successful_sessions) / len(sessions)
            
            if successful_sessions:
                avg_rejections = sum(s.rejectedCount for s in successful_sessions) / len(successful_sessions)
                best_score = min(s.rejectedCount for s in successful_sessions)
                worst_score = max(s.rejectedCount for s in successful_sessions)
                
                strategy_stats.append({
                    'name': strategy_name,
                    'success_rate': success_rate,
                    'avg_rejections': avg_rejections,
                    'best_score': best_score
                })
                
                table.add_row(
                    strategy_name,
                    f"{success_rate:.1%}",
                    f"{avg_rejections:.0f}" if successful_sessions else "N/A",
                    str(best_score) if successful_sessions else "N/A",
                    str(worst_score) if successful_sessions else "N/A"
                )
            else:
                table.add_row(
                    strategy_name,
                    "0%",
                    "N/A",
                    "N/A",
                    "N/A"
                )
        
        console.print(table)
        
        # Highlight best strategy
        if strategy_stats:
            best_strategy = min(strategy_stats, key=lambda x: x['best_score'] if x['success_rate'] > 0 else float('inf'))
            if best_strategy['success_rate'] > 0:
                console.print(Panel(
                    f"[bold green]🏅 Best Strategy: {best_strategy['name']}[/bold green]\n"
                    f"Success Rate: {best_strategy['success_rate']:.1%}\n"
                    f"Best Score: {best_strategy['best_score']} rejections",
                    title="🏆 Winner",
                    border_style="green"
                ))
    
    def save_results(self, filename: str):
        """Save game session history to JSON file."""
        data = []
        for session in self.session_history:
            session_data = session.model_dump()
            data.append(session_data)
        
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2, default=str)
        
        console.print(f"[green]✅ Results saved to {filename}[/green]")
    
    def load_results(self, filename: str):
        """Load game session history from JSON file."""
        with open(filename, 'r') as f:
            data = json.load(f)
        
        self.session_history = [GameSession.model_validate(session_data) for session_data in data]
        console.print(f"[green]✅ Results loaded from {filename}[/green]")
