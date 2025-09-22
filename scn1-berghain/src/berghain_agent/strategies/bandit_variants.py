"""
Advanced Multi-Armed Bandit Strategy Variants for Berghain Challenge
Based on different MAB algorithms: Thompson Sampling, Gittins Index, and Epsilon-Greedy
"""

import math
import random
import numpy as np
from typing import Dict, Tuple
from collections import defaultdict

from .base import Strategy, ConstraintTracker
from ..api.models import Person, GameSession


class BanditThompsonStrategy(Strategy):
    """
    Thompson Sampling Multi-Armed Bandit Strategy
    Uses Bayesian approach with Beta distributions for each arm
    Based on: https://www.geeksforgeeks.org/machine-learning/multi-armed-bandit-problem-in-reinforcement-learning/
    """
    
    def __init__(self, window_size: int = 200):
        super().__init__(f"BanditThompson(window={window_size})")
        self.window_size = window_size
        self.tracker = None
        # Beta distribution parameters for each arm
        self.arm_successes = defaultdict(lambda: 1.0)  # Alpha parameter (successes + 1)
        self.arm_failures = defaultdict(lambda: 1.0)   # Beta parameter (failures + 1)
        self.decision_history = []
        
    def reset(self):
        self.tracker = None
        self.arm_successes = defaultdict(lambda: 1.0)
        self.arm_failures = defaultdict(lambda: 1.0)
        self.decision_history = []
    
    def _get_person_arm(self, person: Person) -> str:
        """Convert person attributes to arm identifier."""
        return "|".join(f"{k}:{v}" for k, v in sorted(person.attributes.items()))
    
    def _sample_from_beta(self, arm: str) -> float:
        """Sample reward estimate from Beta distribution for the arm."""
        try:
            alpha = self.arm_successes[arm]
            beta = self.arm_failures[arm]
            # Use numpy's beta distribution sampling
            if hasattr(np, 'random') and hasattr(np.random, 'beta'):
                return np.random.beta(alpha, beta)
            else:
                # Fallback to simple random sampling if numpy not available
                return random.betavariate(alpha, beta)
        except (ImportError, AttributeError):
            # If beta distribution not available, use simple heuristic
            total = self.arm_successes[arm] + self.arm_failures[arm]
            return (self.arm_successes[arm] + random.random()) / (total + 2)
    
    def _calculate_immediate_reward(self, person: Person, accepted: bool) -> float:
        """Calculate immediate reward for a decision."""
        if not accepted:
            return 0.0
        
        remaining_needs = self.tracker.get_remaining_needs()
        remaining_capacity = self.tracker.get_remaining_capacity()
        
        if remaining_capacity <= 0:
            return 1.0  # Base reward for filling venue
        
        # Reward based on constraint satisfaction
        reward = 0.0
        for attr, has_attr in person.attributes.items():
            if has_attr and attr in remaining_needs:
                needed = remaining_needs[attr]
                if needed > 0:
                    # Higher reward for more urgent constraints
                    urgency = needed / remaining_capacity
                    reward += urgency
        
        return max(0.1, reward)  # Minimum positive reward for acceptance
    
    def _update_arm_distributions(self, arm: str, reward: float):
        """Update Beta distribution parameters for an arm based on reward."""
        if reward > 0.5:  # Consider as success
            self.arm_successes[arm] += reward
        else:  # Consider as failure
            self.arm_failures[arm] += (1.0 - reward)
        
        # Keep sliding window of recent decisions
        self.decision_history.append((arm, reward))
        if len(self.decision_history) > self.window_size:
            old_arm, old_reward = self.decision_history.pop(0)
            # Decay old observations
            if old_reward > 0.5:
                self.arm_successes[old_arm] = max(1.0, self.arm_successes[old_arm] - old_reward * 0.1)
            else:
                self.arm_failures[old_arm] = max(1.0, self.arm_failures[old_arm] - (1.0 - old_reward) * 0.1)
    
    def make_decision(self, person: Person, game_session: GameSession,
                     current_stats: Dict[str, int]) -> Tuple[bool, str]:
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        if self.tracker.are_all_constraints_satisfied():
            decision = True
            reason = "All constraints satisfied"
        else:
            arm = self._get_person_arm(person)
            
            # Sample from Beta distribution
            sampled_value = self._sample_from_beta(arm)
            
            # Make decision based on sampled value
            decision = sampled_value > 0.4  # Threshold for acceptance
            
            reason = f"Thompson={sampled_value:.3f}, α={self.arm_successes[arm]:.1f}, β={self.arm_failures[arm]:.1f}"
        
        # Calculate reward for this decision
        reward = self._calculate_immediate_reward(person, decision)
        
        # Update distribution parameters
        arm = self._get_person_arm(person)
        self._update_arm_distributions(arm, reward)
        
        self.tracker.update(person, decision)
        
        return decision, reason


class BanditGittinsStrategy(Strategy):
    """
    Gittins Index Multi-Armed Bandit Strategy
    Simplified implementation of optimal stopping theory approach
    Based on: https://en.wikipedia.org/wiki/Gittins_index
    """
    
    def __init__(self, discount_factor: float = 0.99, window_size: int = 200):
        super().__init__(f"BanditGittins(γ={discount_factor:.2f},window={window_size})")
        self.discount_factor = discount_factor
        self.window_size = window_size
        self.tracker = None
        self.arm_rewards = defaultdict(list)  # History of rewards for each arm
        self.arm_counts = defaultdict(int)
        self.decision_history = []
        
    def reset(self):
        self.tracker = None
        self.arm_rewards = defaultdict(list)
        self.arm_counts = defaultdict(int)
        self.decision_history = []
    
    def _get_person_arm(self, person: Person) -> str:
        """Convert person attributes to arm identifier."""
        return "|".join(f"{k}:{v}" for k, v in sorted(person.attributes.items()))
    
    def _calculate_gittins_index(self, arm: str) -> float:
        """
        Simplified Gittins Index calculation
        In practice, this is computed via dynamic programming, but we use an approximation
        """
        if self.arm_counts[arm] == 0:
            return float('inf')  # Unexplored arms have infinite index
        
        rewards = self.arm_rewards[arm]
        n = len(rewards)
        
        if n == 0:
            return float('inf')
        
        # Simplified calculation: discounted average + exploration bonus
        discounted_sum = sum(self.discount_factor ** i * reward for i, reward in enumerate(reversed(rewards[-20:])))
        avg_reward = discounted_sum / min(n, 20)
        
        # Add exploration bonus similar to UCB but adjusted for discount factor
        exploration_bonus = math.sqrt(2 * math.log(sum(self.arm_counts.values()) + 1) / n)
        
        # Gittins index approximation
        gittins_value = avg_reward + exploration_bonus * (1 - self.discount_factor)
        
        return gittins_value
    
    def _calculate_immediate_reward(self, person: Person, accepted: bool) -> float:
        """Calculate immediate reward for a decision."""
        if not accepted:
            return 0.0
        
        remaining_needs = self.tracker.get_remaining_needs()
        remaining_capacity = self.tracker.get_remaining_capacity()
        
        if remaining_capacity <= 0:
            return 1.0
        
        # Reward based on constraint satisfaction with discount consideration
        reward = 0.0
        for attr, has_attr in person.attributes.items():
            if has_attr and attr in remaining_needs:
                needed = remaining_needs[attr]
                if needed > 0:
                    urgency = needed / remaining_capacity
                    reward += urgency
        
        return max(0.1, reward)
    
    def _update_arm_gittins(self, arm: str, reward: float):
        """Update Gittins information for an arm."""
        self.arm_rewards[arm].append(reward)
        self.arm_counts[arm] += 1
        
        # Keep only recent rewards for computational efficiency
        if len(self.arm_rewards[arm]) > self.window_size:
            self.arm_rewards[arm] = self.arm_rewards[arm][-self.window_size:]
        
        # Keep sliding window of recent decisions
        self.decision_history.append((arm, reward))
        if len(self.decision_history) > self.window_size:
            old_arm, old_reward = self.decision_history.pop(0)
            if old_arm in self.arm_rewards and self.arm_rewards[old_arm]:
                self.arm_rewards[old_arm] = self.arm_rewards[old_arm][1:]  # Remove oldest
                self.arm_counts[old_arm] = max(0, self.arm_counts[old_arm] - 1)
    
    def make_decision(self, person: Person, game_session: GameSession,
                     current_stats: Dict[str, int]) -> Tuple[bool, str]:
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        if self.tracker.are_all_constraints_satisfied():
            decision = True
            reason = "All constraints satisfied"
        else:
            arm = self._get_person_arm(person)
            
            # Calculate Gittins index
            gittins_index = self._calculate_gittins_index(arm)
            
            # Make decision based on Gittins index threshold
            decision = gittins_index > 0.5 or (gittins_index == float('inf') and random.random() < 0.3)
            
            reason = f"Gittins={gittins_index:.3f}, Plays={self.arm_counts[arm]}"
        
        # Calculate reward for this decision
        reward = self._calculate_immediate_reward(person, decision)
        
        # Update Gittins statistics
        arm = self._get_person_arm(person)
        self._update_arm_gittins(arm, reward)
        
        self.tracker.update(person, decision)
        
        return decision, reason


class BanditGreedyStrategy(Strategy):
    """
    Epsilon-Greedy Multi-Armed Bandit Strategy
    Simple exploration vs exploitation with epsilon probability
    Based on: https://www.geeksforgeeks.org/machine-learning/multi-armed-bandit-problem-in-reinforcement-learning/
    """
    
    def __init__(self, epsilon: float = 0.1, window_size: int = 200):
        super().__init__(f"BanditGreedy(ε={epsilon:.2f},window={window_size})")
        self.epsilon = epsilon
        self.window_size = window_size
        self.tracker = None
        self.arm_rewards = {}  # Sum of rewards for each arm
        self.arm_counts = {}   # Number of times each arm was selected
        self.decision_history = []
        
    def reset(self):
        self.tracker = None
        self.arm_rewards = {}
        self.arm_counts = {}
        self.decision_history = []
    
    def _get_person_arm(self, person: Person) -> str:
        """Convert person attributes to arm identifier."""
        return "|".join(f"{k}:{v}" for k, v in sorted(person.attributes.items()))
    
    def _get_arm_value(self, arm: str) -> float:
        """Get estimated value for an arm."""
        if arm not in self.arm_counts or self.arm_counts[arm] == 0:
            return 0.0
        return self.arm_rewards[arm] / self.arm_counts[arm]
    
    def _select_arm_epsilon_greedy(self, person: Person) -> Tuple[bool, str]:
        """Select action using epsilon-greedy strategy."""
        arm = self._get_person_arm(person)
        
        if random.random() < self.epsilon:
            # Exploration: random decision
            decision = random.random() < 0.5
            reason = f"Explore(ε={self.epsilon:.2f}), Random={decision}"
        else:
            # Exploitation: choose based on highest estimated value
            arm_value = self._get_arm_value(arm)
            decision = arm_value > 0.3  # Threshold for acceptance
            reason = f"Exploit, Value={arm_value:.3f}, Plays={self.arm_counts.get(arm, 0)}"
        
        return decision, reason
    
    def _calculate_immediate_reward(self, person: Person, accepted: bool) -> float:
        """Calculate immediate reward for a decision."""
        if not accepted:
            return 0.0
        
        remaining_needs = self.tracker.get_remaining_needs()
        remaining_capacity = self.tracker.get_remaining_capacity()
        
        if remaining_capacity <= 0:
            return 1.0
        
        # Reward based on constraint satisfaction
        reward = 0.0
        for attr, has_attr in person.attributes.items():
            if has_attr and attr in remaining_needs:
                needed = remaining_needs[attr]
                if needed > 0:
                    urgency = needed / remaining_capacity
                    reward += urgency
        
        return max(0.1, reward)
    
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
    
    def make_decision(self, person: Person, game_session: GameSession,
                     current_stats: Dict[str, int]) -> Tuple[bool, str]:
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        if self.tracker.are_all_constraints_satisfied():
            decision = True
            reason = "All constraints satisfied"
        else:
            decision, reason = self._select_arm_epsilon_greedy(person)
        
        # Calculate reward for this decision
        reward = self._calculate_immediate_reward(person, decision)
        
        # Update arm statistics
        arm = self._get_person_arm(person)
        self._update_arm_rewards(arm, reward)
        
        self.tracker.update(person, decision)
        
        return decision, reason
