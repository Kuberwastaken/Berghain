"""HTTP client for interacting with the Berghain Challenge API."""

import httpx
from typing import Optional, Tuple
from rich.console import Console
from rich.panel import Panel

from .models import (
    NewGameResponse,
    GameStateResponse, 
    GameStateRunning,
    GameStateCompleted,
    GameStateFailed,
)

console = Console()


class BerghainAPIClient:
    """Client for the Berghain Challenge API."""
    
    def __init__(self, base_url: str = "https://berghain.challenges.listenlabs.ai", player_id: str = "9c1a5884-2918-4c15-bb5d-f6b783d1df1b"):
        """
        Initialize the API client.
        
        Args:
            base_url: Base URL for the Berghain Challenge API
            player_id: Player ID for authentication
        """
        self.base_url = base_url.rstrip("/")
        self.player_id = player_id
        self.client = httpx.Client(timeout=30.0)
        
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.client.close()
    
    def create_game(self, scenario: int) -> NewGameResponse:
        """
        Create a new game for the specified scenario.
        
        Args:
            scenario: Scenario number (1, 2, or 3)
            
        Returns:
            NewGameResponse with game details
            
        Raises:
            ValueError: If scenario is not 1, 2, or 3
            httpx.HTTPError: If the API request fails
        """
        if scenario not in [1, 2, 3]:
            raise ValueError(f"Scenario must be 1, 2, or 3, got: {scenario}")
        
        url = f"{self.base_url}/new-game"
        params = {
            "scenario": str(scenario),
            "playerId": self.player_id
        }
        
        console.print(f"[blue]Creating new game for scenario {scenario}...[/blue]")
        
        try:
            response = self.client.get(url, params=params)
            response.raise_for_status()
            
            game_data = response.json()
            console.print(f"[green]✓ Game created successfully![/green] Game ID: {game_data.get('gameId', 'Unknown')}")
            
            return NewGameResponse.model_validate(game_data)
            
        except httpx.HTTPError as e:
            console.print(f"[red]✗ Failed to create game: {e}[/red]")
            raise
        except Exception as e:
            console.print(f"[red]✗ Unexpected error creating game: {e}[/red]")
            raise
    
    def make_decision_and_get_next(
        self, 
        game_id: str, 
        person_index: int, 
        accept: Optional[bool] = None
    ) -> GameStateResponse:
        """
        Make a decision about the current person and get the next person.
        
        Args:
            game_id: Game identifier
            person_index: Index of the current person
            accept: Decision to make (True=accept, False=reject, None=get first person)
            
        Returns:
            GameStateResponse with updated game state
            
        Raises:
            httpx.HTTPError: If the API request fails
        """
        url = f"{self.base_url}/decide-and-next"
        params = {
            "gameId": game_id,
            "personIndex": str(person_index)
        }
        
        if accept is not None:
            params["accept"] = "true" if accept else "false"
            action = "✅ Accepting" if accept else "❌ Rejecting"
            console.print(f"[yellow]{action} person {person_index}...[/yellow]")
        else:
            console.print(f"[cyan]Getting first person for game {game_id}...[/cyan]")
        
        try:
            response = self.client.get(url, params=params)
            response.raise_for_status()
            
            game_state_data = response.json()
            
            # Parse the response based on status
            status = game_state_data.get("status", "unknown")
            
            if status == "running":
                game_state = GameStateRunning.model_validate(game_state_data)
                console.print(
                    f"[green]Game continues[/green] - "
                    f"Admitted: {game_state.admittedCount}, "
                    f"Rejected: {game_state.rejectedCount}, "
                    f"Next person: #{game_state.nextPerson.personIndex}"
                )
            elif status == "completed":
                game_state = GameStateCompleted.model_validate(game_state_data)
                console.print(
                    Panel(
                        f"🎉 [bold green]GAME COMPLETED![/bold green] 🎉\n"
                        f"Final rejection count: [bold]{game_state.rejectedCount}[/bold]",
                        title="Victory!",
                        border_style="green"
                    )
                )
            elif status == "failed":
                game_state = GameStateFailed.model_validate(game_state_data)
                console.print(
                    Panel(
                        f"💀 [bold red]GAME FAILED[/bold red] 💀\n"
                        f"Reason: {game_state.reason}",
                        title="Game Over",
                        border_style="red"
                    )
                )
            else:
                raise ValueError(f"Unknown game status: {status}")
            
            return game_state
            
        except httpx.HTTPError as e:
            console.print(f"[red]✗ API request failed: {e}[/red]")
            raise
        except Exception as e:
            console.print(f"[red]✗ Unexpected error: {e}[/red]")
            raise
    
    def get_first_person(self, game_id: str) -> GameStateResponse:
        """Get the first person without making any decision."""
        return self.make_decision_and_get_next(game_id, 0, accept=None)
    
    def accept_person(self, game_id: str, person_index: int) -> GameStateResponse:
        """Accept the current person and get the next one."""
        return self.make_decision_and_get_next(game_id, person_index, accept=True)
    
    def reject_person(self, game_id: str, person_index: int) -> GameStateResponse:
        """Reject the current person and get the next one."""
        return self.make_decision_and_get_next(game_id, person_index, accept=False)
