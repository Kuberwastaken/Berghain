"""
Configuration for Berghain Challenge AI Player
"""

# Model Configuration
MODEL_CONFIG = {
    "name": "google/gemma-3n-e1b-it",
    "quantization": {
        "load_in_4bit": True,
        "bnb_4bit_compute_dtype": "float16",
        "bnb_4bit_use_double_quant": True,
        "bnb_4bit_quant_type": "nf4"
    },
    "generation": {
        "max_new_tokens": 150,
        "temperature": 0.3,
        "do_sample": True,
        "repetition_penalty": 1.1
    }
}

# API Configuration
API_CONFIG = {
    "base_url": "http://localhost:8080",
    "player_id": "7e128072-91d2-440a-896b-df5724505841",
    "default_scenario": "2",
    "request_delay": 0.1  # seconds between requests
}

# Game Strategy Configuration
STRATEGY_CONFIG = {
    "phases": {
        "early_threshold": 300,
        "mid_threshold": 700
    },
    "rare_thresholds": {
        "ultra_rare": 0.1,  # < 10% frequency
        "rare": 0.2,        # < 20% frequency
        "uncommon": 0.4     # < 40% frequency
    },
    "crisis_management": {
        "deficit_ratio_critical": 0.6,
        "minimum_deficit_for_crisis": 50
    }
}

# Logging Configuration
LOGGING_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s - %(levelname)s - %(message)s",
    "save_game_logs": True,
    "log_directory": "game_logs"
}
