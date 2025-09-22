"""Base classes for Berghain Challenge decision-making strategies."""

from abc import ABC, abstractmethod
from typing import Dict, List, Tuple, Any
import numpy as np

from ..api.models import Person, Constraint, AttributeStatistics, GameSession


class Strategy(ABC):
    """Abstract base class for decision-making strategies."""
    
    def __init__(self, name: str):
        self.name = name
    
    @abstractmethod
    def make_decision(
        self, 
        person: Person, 
        game_session: GameSession,
        current_stats: Dict[str, int]
    ) -> Tuple[bool, str]:
        """
        Make a decision about whether to accept or reject a person.
        
        Args:
            person: The person to make a decision about
            game_session: Current game session state
            current_stats: Current count of each attribute among admitted people
            
        Returns:
            Tuple of (accept: bool, reasoning: str)
        """
        pass
    
    @abstractmethod
    def reset(self):
        """Reset any internal state for a new game."""
        pass


class ConstraintTracker:
    """Helper class to track constraint satisfaction progress."""
    
    def __init__(self, constraints: List[Constraint], target_total: int = 1000):
        self.constraints = {c.attribute: c.minCount for c in constraints}
        self.target_total = target_total
        self.current_counts = {attr: 0 for attr in self.constraints}
        self.admitted_total = 0
        
    def update(self, person: Person, accepted: bool):
        """Update tracking based on a decision."""
        if accepted:
            self.admitted_total += 1
            for attr, value in person.attributes.items():
                if value and attr in self.current_counts:
                    self.current_counts[attr] += 1
    
    def get_remaining_needs(self) -> Dict[str, int]:
        """Get how many more of each attribute we need."""
        return {
            attr: max(0, required - self.current_counts[attr])
            for attr, required in self.constraints.items()
        }
    
    def get_remaining_capacity(self) -> int:
        """Get how many more people we can admit."""
        return max(0, self.target_total - self.admitted_total)
    
    def is_constraint_satisfied(self, attribute: str) -> bool:
        """Check if a specific constraint is already satisfied."""
        return self.current_counts[attribute] >= self.constraints[attribute]
    
    def are_all_constraints_satisfied(self) -> bool:
        """Check if all constraints are satisfied."""
        return all(self.is_constraint_satisfied(attr) for attr in self.constraints)
    
    def get_constraint_ratios(self) -> Dict[str, float]:
        """Get current progress ratios for each constraint (0.0 to 1.0+)."""
        return {
            attr: self.current_counts[attr] / required if required > 0 else 1.0
            for attr, required in self.constraints.items()
        }
    
    def can_still_satisfy_constraints(self, attribute_frequencies: Dict[str, float]) -> bool:
        """
        Check if it's still mathematically possible to satisfy all constraints.
        
        Args:
            attribute_frequencies: Expected frequency of each attribute in remaining people
            
        Returns:
            True if constraints can still be satisfied, False otherwise
        """
        remaining_capacity = self.get_remaining_capacity()
        remaining_needs = self.get_remaining_needs()
        
        if remaining_capacity <= 0:
            return self.are_all_constraints_satisfied()
        
        # Check each constraint
        for attr, needed in remaining_needs.items():
            if needed <= 0:
                continue  # Constraint already satisfied
                
            expected_frequency = attribute_frequencies.get(attr, 0.0)
            expected_from_remaining = remaining_capacity * expected_frequency
            
            if expected_from_remaining < needed:
                return False  # Not enough expected people to satisfy this constraint
        
        return True


class ProbabilityCalculator:
    """Helper class for calculating acceptance probabilities."""
    
    @staticmethod
    def calculate_expected_attribute_value(
        person: Person,
        constraints: List[Constraint],
        constraint_tracker: ConstraintTracker
    ) -> float:
        """
        Calculate the expected value of accepting this person based on constraint needs.
        
        Returns a score where higher values indicate more valuable people.
        """
        score = 0.0
        remaining_needs = constraint_tracker.get_remaining_needs()
        remaining_capacity = constraint_tracker.get_remaining_capacity()
        
        if remaining_capacity <= 0:
            return 0.0
        
        # Score based on how much this person helps with unsatisfied constraints
        for attr, has_attr in person.attributes.items():
            if has_attr and attr in remaining_needs:
                needed = remaining_needs[attr]
                if needed > 0:
                    # Score is higher when we need more of this attribute
                    urgency = needed / remaining_capacity if remaining_capacity > 0 else 1.0
                    score += urgency
        
        return score
    
    @staticmethod
    def calculate_threshold_probability(
        constraints: List[Constraint],
        attribute_stats: AttributeStatistics,
        constraint_tracker: ConstraintTracker,
        safety_factor: float = 1.2
    ) -> Dict[str, float]:
        """
        Calculate acceptance thresholds for different attribute combinations.
        
        Args:
            constraints: Game constraints
            attribute_stats: Attribute frequency statistics  
            constraint_tracker: Current constraint progress
            safety_factor: Safety multiplier to account for variance (>1.0 means more selective)
            
        Returns:
            Dictionary mapping attribute patterns to acceptance probabilities
        """
        remaining_capacity = constraint_tracker.get_remaining_capacity()
        remaining_needs = constraint_tracker.get_remaining_needs()
        
        if remaining_capacity <= 0:
            return {}
        
        thresholds = {}
        
        # For each possible combination of attributes
        attribute_names = list(attribute_stats.relativeFrequencies.keys())
        
        for i in range(2 ** len(attribute_names)):
            # Generate binary combination
            attr_combo = {}
            combo_key = ""
            for j, attr_name in enumerate(attribute_names):
                has_attr = (i >> j) & 1 == 1
                attr_combo[attr_name] = has_attr
                combo_key += f"{attr_name}={has_attr};"
            
            # Calculate value of this combination
            value = 0.0
            for attr, has_attr in attr_combo.items():
                if has_attr and attr in remaining_needs:
                    needed = remaining_needs[attr]
                    if needed > 0:
                        freq = attribute_stats.relativeFrequencies.get(attr, 0.0)
                        # Higher value if we need more of this rare attribute
                        value += needed / (remaining_capacity * freq * safety_factor) if freq > 0 else 0
            
            # Convert value to probability (sigmoid-like function)
            probability = min(1.0, value / len(remaining_needs)) if remaining_needs else 0.0
            thresholds[combo_key] = probability
        
        return thresholds
