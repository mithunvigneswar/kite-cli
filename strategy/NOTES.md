# Framework notes and decisions

## Entry rule (current)
- **Signal candle:** the last CLOSED 15m Heikin Ashi candle is green. A lower wick on this candle is allowed.
- **Volume:** signal candle volume is above its 20-bar average.
- **Prior candles:** the two closed candles before the signal are red.
- **Confirmation:** the next 15m candle is forming green. A candle with no lower wick is preferred, not required.
- **After 14:45:** the confirmation candle's volume pace must also be at or above its 20-bar average.
- **Trade window:** new trades 09:45 to 15:15 IST.
- Forming candles are information only. Decisions use closed 15m candles plus the forming confirmation above.

## Early signals (not entries on their own)
- **5m 3-green with no lower wick:** discretionary early-entry candidate, decided by the user. Not an entry by itself.
- **5m red after a green run:** early warning, labelled "NOT confirmed".
- **RSI slope:** change in 15m RSI(14) from the candle before the signal. Rising supports the trade; falling warns early.
- **Bollinger band width:** squeeze check is not yet in the scan. Needs a definition before use.

## Stops and targets
- **Initial stop:** -25% from entry. **Target:** +25%.
- **Trailing (breakouts):** raise the stop to the low of the most recent closed green 15m candle, only if it is above the current stop. Order price is 0.05 to 0.10 below the trigger. Target matches its trigger.
- **Sideways or longer trades:** keep the original stop. Sideways definition still to be agreed (proposed: index closes inside TC–BC for 3+ closed 15m candles, RSI 40–60).
- **Trail timing lesson (23 Dec):** the stop was raised on a closed candle after the price had already fallen below the new level. The GTT fired immediately. Add a buffer: new stop must sit at least a few points below the current price.

## Band-based targets (23 Dec, user rule)
- **Bounce off the lower band:** target is the middle band (15-minute Bollinger 20, 2). Do not hold for the upper band on a bounce trade.
- **Lower-band crossing into the upper band:** the trade can run to the upper band.
- **Bounce off the middle band:** the middle band is support, so enter only on a closed candle that holds above it.
- Middle band as resistance: a long entered below the middle band takes partial profit at the middle band and trails the rest.

## Strike selection (user rule, 23 Dec)
- **Out-of-the-money filter:** 200 points minimum. CE strikes must be at least 200 points above spot, PE strikes at least 200 points below spot.
- Applied in `strike_picker.py` and `entry_scan.py` via `--min-otm` (default 200).
- Reason: avoid high-premium strikes close to ITM. Premium band 20–40 still applies.

## Position sizing and expiry
- NIFTY 65 lots per contract. Trade one position at a time.
- Expiry rule: use the nearest listed expiry, rolled to the next one when today is in the same Monday–Sunday week as that expiry.

## Trade log
### 23 Dec 2026, NIFTY26DEC25800CE (live)
- **Entry:** market BUY 65 at 39.95, 14:21:37. The framework's 15m signal was at the 14:00 candle, with confirmation during the 14:15 candle. Entry was about 5–6 minutes late.
- **Stop path:** -25% stop 29.95, then trailed to 31.90 (14:15 low), then to 35.10 (14:30 low, applied after the price fell through it).
- **Exit:** the 35.10 stop fired; manual market SELL 65 at 34.20 at 14:48:33.
- **Result:** -373.75 on 65 lots. The original -25% stop would have been -650 if it filled at 29.95.
- **Learning:** the trail helped against the original stop but was applied late. The entry was also late, after most of the move.

## Backtest: index proxy, 14–23 Dec 2026 (8 sessions)
- **Method:** strategy/backtest_index.py. Runs the 15m HA rule on the NIFTY index, with futures volume as the volume check. Long = green signal after two reds, short = red after two greens. Target +25 index points, stop -15 points, one trade at a time, timeout at 15:15.
- **Volume filter on (futures volume above 20-bar average):** 4 trades, 0 wins, 4 losses, -60 pts.
- **Volume filter off:** 24 trades, 9 wins, 15 losses, 38% win rate, net 0 pts. Break-even win rate at 25/15 is 37.5%, so no measurable edge.
- **Limits:** index points, not option premium. Only 8 sessions. Option history for expired strikes is not available from the instrument master, so this can't yet test the option rules.
- **Next:** extend the sample to 20+ sessions before any rule change. Don't tune to single trades.

## Option backtest: 29 Dec expiry strikes, 2 Nov to 23 Dec 2026
- **Data window:** 15-minute option candles from early November through the 15:15 candle on 23 Dec (34–37 sessions per strike). The 15:30 candle is not in the data.
- **Method:** strategy/backtest_option.py. Rule entry at the close of the green confirmation candle, stop -25%, target +25%, trail to the low of each closed green candle, EOD 15:15, one trade at a time.
- **Results, 65 lots:**
  - 25800 CE: 2 trades, 1 target (+604, 22 Dec), 1 stop (-718, 23 Dec). Net -114.
  - 25900 CE: 1 trade, target (+390, 22 Dec).
  - 25150 PE: 1 trade, stop (-670, 23 Dec).
  - 25100 PE: 1 trade, stop (-535, 23 Dec).
- **Your 23 Dec orders against the rule:**
  - 25900 CE, bought 20.00 at 12:46, stopped at 17.00 (-195). The rule gave no signal for this entry.
  - 25800 CE, bought 39.95 at 14:21, sold 34.20 (-374). The rule enters at 46.15 (14:15 close), so its loss is larger (-718) even with the same trail exit at 35.10.
- **Limit:** the rule's entry at the candle close is later than a live entry during the candle. That cost about 6 points on the 25800 CE.
- **Sample:** only 5 trades across 4 strikes. Too few to judge; widen to all band strikes before any rule change.

## Targets and stops: percentage rule
- **Target and stop are percentages of the entry price:** +25% target, -25% stop. Not points.
- The option backtest (`backtest_option.py`) follows this rule.
- The index backtest (`backtest_index.py`) used index points (+25 / -15). Those results are provisional and not comparable. Redo them in percentage terms if the index test is used again.

## Rule backtest across all 29 Dec strikes, 2 Nov to 23 Dec 2026
- **Script:** strategy/backtest_rules.py. Applies the 15m HA rule, 20–40 band, 200-point OTM filter at the signal time, +25% / -25% of entry with trailing, one position at a time, entries no later than 15:15.
- **Result:** 11 trades. Targets 2, stops 6, end-of-day 3. Win rate 25% of decided trades. Net +188 on 65 lots. Average win +546, average loss -172.
- **Trades:** 2 wins were on 22 Dec (25050 PE and 25850 CE). Most losses were stops within 1–3 candles of entry.
- **Caveat:** small sample. Not yet analysed in depth. Analysis of losing trades is the next step.

## Successful user trades (validation population, 2 Nov to 23 Dec)
- **Only winning trade found in the order history:** BUY 130 × NIFTY26DEC24900PE at 21.15 (10:15, market). SELL 65 at 26.50 (10:26:58), SELL 65 at 22.35 (10:32:53). Result +425.75.
- **Why it worked:** the premium was in the band, the strike was about 500 points out of the money, the 5-minute went green for four candles with rising volume at 10:20–10:25, and the first half hit +25% within about 10 minutes.
- **Entry type:** a discretionary 5-minute early entry (three green 5m candles, no lower wick on the first two), not the 15-minute rule. The 15-minute rule would not have triggered on this entry: the 10:00 candle was green and its volume was below average.
- **Exit comparison:** the rule (+25% on the full position) would have sold all 130 lots at 26.44 on the 10:25 five-minute candle, for about +687. The actual split exit gave +425.75. The second half was sold early at 22.35, before its +25% target.
- **Limit:** the order API only returns today's orders. Earlier trades need to be supplied from Kite's order history.

## Condition ablation, all 29 Dec strikes, 2 Nov to 23 Dec
- **Script:** strategy/backtest_ablation.py. Tests all 32 combinations of: V volume above 20-bar average, B premium 20–40, O 200-point OTM, P two red candles before the signal, T time window. Confirmation always required. Win rate counts target vs stop only.
- **Best win rate:** V+B+P (and with O): 25%, 2 wins / 6 losses, +188. Only 11 trades.
- **Volume and the two-red-candle condition matter most.** B+P 13% win rate; V+B+P 25%.
- **T and O made no difference** in this sample.
- **Largest net P&L** (V alone +25,329; V+P +21,897) comes from end-of-day exits with low win rates. Not reliable.

## Bollinger Band conditions (base: HA + BB), 2 Nov to 23 Dec
- **Script:** strategy/backtest_bb.py. Option 15m BB(20, 2), continuous per strike. M = reclaim of the middle band. L = recovery from the lower band. Combined with the HA rule and the V/B/O/P/T filters.
- **Result:** BB conditions added few trades. Best with at least 5 trades: V+O+P with L, 25% win rate, 5 trades, +383. V+B+P without BB stays the best sample (25%, 11 trades, +188).
- **Not yet implemented:** the target rule for a lower-band bounce (target = middle band). The results above use +25% for all trades.

## Pullback entries on Bollinger bands (HA base), 2 Nov to 23 Dec
- **Script:** strategy/backtest_pullback.py. LB = lower-band touch and bounce, target middle band. MB = middle-band touch and bounce, target upper band. Baseline = no band touch, +25%.
- **Middle-band bounce (MB):** 59 trades with volume, 19% win rate, +1,689 net. Without volume, 69 trades, 16%. Best improvement over baseline (2–4%) with a usable sample.
- **Lower-band bounce (LB):** 9% win rate on 22 trades, 7% with volume on 15 trades. Worse.
- **Baseline without band filter and with volume:** 4% win rate on 105 trades, net +18,769. The net is driven by end-of-day exits, not targets.
- **Win rate counts target vs stop only.** End-of-day exits are not counted in the win rate.

## Feature study: what separates winners from losers (HA base, 176 signals, 2 Nov to 23 Dec)
- **Script:** strategy/study_features.py. Every qualifying signal across all 29 Dec strikes, simulated independently. Outcome counts only target vs stop: 16 wins, 110 stops, 50 end-of-day.
- **Single features with a visible gap:** index regime bear 23% vs bull 2% and chop 0%. Index below EMA50 20% vs above 2%. Volume above average 28% vs 10%. Option RSI below 40 19% vs 8% at 40–55. Rising option RSI 15% vs 0%. Index below CPR 19% vs above 5%.
- **Combinations:** the top ones (for example, bear regime plus option RSI below 40) have 0 wins in the training period (2 Nov to 10 Dec) and all their wins in the test period. They look like a fit to recent conditions, not a reliable filter.
- **Only robust-looking signal so far:** volume above average. 11% in training, 44% in test, on small numbers.
- **Data limit:** 29 Dec option history only goes back to early November, so the sample is structurally small. More edge tests need forward data logged by the scanner.

## Feature study rerun: all HA signals (no premium or OTM filter), 2 Nov to 23 Dec
- **Correction:** the 20–40 band and the 200-point OTM rule were strike-selection filters, not strategy parameters. The signal set now includes every HA-qualifying signal, with premium band and OTM distance as features only.
- **Sample:** 4,586 signals, 3,636 decided. Base win rate (target vs stop) 5.2%.
- **Strongest single features:** mid-session window 11:00–13:30 at 8.3% (am 2.6%, pm 0.3%). Option RSI below 40 at 9.4% (40–55 at 4.0%). PE at 6.0% vs CE at 4.5%. Bear regime 8.4%. Index below EMA50 7.5%. Premium 20–40 at 12.7%, under 20 at 15.5%, over 40 at 4.6%.
- **Combinations with a train (2–10 Dec) and test (11–23 Dec) split:**
  - Mid window + PE + volume above average: 17% overall, 14% train (115 trades), 29% test (31 trades).
  - Option RSI below 40 + mid window: 14% overall, 11% train (377 trades), 24% test (135 trades). Largest sample that holds in both halves.
  - Bear regime + mid window: 12% overall, 5% train, 22% test. Weaker in the training half.
- **Caveat:** signals overlap across strikes at the same time and are simulated independently, so the samples are not independent. Confirm forward before adopting any rule.

## Pre-condition checklist (deterministic)
- **Script:** strategy/preconditions.py. Checks the latest HA signal on a strike's 15m candles against:
  - P1 time 11:00–13:30 on the signal candle.
  - P2 option RSI(14) below 40.
  - P3 put side.
  - P4 volume above the 20-bar average.
- **Set A (P1 + P2):** largest sample that held in both periods.
- **Set B (P1 + P3 + P4):** higher win rate in test (29%), but only 31 trades.
- **Status on 23 Dec:** neither set met for the 25800 CE (14:00 signal, outside P1 and RSI 45.7) or the 25150 PE (14:45 signal, outside P1, RSI 45.3, volume 0.96x).

## Band-based targets (user proposal), 2 Nov to 23 Dec
- **Script:** strategy/backtest_bb_targets.py. Lower-band bounce targets the middle band. Middle-band bounce or breakout targets the upper band. Compared with +25%.
- **Win rate rises a lot:** middle-band bounce with band targets 25% vs 4% with +25%. Breakout 22%.
- **Expectancy stays negative in the first half (2–10 Dec)** for every band-target version. Average win about +920 against average loss about -320.
- **Tighter stops (10% and 15%) don't fix it.**
- **Regime split, middle-band bounce with band targets:** bull trades lost in the first half (54 trades, 15% win, net -18k) and won in the second (8 trades, net +4.4k). Choppy trades were positive in both halves but only 16 trades. Bear trades had a high win rate but slightly negative expectancy.
- **Conclusion:** no regime or stop setting is stable across both halves yet.

## Red-candle invalidation exit (user rule), 2 Nov to 23 Dec
- **Rule:** band target (middle band for lower-band bounces, upper band for middle-band bounces and breakouts), stop -25%, and exit on the first red 15m HA candle after entry.
- **Exit at the red candle's close:** no better than band targets alone for middle-band entries.
- **Exit at the red candle's open (approximates exiting as the candle forms red):** losses drop sharply. Middle-band bounce goes from -130 to -25 per trade, and both halves are near breakeven (train -32, test -3). Breakout entries go from -150 to -48.
- **Caveat:** the open-price exit is optimistic, since price may still rally after forming red. It is not yet a profitable rule.

## Full exit set: band target + stop choice + red invalidation (2 Nov to 23 Dec)
- **Rule tested:** target = middle band (lower-band bounce) or upper band (middle-band bounce or breakout). Stop = low of the signal candle (SIG), or low of the last red HA candle before the signal (LRED). Exit at the open of the first red HA candle after entry (REDOPEN), which is optimistic.
- **Middle-band bounce:** SIG +89 per trade (train +118, test +7). LRED +93 (train +116, test +29). LRED slightly better on the test half.
- **Breakout:** SIG +17 (train +31, test -26). LRED +15 (train +18, test +5).
- **Lower-band bounce (23 trades):** SIG +389 (train +400, test +359). LRED +419 (train +440, test +359).
- **Stops without the red exit** lose heavily on all entries (SIG and LRED).
- **Caveats:** REDOPEN assumes an exit at the open of the red candle, which is optimistic. The win rate counts band-target versus stop only. Differences between SIG and LRED are small and not significant.

## Red-candle timing with middle-band target (5m path), 2 Nov to 23 Dec
- **Script:** strategy/backtest_red_timing.py. Target = middle band. Red exits count as stops. Red detected on 5m HA candles after entry.
- **Middle-band target is only valid for lower-band bounces.** For middle-band bounces and breakouts the middle band is below the entry, so the target is skipped (only 11–15 trades were eligible).
- **Lower-band bounce, LRED stop:** red at open +460 per trade (train +427, test +531, n=19). Red mid-candle -50 (train -109, test +77). No red exit +87.
- **All HA signals (base), LRED stop:** red at open +84 (train +71, test +111, n=217). Red mid-candle -198. No red exit -92.
- **Conclusion:** exiting at the open of the first red 5m candle works. Waiting until the second red 5m candle is worse than having no red exit at all.
- **Caveats:** no costs, fixed stop with no trailing. Lower-band sample is small.

## Profit-based win rate and trailing stop (5m path, middle-band target, 2 Nov to 23 Dec)
- **Win = profitable trade** (not target hit). Red exits count as trades, scored by their P&L.
- **Best base set:** LRED stop, red exit at 5m open, fixed stop: 47.5% profitable, +84 per trade, n=217 (train +71, test +111).
- **Lower-band bounce, same set:** 58% profitable, +460 per trade, n=19 (train +427, test +531).
- **Trailing to the low of the last closed 5m candle (LAST):** worse in almost every case. Base falls to -30 per trade, and the profitable share drops.
- **Trailing to the low of the candle before last (PREV):** worse than fixed for the base set (+54), and still below fixed for the lower-band set (+255 vs +460).
- **Conclusion:** the early red exit already protects the trade. Trailing on 5m lows gets stopped on noise. Keep the stop fixed at the last-red low.

## Simplification ablation (5m exits, profit-based wins, 2 Nov to 23 Dec)
- **Script:** strategy/backtest_simplify.py. Fixed stop at the last-red 15m low, red exit at the 5m open, band targets (middle for lower-band bounces, upper for middle-band bounces and breakouts).
- **Volume filter:** removing it improves results. With volume: +163 per trade (test -0). Without: +208 (test +212).
- **Time window:** no effect on the results, so it's redundant.
- **Prior two 15m red candles:** removing it improves results, +317 per trade with no HA conditions at all versus +208 with them.
- **Confirmation candle green:** removing it adds more trades (280 vs 153). The stronger result comes from having no HA conditions at all.
- **Best simplified set:** a 15m band event (lower-band bounce, middle-band bounce or breakout) on a green HA signal candle, with the band target, fixed stop at the last-red low, and the early red exit. 304 trades, 60% profitable, +317 per trade (train +322, test +304).
- **Caveat:** entry is at the close of the next 15m candle, not during the signal candle, so the real fill may differ.

## Next analysis (planned)
- Analyse what caused the losing trades, using their entry conditions (band position, RSI slope, volume, 5m context, time of day).
- Suggest changes to entry identification to improve the win rate. Test them across all band strikes and sessions before adopting.

## Open items
- Backtest across 20+ sessions to measure the success ratio (not started).
- Decide on the squeeze definition and add it to the scan.
- Decide on the sideways definition for the stop rule.
- Add a stop buffer rule for trailing.

## Repository and account
- **Personal GitHub account:** mithunvigneswar. The fork is https://github.com/mithunvigneswar/kite-cli.
- **Work branch:** strategy-framework, pushed to the `personal` remote.
- **Upstream:** zerodha/kite-cli stays as `origin`; do not push framework changes there.


## CORRECTION: backtest bugs fixed (supersedes the simplification results above)
- **Bug 1:** signals were de-duplicated by timestamp only, so one strike was picked per 15m bar by JSON order rather than per strike.
- **Bug 2:** the no-overlap check compared the next signal with the previous *signal* time, not its *exit* time. Overlapping trades were counted as separate trades.
- **Fixed in** strategy/backtest_simplify_v2.py (one signal per timestamp and strike; next trade only after the previous exit).
- **Corrected results (2 Nov to 23 Dec, profit-based win, fixed stop at last red 15m low, red exit at 5m open, band targets):**

| Entry | Components | n | Profitable | Expectancy/trade | Train | Test |
|---|---|---|---|---|---|---|
| ANY | PCT (full) | 154 | 42.9% | -186 | -311 | -40 |
| ANY | none | 301 | 42.2% | -187 | -250 | -53 |
| ANY | C only | 285 | 40.4% | -213 | -284 | -54 |
| ANY | P only | 157 | 42.7% | -180 | -304 | -37 |
| ANY | PCVT | 112 | 46.4% | -142 | -252 | +21 |
| LB | PCT | 20 | 65.0% | +351 | +414 | +205 |
| MB | PCT | 138 | 41.3% | -259 | -415 | -88 |
| BRK | PCT | 104 | 45.2% | -230 | -463 | +191 |

- **Conclusion:** the earlier positive expectancy for the simplified set does not hold after fixing the bugs. Before costs, every combined entry type loses money. Only lower-band bounces are positive, and that's 20 trades.
- **Remaining caveat:** when several strikes fire on the same bar, the lowest strike symbol is still taken. That's deterministic but arbitrary.
- **Earlier recommendations are withdrawn:** do not adopt the simplified set. The earlier conclusion that removing the prior-red and confirmation conditions improves results is withdrawn too.
