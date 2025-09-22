"""
Persistent Multi-Armed Bandit Strategy that remembers learned patterns across games.
Saves arm statistics to disk and loads them for future games.
"""

import json
import math
import os
from pathlib import Path
from typing import Dict, Tuple
from collections import defaultdict

from .base import Strategy, ConstraintTracker
from ..api.models import Person, GameSession


class PersistentBanditStrategy(Strategy):
    """
    Bandit strategy that persists learned arm statistics across game sessions.
    Each scenario gets its own knowledge file.
    """
    
    def __init__(self, 
                 confidence: float = 1.9, 
                 window_size: int = 200,
                 knowledge_dir: str = "bandit_knowledge"):
        super().__init__(f"PersistentBandit(conf={confidence:.1f},window={window_size})")
        self.confidence = confidence
        self.window_size = window_size
        self.knowledge_dir = Path(knowledge_dir)
        self.knowledge_dir.mkdir(exist_ok=True)
        
        self.tracker = None
        self.arm_rewards = defaultdict(float)
        self.arm_counts = defaultdict(int)
        self.decision_history = []
        self.current_scenario = None
        
        # Statistics tracking across games
        self.games_played = 0
        self.total_experience = 0
    
    def _get_knowledge_file(self, scenario: int) -> Path:
        """Get the knowledge file path for a specific scenario."""
        return self.knowledge_dir / f"scenario_{scenario}_knowledge.json"
    
    def _save_knowledge(self, scenario: int):
        """Save current arm knowledge to disk."""
        knowledge_file = self._get_knowledge_file(scenario)
        
        knowledge_data = {
            "arm_rewards": dict(self.arm_rewards),
            "arm_counts": dict(self.arm_counts),
            "games_played": self.games_played,
            "total_experience": self.total_experience,
            "confidence": self.confidence,
            "window_size": self.window_size
        }
        
        with open(knowledge_file, 'w') as f:
            json.dump(knowledge_data, f, indent=2)
        
        print(f"💾 Saved bandit knowledge: {len(self.arm_rewards)} arms, {self.total_experience} total decisions")
    
    def _load_knowledge(self, scenario: int):
        """Load existing arm knowledge from disk."""
        knowledge_file = self._get_knowledge_file(scenario)
        
        if not knowledge_file.exists():
            print(f"📚 No existing knowledge found for scenario {scenario}, starting fresh")
            return
        
        try:
            with open(knowledge_file, 'r') as f:
                knowledge_data = json.load(f)
            
            self.arm_rewards = defaultdict(float, knowledge_data.get("arm_rewards", {}))
            self.arm_counts = defaultdict(int, knowledge_data.get("arm_counts", {}))
            self.games_played = knowledge_data.get("games_played", 0)
            self.total_experience = knowledge_data.get("total_experience", 0)
            
            print(f"🧠 Loaded bandit knowledge: {len(self.arm_rewards)} arms, {self.total_experience} total decisions from {self.games_played} games")
            
            # Show top performing arms
            if self.arm_rewards:
                top_arms = sorted(
                    [(arm, rewards/max(1, self.arm_counts[arm])) for arm, rewards in self.arm_rewards.items()],
                    key=lambda x: x[1], 
                    reverse=True
                )[:3]
                
                print("🏆 Top performing person types:")
                for arm, avg_reward in top_arms:
                    count = self.arm_counts[arm]
                    print(f"   {arm} → {avg_reward:.3f} avg reward ({count} samples)")
        
        except Exception as e:
            print(f"⚠️ Error loading knowledge: {e}, starting fresh")
            self.arm_rewards = defaultdict(float)
            self.arm_counts = defaultdict(int)
    
    def reset(self):
        """Reset for new game but keep persistent knowledge."""
        self.tracker = None
        self.decision_history = []
        # Don't reset arm_rewards/arm_counts - that's our persistent knowledge!
    
    def start_new_game(self, scenario: int):
        """Initialize for a new game, loading knowledge for this scenario."""
        if self.current_scenario != scenario:
            # Save knowledge for previous scenario if we had one
            if self.current_scenario is not None:
                self._save_knowledge(self.current_scenario)
            
            # Load knowledge for new scenario
            self.current_scenario = scenario
            self._load_knowledge(scenario)
        
        self.games_played += 1
        # Don't call reset() here as it clears the tracker
        self.decision_history = []
    
    def end_game(self):
        """Called when game ends, save current knowledge."""
        if self.current_scenario is not None:
            self._save_knowledge(self.current_scenario)
    
    def _get_person_arm(self, person: Person) -> str:
        """Convert person attributes to arm identifier."""
        return "|".join(f"{k}:{v}" for k, v in sorted(person.attributes.items()))
    
    def _calculate_ucb_score(self, arm: str, total_plays: int) -> float:
        """Calculate Upper Confidence Bound score for an arm."""
        if arm not in self.arm_counts or self.arm_counts[arm] == 0:
            return float('inf')  # Unexplored arms have infinite score
        
        avg_reward = self.arm_rewards[arm] / self.arm_counts[arm]
        
        # Use total experience (across all games) for exploration bonus
        exploration_bonus = self.confidence * math.sqrt(math.log(max(1, total_plays)) / self.arm_counts[arm])
        
        return avg_reward + exploration_bonus
    
    def _update_arm_rewards(self, arm: str, reward: float):
        """Update reward statistics for an arm."""
        self.arm_rewards[arm] += reward
        self.arm_counts[arm] += 1
        self.total_experience += 1
        
        # Keep sliding window of recent decisions (within current game)
        self.decision_history.append((arm, reward))
        if len(self.decision_history) > self.window_size:
            old_arm, old_reward = self.decision_history.pop(0)
            # Only subtract from current game, not persistent knowledge
            # This prevents over-weighting recent decisions vs historical knowledge
    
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
        
        # Auto-start game if not already done
        if self.current_scenario is None:
            self.start_new_game(game_session.scenario)
        
        # Initialize tracker if needed
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        if self.tracker.are_all_constraints_satisfied():
            decision = True
            reason = "All constraints satisfied"
        else:
            arm = self._get_person_arm(person)
            total_plays = sum(self.arm_counts.values())
            
            # Calculate UCB score using persistent knowledge
            ucb_score = self._calculate_ucb_score(arm, max(1, total_plays))
            
            # Make decision based on UCB score
            # Use slightly higher threshold if we have lots of experience
            experience_factor = min(1.0, self.total_experience / 1000)
            threshold = 0.5 + (experience_factor * 0.1)  # 0.5 to 0.6 based on experience
            
            decision = ucb_score > threshold or (ucb_score == float('inf') and self.games_played < 3)
            
            plays = self.arm_counts.get(arm, 0)
            reason = f"UCB={ucb_score:.3f}, Plays={plays}, Exp={self.total_experience}, Thresh={threshold:.2f}"
        
        # Calculate reward for this decision
        reward = self._calculate_immediate_reward(person, decision)
        
        # Update persistent statistics
        arm = self._get_person_arm(person)
        self._update_arm_rewards(arm, reward)
        
        self.tracker.update(person, decision)
        
        return decision, reason
    
    def get_knowledge_summary(self) -> Dict:
        """Get summary of current knowledge for debugging."""
        return {
            "total_arms": len(self.arm_rewards),
            "total_experience": self.total_experience,
            "games_played": self.games_played,
            "current_scenario": self.current_scenario,
            "top_arms": sorted(
                [(arm, self.arm_rewards[arm]/max(1, self.arm_counts[arm]), self.arm_counts[arm]) 
                 for arm in self.arm_rewards.keys()],
                key=lambda x: x[1], 
                reverse=True
            )[:5]
        }
