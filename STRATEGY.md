# STRATEGY.md — btc-ledger-bot

## What the bot does

A deterministic trend follower. For each asset (ETH, SOL, RAY, quoted in BTC)
it keeps the last closes and their 16-candle (4-hour) moving average, and it
tracks its own book — BTC balance, quantities held, and orders waiting to
fill — by mirroring the replay rules exactly (a buy or sell fills at the
open of the asset's next candle; a buy spends floor(E × pct / 100) of total
holdings E and is refused when the spend tops the BTC balance less pending
buys; a sell of 100% closes the whole position).

- **Enter.** When the bot holds none of an asset and its close is more than
  1% above its 16-candle moving average, it buys **33% of total holdings**.
  One signal never takes the whole book: all three assets can be held at
  once, but a single asset can only ever take a third of the book at entry.
- **Exit.** When a holding's close falls more than 2% below its 16-candle
  moving average, it sells **100%** of that position.
- **Portfolio guard.** Total holdings are tracked against their running
  peak; if they fall more than **4%** below the peak, the bot sells every
  position in full, and buys nothing new for the next 32 steps (8 hours).
  The score is final BTC × (1 − worst drawdown), so a deep drawdown costs
  more than the upside that caused it.
- **What it does not do.** No shorting (the harness has none), no leverage,
  no averaging down, no trading on high/low/volume (volume is always 0;
  high/low are informational only). No float, no randomness, no network, no
  clock: every comparison is exact integer arithmetic on the pBTC strings,
  so two runs decide alike.

## Parameters

| Parameter | Value | Meaning |
|---|---|---|
| `FAST_N` | 16 candles | moving-average window (4 hours) |
| `ENTER_BP` | 100 bp | buy only while close > SMA × 1.01 |
| `EXIT_BP` | 200 bp | sell in full when close < SMA × 0.98 |
| `BUY_PCT` | 33% | each entry buys 33% of total holdings |
| `GUARD_BP` | 400 bp | sell all when holdings fall 4% below peak |
| `GUARD_COOLDOWN` | 32 steps | no new buys for 8 h after a guard sale |

## Practice-window result (2026-12-01T00:15Z–2026-12-04T00:00Z, 288 steps)

Graded with the kit's own `grade-local` (process driver) and cross-checked
against an exact local re-implementation of the harness engine; both agree
to the pBTC. Two runs give byte-identical action logs.

| Entry | Final BTC | Worst drawdown | Score (final × (1 − DD)) | Trades |
|---|---|---|---|---|
| **btc-ledger-bot** | **1.079852** | **1.95%** | **1.058795** | 3 |
| hold baseline | 1.000000 | 0.00% | 1.000000 | 0 |
| momentum baseline | 0.787967 | 21.20% | 0.620892 | 440 |
| buy-and-hold ETH alone | 1.0886 | 1.81% | 1.0689 | 1 |
| buy-and-hold all three (33% each) | 1.0831 | 2.45% | 1.0565 | 3 |

The bot's three practice trades were all buys (RAY at step 44, ETH and SOL
at step 231); it never had to sell, and the 4% guard never fired — the
practice window was a broad uptrend for all three assets, so the guard and
the exit rule are protective rules for the final window, not rules the
practice data exercised. Split-half checks (first 144 steps: score 0.9929;
second 144: 1.0552) show the same parameter neighbourhood stays near or
above 0.99 in a choppy half and above 1.05 in a trending half, where an
all-in (100%-per-trade) variant fell to 0.889 in the second half — that is
why the sizing is 33%, not 100%.

## Known limits

- **One practice window, one regime.** All tuning used a single 3-day window
  in which every asset rose 7–10% against BTC. If the final window trends
  down, the bot should stay mostly in BTC and score near 1.0; if it chops
  sideways, entries may whipsaw and each round trip costs 0.6% in fees.
- **Late entries.** The 16-candle average needs 4 hours of history, so the
  bot cannot trade the first 4 hours of the final window, and it enters a
  trend only after it is already 1% above its average.
- **Exit lag.** The 2%-below-average exit can let a fast drop run several
  percent before it fires, and fills happen at the next candle's open, so a
  gap down is not fully avoidable. The 4% portfolio guard is the backstop.
- **No re-entry timing.** After a normal (non-guard) exit, the bot may
  re-enter on the next uptrend signal, including a false one; only guard
  sales carry a cooldown.
- **Concentration by timing.** Entries are per-asset and independent, so if
  all three signal on the same step the book ends up ~99% invested; the
  33% cap is per entry, not a portfolio cap.
