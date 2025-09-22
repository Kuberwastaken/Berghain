"""Pydantic models for Berghain Challenge API data structures."""

from typing import Dict, List, Optional, Union
from pydantic import BaseModel, Field


class Constraint(BaseModel):
    """A constraint that must be satisfied in the game."""
    attribute: str = Field(..., description="Attribute ID for the constraint")
    minCount: int = Field(..., description="Minimum count required for this attribute")


class AttributeStatistics(BaseModel):
    """Statistical information about attribute distributions."""
    relativeFrequencies: Dict[str, float] = Field(
        ..., description="Relative frequency of each attribute (0.0-1.0)"
    )
    correlations: Dict[str, Dict[str, float]] = Field(
        ..., description="Correlation matrix between attributes (-1.0-1.0)"
    )


class Person(BaseModel):
    """A person waiting to enter the venue."""
    personIndex: int = Field(..., description="Index of this person in the queue")
    attributes: Dict[str, bool] = Field(..., description="Binary attributes of the person")


class NewGameResponse(BaseModel):
    """Response from creating a new game."""
    gameId: str = Field(..., description="Unique identifier for this game")
    constraints: List[Constraint] = Field(..., description="Constraints to satisfy")
    attributeStatistics: AttributeStatistics = Field(
        ..., description="Statistical information about attributes"
    )


class GameStateRunning(BaseModel):
    """Game state when the game is still running."""
    status: str = Field(default="running", description="Game status")
    admittedCount: int = Field(..., description="Number of people admitted so far")
    rejectedCount: int = Field(..., description="Number of people rejected so far")
    nextPerson: Person = Field(..., description="Next person to make decision on")


class GameStateCompleted(BaseModel):
    """Game state when the venue is full."""
    status: str = Field(default="completed", description="Game status")
    rejectedCount: int = Field(..., description="Total number of people rejected")
    nextPerson: None = Field(default=None, description="No more people")


class GameStateFailed(BaseModel):
    """Game state when the game failed."""
    status: str = Field(default="failed", description="Game status")
    reason: str = Field(..., description="Reason for failure")
    nextPerson: None = Field(default=None, description="No more people")


# Union type for different game states
GameStateResponse = Union[GameStateRunning, GameStateCompleted, GameStateFailed]


class GameDecision(BaseModel):
    """A decision to make about a person."""
    accept: bool = Field(..., description="Whether to accept or reject the person")
    reasoning: Optional[str] = Field(None, description="Optional reasoning for the decision")


class GameSession(BaseModel):
    """A complete game session with tracking."""
    gameId: str
    scenario: int
    playerId: str
    constraints: List[Constraint]
    attributeStatistics: AttributeStatistics
    admittedCount: int = 0
    rejectedCount: int = 0
    decisions: List[GameDecision] = []
    people: List[Person] = []
    isComplete: bool = False
    finalReason: Optional[str] = None
