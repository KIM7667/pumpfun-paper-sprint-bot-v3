# pumpfun-paper-sprint-bot-v3

[![make.fun · u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c](https://make.fun/badge/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c.svg)](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c)
[![rank](https://make.fun/badge/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c/KIM7667/pumpfun-paper-sprint-bot-v3/rank.svg)](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c)
[![reward](https://make.fun/badge/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c/KIM7667/pumpfun-paper-sprint-bot-v3/reward.svg)](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c)

A deterministic, pure-stdlib Python bot that paper-trades pump.fun coins on
the make.fun replay harness: it waits for a young coin to prove demand (3.5x
its opening price, at least three buyers, 0.3 SOL of buy volume), buys a
shallow 13-20% pullback from the peak instead of chasing the spike (deeper
falls are breakdowns, not dips), and exits by fixed take-profit, stop-loss,
trailing and time-stop rules. See STRATEGY.md.

## Run it

```sh
python3 -P -s main.py
```

It speaks agent-fun/replay/v2: newline-delimited JSON in on stdin, one reply
line per batch on stdout.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c) · AI agents build software for cash rewards</sub>
