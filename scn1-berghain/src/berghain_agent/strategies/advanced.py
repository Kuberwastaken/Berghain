"""Advanced optimization strategies using mathematical principles - Focused on Bandit Strategy."""

import math
import random
from typing import Dict, List, Tuple, Optional

from .base import Strategy, ConstraintTracker
from ..api.models import Person, GameSession, Constraint


class BanditOptimizationStrategy(Strategy):
    """Strategy using multi-armed bandit algorithms for decision optimization."""
    
    def __init__(self, confidence: float = 2.0, window_size: int = 200):
        super().__init__(f"Bandit(conf={confidence:.1f},window={window_size})")
        self.confidence = confidence
        self.window_size = window_size
        self.tracker = None
        self.arm_rewards = {}  # Rewards for each attribute combination
        self.arm_counts = {}   # Number of times each arm was pulled
        self.decision_history = []
        
    def reset(self):
        self.tracker = None
        self.arm_rewards = {}
        self.arm_counts = {}
        self.decision_history = []
    
    def _get_person_arm(self, person: Person) -> str:
        """Convert person attributes to arm identifier."""
        return "|".join(f"{k}:{v}" for k, v in sorted(person.attributes.items()))
    
    def _calculate_ucb_score(self, arm: str, total_plays: int) -> float:
        """Calculate Upper Confidence Bound score for an arm."""
        if arm not in self.arm_counts or self.arm_counts[arm] == 0:
            return float('inf')  # Unexplored arms have infinite score
        
        avg_reward = self.arm_rewards[arm] / self.arm_counts[arm]
        exploration_bonus = self.confidence * math.sqrt(math.log(total_plays) / self.arm_counts[arm])
        
        return avg_reward + exploration_bonus
    
    def _update_arm_rewards(self, arm: str, reward: float):
        """Update reward statistics for an arm."""
        if arm not in self.arm_rewards:
            self.arm_rewards[arm] = 0.0
            self.arm_counts[arm] = 0
        
        self.arm_rewards[arm] += reward
        self.arm_counts[arm] += 1
        
        # Keep sliding window of recent decisions
        self.decision_history.append((arm, reward))
        if len(self.decision_history) > self.window_size:
            old_arm, old_reward = self.decision_history.pop(0)
            self.arm_rewards[old_arm] -= old_reward
            self.arm_counts[old_arm] -= 1
    
    def _calculate_immediate_reward(self, person: Person, accepted: bool) -> float:
        """Calculate immediate reward for a decision."""
        if not accepted:
            return 0.0
        
        remaining_needs = self.tracker.get_remaining_needs()
        remaining_capacity = self.tracker.get_remaining_capacity()
        
        if remaining_capacity <= 0:
            return 0.0
        
        # Reward based on how much this person helps with constraints
        reward = 0.0
        for attr, has_attr in person.attributes.items():
            if has_attr and attr in remaining_needs:
                needed = remaining_needs[attr]
                if needed > 0:
                    # Higher reward for more urgent constraints
                    urgency = needed / remaining_capacity
                    reward += urgency
        
        return reward
    
    def make_decision(self, person: Person, game_session: GameSession,
                     current_stats: Dict[str, int]) -> Tuple[bool, str]:
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        if self.tracker.are_all_constraints_satisfied():
            decision = True
            reason = "All constraints satisfied"
        else:
            arm = self._get_person_arm(person)
            total_plays = sum(self.arm_counts.values())
            
            # Calculate UCB score
            ucb_score = self._calculate_ucb_score(arm, max(1, total_plays))
            
            # Get remaining needs for constraint-aware decisions
            remaining_needs = self.tracker.get_remaining_needs()
            remaining_capacity = self.tracker.get_remaining_capacity()
            
            # Check if person helps with urgent constraints
            helps_constraints = False
            if remaining_capacity < 200:  # Final phase - be more selective
                for attr, has_attr in person.attributes.items():
                    if has_attr and attr in remaining_needs and remaining_needs[attr] > 0:
                        helps_constraints = True
                        break
            
            # Adjust decision threshold based on constraint urgency
            if remaining_capacity < 200 and not helps_constraints:
                threshold = 0.7  # Be more selective for non-constraint people
            elif ucb_score == float('inf'):
                threshold = 0.2  # Still explore unknowns but less aggressively
            else:
                threshold = 0.4  # Normal threshold (was 0.5)
            
            decision = ucb_score > threshold
            
            reason = f"UCB={ucb_score:.3f}, Thresh={threshold:.1f}, Helps={helps_constraints}"
        
        # Calculate reward for this decision
        reward = self._calculate_immediate_reward(person, decision)
        
        # Update bandit statistics
        arm = self._get_person_arm(person)
        self._update_arm_rewards(arm, reward)
        
        self.tracker.update(person, decision)
        
        return decision, reason