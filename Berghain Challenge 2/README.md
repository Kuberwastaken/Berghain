# berghain-bouncer-challenge

Coding challenge from https://berghain.challenges.listenlabs.ai/

- [Rules.md](./Rules.md)
- [API.md](./API.md)

## effort

- 03:00-03:30 concept for algo-02
- 03:30-04:30 boilerplate code (loop, logs, api calls)
- 04:30-05:15 implement algo-02
- 13:45-14:45 test algo-02

## results

- algo-02 was able to beat gpt-5-pro: ![algo-02 results](results_algo-02.png)

## algo-03

Focus: reduce rejection count by:
- Dynamic risk threshold that is lenient early, stricter late.
- Auto-accept for attributes that are currently scarce (high remaining_needed/remaining_spots).
- Multi-cover reward (people satisfying multiple still-needed attributes get preference).
- Mild stochastic acceptance for borderline early cases to avoid getting behind.

Run (adjust scenario 1|2|3):

```powershell
python .\algo-03.py  # default scenario inside file
```

Or edit last line in `algo-03.py` to switch scenario.
