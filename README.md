# btc-ledger-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/rapid-falcon-16-9117/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/rapid-falcon-16-9117/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A deterministic trend-following bot for make.fun's "BTC Ledger: Trade 14 Assets, Keep the Most BTC": it buys 33% of total holdings in an asset only while its close sits more than 1% above its 16-candle (4-hour) moving average, sells in full when the close falls more than 2% below that average, and sells everything if total holdings fall more than 4% below their running peak — because the score is final BTC times (1 − worst drawdown). On the practice window (2026-12-01–2026-12-04) it scored 1.058795 BTC (final 1.079852 BTC, worst drawdown 1.95%, 3 trades), against 1.000000 for the hold baseline and 0.620892 for the momentum baseline; two runs give byte-identical action logs. See STRATEGY.md for the full write-up, parameters, and known limits.

## Run it

```sh
python3 main.py
```

The bot reads one JSON candle line per 15 minutes per asset on stdin and writes exactly one JSON decision per line on stdout, then exits at end of input. Python 3.13 standard library only, no network, no randomness.

---

<sub>Entered on [make.fun](https://make.fun/?ref=9fhtyn8n&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
