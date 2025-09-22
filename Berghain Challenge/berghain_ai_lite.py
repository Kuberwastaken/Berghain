#!/usr/bin/env python3
"""
Lightweight Berghain Challenge AI Player
Optimized for fast inference with Gemma 3n-e1b-it
"""

import requests
import json
import time
import logging
from typing import Dict, List, Optional, Tuple
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
import re
from config import MODEL_CONFIG, API_CONFIG, STRATEGY_CONFIG

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class OptimizedBerghainAI:
    """Lightweight AI player optimized for fast decisions"""
    
    def __init__(self):
        self.api_base = API_CONFIG["base_url"]
        self.player_id = API_CONFIG["player_id"]
        self.game_state = {}
        self._load_model()
        
    def _load_model(self):
        """Load model with aggressive optimizations"""
        logger.info("Loading optimized Gemma 3n model...")
        
        # Even more aggressive quantization
        quant_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
            bnb_4bit_quant_type="nf4"
        )
        
        # Load tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_CONFIG["name"],
            trust_remote_code=True
        )
        
        # Load model
        self.model = AutoModelForCausalLM.from_pretrained(
            MODEL_CONFIG["name"],
            quantization_config=quant_config,
            device_map="auto",
            trust_remote_code=True,
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True
        )
        
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
            
        logger.info("✓ Model loaded successfully")
    
    def start_game(self, scenario="2"):
        """Start new game and get initial state"""
        try:
            response = requests.get(f"{self.api_base}/new-game", params={
                "scenario": scenario,
                "playerId": self.player_id
            })
            response.raise_for_status()
            
            data = response.json()
            self.game_state = {
                "game_id": data["gameId"],
                "constraints": data.get("constraints", []),
                "stats": data.get("attributeStatistics", {}),
                "admitted": 0,
                "rejected": 0,
                "attribute_counts": {},
                "venue_size": 1000,
                "rejection_budget": 20000
            }
            
            logger.info(f"Game started: {self.game_state['game_id']}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start game: {e}")
            return False
    
    def get_next_person(self, decision=None):
        """Get next person to evaluate"""
        try:
            params = {"gameId": self.game_state["game_id"]}
            
            if decision:
                params.update({
                    "personIndex": decision["personIndex"],
                    "accept": str(decision["accept"]).lower()
                })
                
                # Update counts if accepted
                if decision["accept"] and "current_person" in self.game_state:
                    attrs = self.game_state["current_person"].get("attributes", {})
                    for attr, value in attrs.items():
                        if value:
                            self.game_state["attribute_counts"][attr] = \
                                self.game_state["attribute_counts"].get(attr, 0) + 1
            else:
                params["personIndex"] = "0"
            
            response = requests.get(f"{self.api_base}/decide-and-next", params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if data["status"] == "running":
                self.game_state["admitted"] = data["admittedCount"]
                self.game_state["rejected"] = data["rejectedCount"]
                self.game_state["current_person"] = data.get("nextPerson")
                return self.game_state["current_person"]
            else:
                logger.info(f"Game ended: {data['status']}")
                return None
                
        except Exception as e:
            logger.error(f"API error: {e}")
            return None
    
    def create_decision_prompt(self, person):
        """Create concise decision prompt"""
        attrs = person.get("attributes", {})
        candidate_attrs = [attr for attr, value in attrs.items() if value]
        
        # Calculate deficits
        deficits = {}
        for constraint in self.game_state["constraints"]:
            attr = constraint["attribute"]
            min_count = constraint["minCount"]
            current = self.game_state["attribute_counts"].get(attr, 0)
            deficits[attr] = max(0, min_count - current)
        
        # Get frequencies
        frequencies = self.game_state["stats"].get("relativeFrequencies", {})
        
        # Determine game phase
        admitted = self.game_state["admitted"]
        if admitted < STRATEGY_CONFIG["phases"]["early_threshold"]:
            phase = "EARLY"
        elif admitted < STRATEGY_CONFIG["phases"]["mid_threshold"]:
            phase = "MID"
        else:
            phase = "LATE"
        
        # Find critical deficits and rare attributes
        critical_deficits = [attr for attr, deficit in deficits.items() if deficit > 50]
        rare_attrs = [attr for attr in candidate_attrs 
                     if frequencies.get(attr, 0.5) < STRATEGY_CONFIG["rare_thresholds"]["rare"]]
        ultra_rare_attrs = [attr for attr in candidate_attrs 
                           if frequencies.get(attr, 0.5) < STRATEGY_CONFIG["rare_thresholds"]["ultra_rare"]]
        
        prompt = f"""BERGHAIN DECISION - {phase} PHASE ({admitted}/1000)

CANDIDATE: {', '.join(candidate_attrs) if candidate_attrs else 'No attributes'}
HELPS DEFICITS: {[attr for attr in candidate_attrs if deficits.get(attr, 0) > 0]}
RARE ATTRS: {ultra_rare_attrs} (ultra) + {rare_attrs} (rare)

CRITICAL DEFICITS: {critical_deficits}
REMAINING: {self.game_state['venue_size'] - admitted} slots, {self.game_state['rejection_budget'] - self.game_state['rejected']} rejections

STRATEGY:
- ULTRA-RARE (creative): AUTO-ACCEPT
- EARLY: Hoard rare attributes
- MID/LATE: Fill deficits efficiently

DECISION: ACCEPT or REJECT?"""
        
        return prompt
    
    def make_decision(self, person):
        """Make AI decision with optimizations"""
        try:
            prompt = self.create_decision_prompt(person)
            
            # Quick tokenization
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                max_length=1024,  # Reduced context
                truncation=True,
                padding=False
            ).to(self.model.device)
            
            # Fast generation
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=50,  # Reduced output
                    temperature=0.2,    # Lower temperature
                    do_sample=False,    # Greedy for consistency
                    pad_token_id=self.tokenizer.eos_token_id
                )
            
            # Decode and parse
            response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            response = response[len(prompt):].strip()
            
            # Extract decision
            if "ACCEPT" in response.upper():
                return True, "AI: ACCEPT"
            elif "REJECT" in response.upper():
                return False, "AI: REJECT"
            else:
                # Fallback to rule-based decision
                return self._rule_based_decision(person)
                
        except Exception as e:
            logger.warning(f"AI decision failed: {e}")
            return self._rule_based_decision(person)
    
    def _rule_based_decision(self, person):
        """Fast rule-based fallback"""
        attrs = person.get("attributes", {})
        candidate_attrs = [attr for attr, value in attrs.items() if value]
        
        # Calculate deficits
        deficits = {}
        for constraint in self.game_state["constraints"]:
            attr = constraint["attribute"]
            min_count = constraint["minCount"]
            current = self.game_state["attribute_counts"].get(attr, 0)
            deficits[attr] = max(0, min_count - current)
        
        frequencies = self.game_state["stats"].get("relativeFrequencies", {})
        
        # Ultra-rare auto-accept
        if "creative" in candidate_attrs:
            return True, "Rule: Creative ultra-rare"
        
        # High deficit + rare combo
        for attr in candidate_attrs:
            if (deficits.get(attr, 0) > 100 and 
                frequencies.get(attr, 0.5) < 0.3):
                return True, f"Rule: {attr} rare+deficit"
        
        # Any deficit help in early/mid game
        phase = "EARLY" if self.game_state["admitted"] < 300 else "MID" if self.game_state["admitted"] < 700 else "LATE"
        if phase in ["EARLY", "MID"]:
            helps_deficit = any(deficits.get(attr, 0) > 0 for attr in candidate_attrs)
            if helps_deficit:
                return True, f"Rule: {phase} deficit help"
        
        # Default reject
        return False, "Rule: No clear benefit"
    
    def play_game(self, scenario="2", max_decisions=2000):
        """Play complete game with AI"""
        if not self.start_game(scenario):
            return {"success": False}
        
        decisions_made = 0
        decisions_log = []
        
        # Get first person
        person = self.get_next_person()
        
        start_time = time.time()
        
        while person and decisions_made < max_decisions:
            try:
                # Make decision
                accept, reasoning = self.make_decision(person)
                
                # Log decision
                attrs = person.get("attributes", {})
                candidate_attrs = [attr for attr, value in attrs.items() if value]
                
                logger.info(f"#{decisions_made + 1}: {'✓' if accept else '✗'} "
                          f"{candidate_attrs} - {reasoning}")
                
                decisions_log.append({
                    "decision": decisions_made + 1,
                    "attributes": candidate_attrs,
                    "accept": accept,
                    "reasoning": reasoning
                })
                
                # Submit decision
                decision = {
                    "personIndex": person["personIndex"],
                    "accept": accept
                }
                
                person = self.get_next_person(decision)
                decisions_made += 1
                
                # Minimal delay
                time.sleep(0.05)
                
            except Exception as e:
                logger.error(f"Decision error: {e}")
                break
        
        # Results
        elapsed = time.time() - start_time
        
        # Check constraints
        constraints_met = {}
        for constraint in self.game_state["constraints"]:
            attr = constraint["attribute"]
            min_count = constraint["minCount"]
            current = self.game_state["attribute_counts"].get(attr, 0)
            constraints_met[attr] = current >= min_count
        
        results = {
            "success": True,
            "game_id": self.game_state["game_id"],
            "decisions": decisions_made,
            "admitted": self.game_state["admitted"],
            "rejected": self.game_state["rejected"],
            "constraints_met": constraints_met,
            "elapsed_time": elapsed,
            "decisions_per_second": decisions_made / elapsed if elapsed > 0 else 0,
            "venue_filled": self.game_state["admitted"] / 1000,
            "decisions_log": decisions_log
        }
        
        logger.info(f"Game complete! {self.game_state['admitted']}/1000 admitted, "
                   f"{decisions_made} decisions in {elapsed:.1f}s "
                   f"({results['decisions_per_second']:.1f} dec/s)")
        
        return results

def main():
    """Run the optimized AI player"""
    try:
        print("🤖 Starting Berghain Challenge AI Player")
        print("📊 Model: Gemma 3n-e1b-it (optimized)")
        
        player = OptimizedBerghainAI()
        results = player.play_game()
        
        if results["success"]:
            print("\n" + "="*50)
            print("🎯 RESULTS")
            print("="*50)
            print(f"Score: {results['admitted']}/1000 ({results['venue_filled']:.1%})")
            print(f"Efficiency: {results['decisions_per_second']:.1f} decisions/sec")
            print(f"Rejections: {results['rejected']}/20000")
            
            print("\n📋 Constraints:")
            all_met = True
            for attr, met in results['constraints_met'].items():
                status = "✓" if met else "✗"
                print(f"  {status} {attr}")
                if not met:
                    all_met = False
            
            if all_met:
                print("\n🎉 ALL CONSTRAINTS SATISFIED!")
            else:
                print("\n⚠️  Some constraints failed")
            
            # Save results
            filename = f"ai_results_{results['game_id']}.json"
            with open(filename, 'w') as f:
                json.dump(results, f, indent=2)
            print(f"\n💾 Results saved: {filename}")
        
    except KeyboardInterrupt:
        print("\n⏹️  Game stopped by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    main()
