# NIFTY options entry framework

Scripts and prompts for the 15-minute Heikin Ashi entry framework on NIFTY 50 options.

## Setup
1. Kite CLI installed and logged in (`kite doctor` passes).
2. Download the instrument master into this folder (large, not committed):
   `kite market instruments --out strategy/nfo_all.json`
3. Run commands from the `strategy/` folder, for example:
   `python3 -I entry_scan.py --min 20 --max 40 --window 1000`

## Files
- `indicators.py`: RSI(14, Wilder), Bollinger Bands(20, 2), EMA(50), CPR, Heikin Ashi (`--ha`).
- `entry_scan.py`: entry check for the tracked CE and PE in the premium band; prints the 15m rule, 5m 3-green check and the forming candles.
- `strike_picker.py`: lists band strikes for the expiry rule (roll to next expiry in the same week, `--use-same-week` to turn off).
- `report_prompt.md`: instructions for the scheduled 5-minute report.
- `NOTES.md`: rules, decisions and trade log.

Read-only. Order and GTT changes are made only by hand after confirmation.

## GitHub account
- Use the personal account **mithunvigneswar** for this framework and its fork: `https://github.com/mithunvigneswar/kite-cli`.
- Branch: `strategy-framework`, pushed to the `personal` remote. `origin` is the upstream `zerodha/kite-cli`, not this work.
- Before pushing, check the active account: `gh auth status` should show `mithunvigneswar` as active. Switch with `gh auth switch -h github.com -u mithunvigneswar`.
