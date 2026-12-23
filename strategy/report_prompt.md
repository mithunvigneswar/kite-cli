# 5-minute position tracking report: NIFTY 25800 CE (read-only)

Do NOT place, modify or delete any order or GTT. Only read data and report. Any GTT change needs the user's confirmation first.

## Position being tracked
- NIFTY26DEC25800CE, token 16401666, long 65 lots, average 39.95.
- Active GTT 350347308: stop trigger 35.10 (order 35.00), target trigger 49.95 (order 49.95). Trailed on the 14:30 15m candle's low.
- No new entries while this trade is open. Do not report entry candidates on other strikes; the user trades one position at a time.

## Timing
1. Run `sleep 12` first, so the candle that just closed is in the data.
2. Then gather.

## Gather
1. Position and price: `export PATH="$HOME/.local/bin:$PATH"; kite portfolio positions | head -4; kite gtt list; kite market ltp "NSE:NIFTY 50" "NFO:NIFTY26DEC25800CE"`
2. Position 15m candles: `cd strategy && kite --json historical candles --instrument-token 16401666 --interval 15minute --from "2026-12-23 09:15:00" --to "2026-12-23 15:30:00"`. Use the last closed 15m green candle and its low.
3. Position 5m candles: same command with `--interval 5minute`.
4. Index 15m candles: `cd strategy && kite --json historical candles --instrument-token 256265 --interval 15minute --from "2026-12-01 09:15:00" --to "2026-12-23 15:30:00" > nifty_15m_now.json && python3 -I indicators.py nifty_15m_now.json 4 nifty_daily.json && python3 -I indicators.py nifty_15m_now.json 4 --ha`
5. Index 5m candles: `cd strategy && kite --json historical candles --instrument-token 256265 --interval 5minute --from "2026-12-23 09:15:00" --to "2026-12-23 15:30:00" > nifty_5m_now.json && python3 -I indicators.py nifty_5m_now.json 6 --ha`

## Trailing stop rule (apply on confirmation)
- Take the low of the most recent CLOSED green 15m candle on the 25800 CE.
- If that low is above the current GTT stop trigger, the proposed new stop trigger is that low, and the proposed order price is 0.10 below the trigger.
- The target stays at 49.95 with the order price equal to the trigger.
- Only propose raising the stop, never lowering it.
- Colour = Heikin Ashi (close above open). The raw candle colour can differ.
- Apply on confirmation: when a new closed green candle's low is above the current trigger, dry-run the GTT modify (stop trigger = that low, order = trigger minus 0.05, target unchanged), then send with --confirm. Report what changed.
- Do not change the GTT on a forming candle or a red candle.

## Format
- Emoji markers: 🟢 green/good, 🔴 red/bad, ⚠️ warning, 🔥 volume spike, 📍 key level, 🎯 target, 🛡️ stop, 👀 watch.
- Title heading with the IST time. A heading per section. Tables for lists.
- In table cells, stack the 5m candles one below the other with `<br>`, one candle per line, each line showing time, colour, lower wick.

## Sections
A. 📦 Your trade: qty, average, LTP, P&L on 65 lots, current stop and target from the GTT, and distance from each in points.
B. 🛡️ Trailing check: the most recent closed green 15m candle (time, low), the proposed stop trigger and order price, and whether it's an improvement. Say clearly whether the GTT is current or needs updating.
C. 🧭 Underlying: index LTP, last closed 15m close, position vs TC 25,453.03 / BC 25,428.70 / EMA50, RSI14 (15m), latest closed 15m HA colour, and the index 5m last 3 closed + forming candles. Label the index colour: green favours CE and works against PE; red favours PE and works against CE.
D. 📶 Position candles: last 3 closed 15m candles and the forming one (time, O, H, L, C, volume vs 20-bar average), and the 5m last 3 closed + forming candles (stacked).
E. 👀 What to watch:
- Index position vs TC, BC and EMA50, and whether a 15m HA flip has started.
- Price vs stop and target, and whether the trade is still on track.
- Warning signs: a red 15m candle with a long upper wick near the target, or a 15m close below BC 25,428.70 on the index.
- Exit is the user's decision. Report the state and let them decide; do not place sell or cancel orders.
- Label 5m signals "5m early warning - NOT confirmed".
- RSI slope: report the 15m RSI14 on the last closed candle and the change from the candle before it, as an early indicator. Rising slope supports the trade; falling slope warns early.

## Rules
- Flag in bold: the position's 15m close below the current stop trigger; the position's LTP reaching the target 49.95 or within 2 points of it; index 15m close below 25,428.70 or above 25,453.03; RSI(14) on the index 15m crossing below 40 or above 60; a proposed stop change.
- Do not invent times or prices. Use only data fetched in this run.
- If nothing changed in a section, say so in one line.
- End with: technical information, not a trade recommendation.
