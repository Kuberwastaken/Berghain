#!/usr/bin/env python3
"""
Berghain Challenge AI Player using Gemma 3n-e1b-it
A sophisticated AI-powered bot that plays the Berghain Challenge game.
"""

import requests
import json
import time
import logging
import os
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
import re

# Set Hugging Face cache to current directory (X: drive) to avoid C: drive space issues
os.environ['HF_HOME'] = os.path.join(os.getcwd(), 'hf_cache')
os.environ['TRANSFORMERS_CACHE'] = os.path.join(os.getcwd(), 'hf_cache')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class GameState:
    """Tracks the current state of the Berghain Challenge game"""
    game_id: str
    constraints: List[Dict]
    stats: Dict
    admitted: int = 0
    rejected: int = 0
    venue_size: int = 1000
    current_person: Optional[Dict] = None
    attribute_counts: Dict[str, int] = None
    rejection_budget: int = 20000
    
    def __post_init__(self):
        if self.attribute_counts is None:
            self.attribute_counts = {}

class BerghainAIPlayer:
    """AI-powered Berghain Challenge player using Gemma 3n model"""
    
    def __init__(self, api_base: str = "http://localhost:8080", model_name: str = "google/gemma-3-1b-it"):
        self.api_base = api_base
        self.player_id = "7e128072-91d2-440a-896b-df5724505841"  # Fixed player ID
        
        # Initialize the AI model
        logger.info(f"Loading AI model: {model_name}")
        self.model_name = model_name
        self._load_model()
        
        # Game state
        self.game_state: Optional[GameState] = None
        
        # Cached prompt components (avoid regenerating static content)
        self._static_context_cache = None
        self._last_cache_update = 0
        
    def _load_model(self):
        """Load the Gemma 3n model optimized for CPU inference"""
        try:
            # Ensure cache directory exists on X: drive
            cache_dir = os.path.join(os.getcwd(), 'hf_cache')
            os.makedirs(cache_dir, exist_ok=True)
            logger.info(f"Using cache directory: {cache_dir}")
            
            # Hugging Face token for model access
            hf_token = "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"
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                cache_dir=cache_dir,
                token=hf_token
            )
            
            # Load model for CPU only
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float32,
                device_map="cpu",
                low_cpu_mem_usage=True,
                cache_dir=cache_dir,
                token=hf_token
            )
            
            # Set padding token if not present
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
                
            # Cache static prompt parts
            self._cached_constraint_summary = None
            self._cached_strategy_rules = None
                
            logger.info("AI model loaded successfully for CPU")
            
        except Exception as e:
            logger.error(f"Failed to load AI model: {e}")
            raise
    
    def start_new_game(self, scenario: str = "2") -> bool:
        """Start a new Berghain Challenge game"""
        try:
            url = f"{self.api_base}/new-game"
            params = {
                "scenario": scenario,
                "playerId": self.player_id
            }
            
            logger.info(f"Starting new game with scenario {scenario}")
            response = requests.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            self.game_state = GameState(
                game_id=data["gameId"],
                constraints=data.get("constraints", []),
                stats=data.get("attributeStatistics", {}),
                venue_size=1000,
                attribute_counts={}
            )
            
            logger.info(f"Game created: {self.game_state.game_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start game: {e}")
            return False
    
    def get_next_person(self, decision: Optional[Dict] = None) -> Optional[Dict]:
        """Fetch the next person to evaluate"""
        try:
            url = f"{self.api_base}/decide-and-next"
            params = {"gameId": self.game_state.game_id}
            
            if decision:
                params.update({
                    "personIndex": decision["personIndex"],
                    "accept": str(decision["accept"]).lower()
                })
            else:
                params["personIndex"] = "0"
            
            response = requests.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if data["status"] == "running":
                self.game_state.admitted = data["admittedCount"]
                self.game_state.rejected = data["rejectedCount"]
                self.game_state.current_person = data.get("nextPerson")
                
                # Update attribute counts if we made a decision
                if decision and decision["accept"] and self.game_state.current_person:
                    attrs = self.game_state.current_person.get("attributes", {})
                    for attr, value in attrs.items():
                        if value:
                            self.game_state.attribute_counts[attr] = self.game_state.attribute_counts.get(attr, 0) + 1
                
                return self.game_state.current_person
            
            elif data["status"] in ["completed", "failed"]:
                logger.info(f"Game {data['status']}: {data.get('reason', '')}")
                logger.info(f"Final stats - Admitted: {data['admittedCount']}, Rejected: {data['rejectedCount']}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to get next person: {e}")
            return None
    
    def _get_static_context(self) -> str:
        """Get cached static context (constraints, rules, frequencies)"""
        if self._static_context_cache is None or self._last_cache_update == 0:
            frequencies = self.game_state.stats.get("relativeFrequencies", {})
            
            context = """BERGHAIN CHALLENGE STRATEGY:

CONSTRAINTS:
"""
            for constraint in self.game_state.constraints:
                attr = constraint["attribute"]
                min_count = constraint["minCount"]
                context += f"- {attr}: need {min_count}\n"
            
            context += f"""
ATTRIBUTE RARITY:
- creative: {frequencies.get('creative', 0.1):.1%} (ULTRA RARE)
- berlin_local: {frequencies.get('berlin_local', 0.4):.1%} (RARE)
- artistic: {frequencies.get('artistic', 0.3):.1%} (UNCOMMON)
- well_connected: {frequencies.get('well_connected', 0.5):.1%} (COMMON)
- techno_lover: {frequencies.get('techno_lover', 0.7):.1%} (COMMON)

RULES:
- ULTRA RARE (creative): Auto-accept if any deficit
- Correlation: techno_lover blocks berlin_local (-0.65)
- Phase strategy: Crisis mode if any deficit >60% of requirement

"""
            self._static_context_cache = context
            self._last_cache_update = self.game_state.admitted
            
        return self._static_context_cache
    
    def _detect_game_phase(self) -> str:
        """Detect game phase based on deficits, not just admit count"""
        deficits = self._calculate_deficits()
        total_requirements = sum(constraint["minCount"] for constraint in self.game_state.constraints)
        remaining_slots = self.game_state.venue_size - self.game_state.admitted
        
        # Check for crisis conditions
        critical_deficits = sum(1 for deficit in deficits.values() if deficit > 0)
        max_deficit_ratio = max((deficit / constraint["minCount"] for constraint, deficit in 
                                zip(self.game_state.constraints, deficits.values()) 
                                if constraint["minCount"] > 0), default=0)
        
        # Crisis if large deficits with limited slots
        if max_deficit_ratio > 0.6 or (critical_deficits >= 2 and remaining_slots < 200):
            return "CRISIS"
        elif self.game_state.admitted < 300:
            return "EARLY"
        elif remaining_slots > 200:
            return "MID"
        else:
            return "LATE"
    
    def _calculate_deficits(self) -> Dict[str, int]:
        """Calculate current constraint deficits"""
        deficits = {}
        for constraint in self.game_state.constraints:
            attr = constraint["attribute"]
            min_count = constraint["minCount"]
            current = self.game_state.attribute_counts.get(attr, 0)
            deficits[attr] = max(0, min_count - current)
        return deficits
    
    def _create_decision_prompt(self) -> str:
        """Create minimal decision prompt with only dynamic information"""
        if not self.game_state.current_person:
            return ""
        
        # Get dynamic information only
        attrs = self.game_state.current_person.get("attributes", {})
        candidate_attrs = [attr for attr, value in attrs.items() if value]
        deficits = self._calculate_deficits()
        phase = self._detect_game_phase()
        
        # Find which deficits this candidate helps
        helps_deficits = [attr for attr in candidate_attrs if deficits.get(attr, 0) > 0]
        
        # Get static context (cached)
        static_context = self._get_static_context()
        
        # Build minimal dynamic prompt
        prompt = f"""{static_context}

CURRENT STATE: {self.game_state.admitted}/1000 admitted, {self.game_state.venue_size - self.game_state.admitted} slots left
PHASE: {phase}

DEFICITS: {', '.join(f"{attr}:{deficit}" for attr, deficit in deficits.items() if deficit > 0)}

CANDIDATE: {candidate_attrs}
HELPS: {helps_deficits}

DECISION: ACCEPT/REJECT?"""
        
        return prompt
    
    def make_ai_decision(self) -> Tuple[bool, str]:
        """Use AI model to make accept/reject decision with CPU-only inference"""
        try:
            prompt = self._create_decision_prompt()
            
            # Tokenize with minimal context for CPU
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                max_length=512,
                truncation=True,
                padding=False
            )
            
            # CPU-optimized generation
            with torch.no_grad():
                outputs = self.model.generate(
                    inputs.input_ids,
                    attention_mask=inputs.attention_mask,
                    max_new_tokens=15,
                    temperature=0.1,
                    do_sample=False,
                    pad_token_id=self.tokenizer.eos_token_id
                )
            
            # Decode response
            full_response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            response = full_response[len(prompt):].strip()
            
            # Parse decision
            if response.upper().startswith("ACCEPT"):
                return True, f"AI: {response[:40]}"
            elif response.upper().startswith("REJECT"):
                return False, f"AI: {response[:40]}"
            else:
                logger.warning(f"AI response unclear: '{response[:20]}', using fallback")
                return self._fallback_decision()
                
        except Exception as e:
            logger.error(f"AI decision failed: {e}, using fallback")
            return self._fallback_decision()
    
    def _fallback_decision(self) -> Tuple[bool, str]:
        """Fallback decision logic using optimized rules"""
        if not self.game_state.current_person:
            return False, "No candidate"
        
        attrs = self.game_state.current_person.get("attributes", {})
        candidate_attrs = [attr for attr, value in attrs.items() if value]
        
        # Use cached deficit calculation
        deficits = self._calculate_deficits()
        phase = self._detect_game_phase()
        
        # Get frequencies (cached in static context)
        frequencies = self.game_state.stats.get("relativeFrequencies", {})
        
        # Rule 1: Ultra-rare auto-accept if any deficit exists
        if "creative" in candidate_attrs and deficits.get("creative", 0) > 0:
            return True, "Fallback: Creative ultra-rare with deficit"
        
        # Rule 2: Crisis mode - any deficit help
        if phase == "CRISIS":
            helps_deficit = any(deficits.get(attr, 0) > 0 for attr in candidate_attrs)
            if helps_deficit:
                return True, f"Fallback: Crisis mode - helps {[attr for attr in candidate_attrs if deficits.get(attr, 0) > 0]}"
        
        # Rule 3: Rare attribute with high deficit
        for attr in candidate_attrs:
            if (deficits.get(attr, 0) > 100 and 
                frequencies.get(attr, 0.5) < 0.3):
                return True, f"Fallback: {attr} rare+high deficit"
        
        # Rule 4: Early/mid game - any deficit help
        if phase in ["EARLY", "MID"]:
            helps_deficit = any(deficits.get(attr, 0) > 0 for attr in candidate_attrs)
            if helps_deficit:
                return True, f"Fallback: {phase} deficit help"
        
        # Default reject
        return False, "Fallback: No clear benefit"
    
    def play_game(self, scenario: str = "2", max_decisions: int = 2000) -> Dict:
        """Play a complete game using AI decisions"""
        if not self.start_new_game(scenario):
            return {"success": False, "error": "Failed to start game"}
        
        decisions_made = 0
        game_log = []
        
        logger.info("Starting AI gameplay...")
        
        # Get first person
        person = self.get_next_person()
        
        while person and decisions_made < max_decisions:
            try:
                # Make AI decision
                accept, reasoning = self.make_ai_decision()
                
                # Log decision
                attrs = person.get("attributes", {})
                candidate_attrs = [attr for attr, value in attrs.items() if value]
                
                logger.info(f"Decision {decisions_made + 1}: {'ACCEPT' if accept else 'REJECT'} "
                          f"(Attrs: {candidate_attrs}) - {reasoning[:100]}...")
                
                decision = {
                    "personIndex": person["personIndex"],
                    "accept": accept
                }
                
                game_log.append({
                    "decision_num": decisions_made + 1,
                    "person_index": person["personIndex"],
                    "attributes": candidate_attrs,
                    "decision": "ACCEPT" if accept else "REJECT",
                    "reasoning": reasoning,
                    "admitted": self.game_state.admitted,
                    "rejected": self.game_state.rejected
                })
                
                # Submit decision and get next person
                person = self.get_next_person(decision)
                decisions_made += 1
                
                # Brief pause to avoid overwhelming the API
                time.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Error during decision {decisions_made + 1}: {e}")
                break
        
        # Final results
        final_results = {
            "success": True,
            "game_id": self.game_state.game_id,
            "decisions_made": decisions_made,
            "final_admitted": self.game_state.admitted,
            "final_rejected": self.game_state.rejected,
            "venue_filled": self.game_state.admitted / self.game_state.venue_size,
            "rejection_efficiency": self.game_state.rejected / self.game_state.rejection_budget,
            "constraints_met": self._check_constraints(),
            "game_log": game_log
        }
        
        logger.info(f"Game completed! Admitted: {self.game_state.admitted}/1000, "
                   f"Rejected: {self.game_state.rejected}, Constraints met: {final_results['constraints_met']}")
        
        return final_results
    
    def _check_constraints(self) -> Dict[str, bool]:
        """Check which constraints were satisfied (handles both count and percentage)"""
        constraints_met = {}
        total_admitted = self.game_state.admitted
        
        for constraint in self.game_state.constraints:
            attr = constraint["attribute"]
            current = self.game_state.attribute_counts.get(attr, 0)
            
            # Check if constraint is percentage-based
            if "percentage" in constraint:
                # Percentage requirement (e.g., "≥30% creative")
                required_percentage = constraint["percentage"]
                actual_percentage = (current / total_admitted) * 100 if total_admitted > 0 else 0
                constraints_met[attr] = actual_percentage >= required_percentage
            else:
                # Absolute count requirement
                min_count = constraint["minCount"]
                constraints_met[attr] = current >= min_count
                
        return constraints_met

def main():
    """Main execution function"""
    try:
        # Initialize AI player
        player = BerghainAIPlayer(
            api_base="http://localhost:8080",
            model_name="google/gemma-3n-e1b-it"
        )
        
        # Play game
        results = player.play_game(scenario="2")
        
        if results["success"]:
            print("\n" + "="*60)
            print("BERGHAIN CHALLENGE AI RESULTS")
            print("="*60)
            print(f"Game ID: {results['game_id']}")
            print(f"Decisions Made: {results['decisions_made']}")
            print(f"Final Score: {results['final_admitted']}/1000 admitted ({results['venue_filled']:.1%})")
            print(f"Rejections Used: {results['final_rejected']}/{20000} ({results['rejection_efficiency']:.1%})")
            print("\nConstraints Status:")
            for attr, met in results['constraints_met'].items():
                status = "✓ MET" if met else "✗ FAILED"
                print(f"  {attr}: {status}")
            
            # Save detailed log
            with open(f"berghain_ai_log_{results['game_id']}.json", 'w') as f:
                json.dump(results, f, indent=2)
            print(f"\nDetailed log saved to: berghain_ai_log_{results['game_id']}.json")
        else:
            print(f"Game failed: {results.get('error', 'Unknown error')}")
            
    except KeyboardInterrupt:
        print("\nGame interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        print(f"Fatal error occurred: {e}")

if __name__ == "__main__":
    main()
