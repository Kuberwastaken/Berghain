# 🎭 Berghain Challenge AI Agent

A sophisticated Multi-Armed Bandit optimization system for the Berghain Challenge, featuring multiple advanced strategies and parameter tuning capabilities.

## 🚀 Features

### 🤖 4 Advanced Bandit Strategies

1. **UCB Bandit (Upper Confidence Bound)** - The proven champion
   - Excellent exploration-exploitation balance
   - Confidence-based decision making
   - Consistently achieves 850-900 rejections with constraint satisfaction

2. **Thompson Sampling** - Bayesian approach
   - Beta distribution-based probability sampling
   - Natural uncertainty handling
   - Fast adaptation to constraint patterns

3. **Gittins Index** - Optimal stopping theory
   - Theoretically optimal for discounted rewards
   - Forward-looking decision making
   - Sophisticated mathematical foundation

4. **Epsilon-Greedy** - Simple but effective
   - Random exploration with fixed probability
   - Reliable baseline performance
   - Easy to understand and tune

### 🎯 Key Capabilities

- **Multi-threaded execution** - Test all strategies simultaneously
- **Parameter tuning** - Optimize confidence, window size, discount factors, and epsilon values
- **Constraint tracking** - Real-time monitoring of venue requirements
- **Phase-based strategies** - Adaptive approaches for different game phases
- **Comprehensive logging** - Detailed performance metrics and analysis

## 🎮 Quick Start

### Prerequisites
```bash
# Install uv (modern Python package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Installation
```bash
git clone <repository-url>
cd berghain-agent
uv sync
```

### Basic Usage

#### Test Individual Strategies
```bash
# Test the champion UCB bandit
uv run python main.py play bandit --scenario 1

# Test Thompson Sampling
uv run python main.py play bandit-thompson --scenario 1

# Test Gittins Index
uv run python main.py play bandit-gittins --scenario 1

# Test Epsilon-Greedy
uv run python main.py play bandit-greedy --scenario 1
```

#### Run All Strategies in Parallel
```bash
# Compare all 4 strategies simultaneously on Scenario 1
uv run python threaded_4_bandits_s1.py
```

#### List Available Strategies
```bash
uv run python main.py list
```

## 🔧 Parameter Tuning

### Understanding Parameters

| Strategy | Parameter | Description | Recommended Range |
|----------|-----------|-------------|-------------------|
| UCB Bandit | `confidence` | Exploration vs exploitation balance | 1.5-2.5 |
| UCB Bandit | `window_size` | Memory of recent decisions | 150-250 |
| Thompson | `window_size` | Adaptation speed | 100-300 |
| Gittins | `discount_factor` | Future vs immediate rewards | 0.90-0.99 |
| Gittins | `window_size` | Decision history length | 150-250 |
| Epsilon-Greedy | `epsilon` | Random exploration probability | 0.05-0.20 |
| Epsilon-Greedy | `window_size` | Memory window | 150-250 |

### Current Optimized Parameters
```python
# Proven effective settings
UCB_Bandit(confidence=2.2, window_size=200)        # Champion
Thompson(window_size=150)                           # Fast adaptation  
Gittins(discount_factor=0.95, window_size=200)     # Immediate focus
EpsilonGreedy(epsilon=0.2, window_size=200)        # High exploration
```

## 📊 Performance Targets

### Scenario 1 (S1)
- **Target**: < 787 rejections (leaderboard threshold)
- **Constraints**: 600 young, 600 well_dressed
- **Venue Capacity**: 1000 people
- **Current Best**: ~850-900 rejections with constraint satisfaction

### Multi-Scenario Support
- **S1**: Basic constraint satisfaction
- **S2**: Increased complexity and constraints  
- **S3**: Maximum difficulty with multiple constraints

## 🏗️ Architecture

```
berghain-agent/
├── src/berghain_agent/
│   ├── api/           # API client and models
│   ├── game/          # Game engine and logic
│   └── strategies/    # All bandit strategies
│       ├── advanced.py        # UCB Bandit (champion)
│       ├── bandit_variants.py # Thompson, Gittins, Epsilon-Greedy
│       ├── hybrid_phase_bandit.py # Phase-based strategies
│       └── base.py           # Strategy interface
├── main.py                   # CLI interface
├── threaded_4_bandits_s1.py # Parallel testing
└── results/                 # Performance data
```

## 🎯 Strategy Insights

### UCB Bandit Success Factors
- **Constraint-leading logic**: Ensures constraint progress always exceeds venue capacity
- **Dynamic confidence**: Adapts exploration based on game phase
- **Sliding window memory**: Maintains recent decision context

### Phase-Based Approach
1. **Early Phase (0-300 people)**: High exploration to discover patterns
2. **Mid Phase (300-700 people)**: Constraint-focused optimization
3. **Late Phase (700-1000 people)**: Capacity filling with constraint maintenance

### Key Performance Insight
> "Constraint progress percentage must ALWAYS exceed venue capacity percentage"

This breakthrough insight drives the most successful strategies.

## 🔬 Advanced Features

### Hybrid Strategies
- **HybridPhaseBanditStrategy**: Switches algorithms by game phase
- **AdaptiveHybridBanditStrategy**: Adapts based on constraint vs capacity ratios

### Constraint Tracking
- Real-time monitoring of attribute requirements
- Mathematical feasibility checking
- Dynamic urgency scoring

### Multi-threaded Testing
- Parallel strategy execution
- Thread-safe result collection
- Comprehensive performance analysis

## 📈 Results Analysis

The system provides detailed metrics:
- **Rejection count** (primary optimization target)
- **Acceptance rate** (efficiency measure)
- **Constraint satisfaction** (requirement fulfillment)
- **Execution time** (performance measure)
- **Thread-safe logging** (parallel execution data)

## 🎪 Competition Ready

This system is designed for the Berghain Challenge competition:
- **Leaderboard targeting**: < 787 rejections for S1
- **Constraint satisfaction**: 100% requirement fulfillment
- **Multi-scenario support**: S1, S2, S3 optimization
- **Parameter optimization**: Fine-tuned for maximum performance

## 🤝 Contributing

The codebase is modular and extensible:
1. Add new strategies by extending the `Strategy` base class
2. Implement parameter tuning for new algorithms
3. Add constraint tracking for complex scenarios
4. Extend multi-threading for performance testing

## 📝 License

Open source - feel free to use, modify, and improve!

---

**🎭 Ready to optimize your way into Berghain!** 🚀
