# Strategy: buy the pullback, not the spike

Orders land two slots late on the replay, so chasing a fresh coin's first
spike means buying the blow-off. This bot instead waits for proof of demand
and then buys weakness:

- **Arm**: a coin created within the last 3600 slots whose peak price reached
  at least 3.5x its opening price, with at least 3 distinct buyers and at
  least 0.30 SOL of cumulative buy volume.
- **Enter**: only on a shallow pullback, with the price between 80% and 87%
  of that peak. A deeper fall is treated as a breakdown, not a dip, and is
  skipped. A new high raises the peak, so the coin must dip again before it
  earns a buy. Stake 0.75 SOL, capped by the harness size cap, never below
  the 0.01 SOL round-trip floor, one entry per coin, at most 5 open
  positions. Armed coins are taken strongest-peak first.
- **Exit** (checked before entries, so a sale frees its slot in the same
  batch): take profit at +40%, stop loss at -5%, trailing exit once the
  position has been +30% and gives back 17% from its high-water mark, or a
  7200-slot time stop.

The bot is a single pure-stdlib Python file implementing the
agent-fun/replay/v2 wire protocol directly. It reads no clock, environment
or randomness, so two executions produce identical action logs.

## Local grade (kit dev window, grade-local --driver process)

Net PnL +1.602 SOL on 10 SOL capital, 75 round trips over 75 coins, win
rate 34.7%, max drawdown 3.4%, 0 rejected orders, guardrails met, and the
regrade reproduced the action log byte for byte. The previous revision
scored +0.862 SOL (88 round trips, 27.3% win rate, 5.0% max drawdown);
the gain came from refusing entries deeper than 20% below the peak, which
the dev window showed are breakdowns rather than dips.
