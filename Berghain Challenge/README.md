# Berghain Challenge UI

Vanilla JS frontend to play the Berghain Challenge via its HTTP API.

## Features
- Start new game (choose scenario; playerId fixed for solo use)
- Display constraints, relative frequencies, correlations
- Show next person attributes with heuristic accept/reject suggestion
- Keyboard shortcuts: A/Enter accept, R/Backspace reject, N new game, Space toggle auto-play
- Auto-play mode (immediate) using simple heuristic
- Progress bars for admitted and each constraint
- Export log of decisions as JSON
- Persists last chosen scenario to localStorage
- Separate manual-play interface (`manual.html`) with:
	- Deficit-based phase badge (EARLY / MID / LATE / CRISIS)
	- Skip action
	- Compact stats cards ordered by rarity
	- Personal notes box and collapsible live event log
	- Strategy aid panel (heuristics reminders)

## Usage
1. Start local proxy: `npm run proxy` (forwards to `https://berghain.challenges.listenlabs.ai` with permissive CORS).
2. Open `index.html` directly in a browser (UI points to `http://localhost:8080`).
3. Player ID is fixed to `7e128072-91d2-440a-896b-df5724505841`.
4. Pick scenario (1-3) and click "New Game".
4. Use A / Enter to accept, R / Backspace to reject; suggestion line helps decisions.
6. Toggle auto-play to let heuristic run at zero delay.
7. Export log when finished.
 8. For manual-focused experience open `manual.html` (keys: Enter accept, Backspace reject, S skip, N new, L toggle log).

## Heuristic (Simple)
Accept if candidate contributes to any attribute still below its required minimum. Otherwise reject until all mins satisfied, then accept everyone to fill remaining slots.

You can improve this by factoring in probabilities & correlations.

## Extending
Enhance `heuristicSuggestAccept` in `src/app.js` to compute expected deficit given remaining slots and attribute frequencies. You could approximate expected remaining counts and conditionally accept neutral candidates if risk of missing constraints is low.

## Theming
Fully dark, glassy panels, animated progress bars, suggestion badges. Customize via CSS variables at top of `styles.css`.

## License
MIT
