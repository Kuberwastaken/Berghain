"""
Hybrid Phase-Based Bandit Strategy that combines different approaches for different game phases.
Early: Exploration-heavy, Mid: Constraint-focused, Late: Capacity-filling
"""

from typing import Dict, Tuple
from .base import Strategy, ConstraintTracker
from ..api.models import Person, GameSession
from .advanced import BanditOptimizationStrategy
from .bandit_variants import BanditThompsonStrategy, BanditGreedyStrategy

class HybridPhaseBanditStrategy(Strategy):
    """
    Multi-phase bandit strategy that adapts approach based on game progress:
    
    Phase 1 (0-300 people): High exploration (Epsilon-Greedy with high ε)
    Phase 2 (300-700 people): Constraint-focused (UCB with moderate confidence)  
    Phase 3 (700-1000 people): Capacity-filling (Thompson Sampling for fast decisions)
    """
    
    def __init__(self, 
                 phase1_threshold: int = 300,
                 phase2_threshold: int = 700,
                 exploration_epsilon: float = 0.20,
                 ucb_confidence: float = 2.0,
                 thompson_window: int = 150):
        super().__init__(f"HybridPhase(p1={phase1_threshold},p2={phase2_threshold})")
        
        self.phase1_threshold = phase1_threshold
        self.phase2_threshold = phase2_threshold
        
        # Initialize sub-strategies
        self.exploration_strategy = BanditGreedyStrategy(epsilon=exploration_epsilon, window_size=200)
        self.constraint_strategy = BanditOptimizationStrategy(confidence=ucb_confidence, window_size=200)
        self.filling_strategy = BanditThompsonStrategy(window_size=thompson_window)
        
        self.tracker = None
        self.current_phase = 1
        
    def reset(self):
        self.tracker = None
        self.current_phase = 1
        self.exploration_strategy.reset()
        self.constraint_strategy.reset()
        self.filling_strategy.reset()
    
    def _determine_current_phase(self, current_stats: Dict[str, int]) -> int:
        """Determine which phase we're in based on people processed."""
        total_processed = current_stats.get('admittedCount', 0) + current_stats.get('rejectedCount', 0)
        
        if total_processed < self.phase1_threshold:
            return 1  # Exploration phase
        elif total_processed < self.phase2_threshold:
            return 2  # Constraint-focused phase
        else:
            return 3  # Capacity-filling phase
    
    def make_decision(self, person: Person, game_session: GameSession,
                     current_stats: Dict[str, int]) -> Tuple[bool, str]:
        
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        # Determine current phase
        new_phase = self._determine_current_phase(current_stats)
        if new_phase != self.current_phase:
            print(f"🔄 Phase transition: {self.current_phase} → {new_phase}")
            self.current_phase = new_phase
        
        # Route to appropriate strategy based on phase
        if self.current_phase == 1:
            # Phase 1: High exploration to discover constraint patterns
            decision, reason = self.exploration_strategy.make_decision(person, game_session, current_stats)
            phase_reason = f"Phase1(Explore): {reason}"
            
        elif self.current_phase == 2:
            # Phase 2: Constraint-focused optimization
            decision, reason = self.constraint_strategy.make_decision(person, game_session, current_stats)
            phase_reason = f"Phase2(Constrain): {reason}"
            
        else:
            # Phase 3: Fast capacity filling
            decision, reason = self.filling_strategy.make_decision(person, game_session, current_stats)
            phase_reason = f"Phase3(Fill): {reason}"
        
        # Update our tracker
        self.tracker.update(person, decision)
        
        return decision, phase_reason


class AdaptiveHybridBanditStrategy(Strategy):
    """
    Adaptive hybrid that switches strategies based on constraint progress vs capacity.
    Uses the user's insight: "constraint progress percentage must ALWAYS exceed venue capacity percentage"
    """
    
    def __init__(self, 
                 aggressive_threshold: float = 0.8,  # When to switch to aggressive filling
                 conservative_ucb: float = 1.5,
                 aggressive_ucb: float = 3.0):
        super().__init__(f"AdaptiveHybrid(thresh={aggressive_threshold})")
        
        self.aggressive_threshold = aggressive_threshold
        
        # Conservative strategy for constraint-leading
        self.conservative_strategy = BanditOptimizationStrategy(confidence=conservative_ucb, window_size=200)
        
        # Aggressive strategy for capacity filling
        self.aggressive_strategy = BanditOptimizationStrategy(confidence=aggressive_ucb, window_size=150)
        
        self.tracker = None
        self.current_mode = "conservative"
        
    def reset(self):
        self.tracker = None
        self.current_mode = "conservative"
        self.conservative_strategy.reset()
        self.aggressive_strategy.reset()
    
    def _calculate_constraint_progress(self) -> float:
        """Calculate overall constraint satisfaction progress (0.0 to 1.0)."""
        if not self.tracker:
            return 0.0
        
        remaining_needs = self.tracker.get_remaining_needs()
        total_remaining = sum(remaining_needs.values())
        
        if total_remaining == 0:
            return 1.0  # All constraints satisfied
        
        # Estimate original total needs (this is scenario-specific)
        original_needs = sum(constraint.minCount for constraint in self.tracker.constraints)
        progress = 1.0 - (total_remaining / original_needs)
        
        return max(0.0, min(1.0, progress))
    
    def _calculate_venue_progress(self, current_stats: Dict[str, int]) -> float:
        """Calculate venue filling progress (0.0 to 1.0)."""
        admitted = current_stats.get('admittedCount', 0)
        return min(1.0, admitted / 1000.0)  # Venue capacity is 1000
    
    def make_decision(self, person: Person, game_session: GameSession,
                     current_stats: Dict[str, int]) -> Tuple[bool, str]:
        
        if self.tracker is None:
            self.tracker = ConstraintTracker(game_session.constraints)
        
        # Calculate progress ratios
        constraint_progress = self._calculate_constraint_progress()
        venue_progress = self._calculate_venue_progress(current_stats)
        
        # Determine strategy mode
        constraint_leading = constraint_progress >= venue_progress
        venue_nearly_full = venue_progress > self.aggressive_threshold
        
        if constraint_leading and not venue_nearly_full:
            # Constraints are leading or equal - use conservative approach
            current_strategy = self.conservative_strategy
            mode = "conservative"
        else:
            # Need to catch up on constraints or venue is nearly full
            current_strategy = self.aggressive_strategy
            mode = "aggressive"
        
        if mode != self.current_mode:
            print(f"🔄 Strategy switch: {self.current_mode} → {mode} (C:{constraint_progress:.2f} V:{venue_progress:.2f})")
            self.current_mode = mode
        
        # Make decision with current strategy
        decision, reason = current_strategy.make_decision(person, game_session, current_stats)
        
        # Update tracker
        self.tracker.update(person, decision)
        
        # Enhanced reason with progress info
        enhanced_reason = f"{mode.upper()}({constraint_progress:.2f}>{venue_progress:.2f}): {reason}"
        
        return decision, enhanced_reason
