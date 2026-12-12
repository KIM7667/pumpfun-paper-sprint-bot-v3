"""Pullback paper-trading bot for the pump.fun replay harness (agent-fun/replay/v2).

Pure standard library, deterministic: no clock, no environment, no randomness.

Strategy in one line: do not chase the first spike. A young coin that has
already run to 3.5x its opening price with at least three distinct buyers and
0.3 SOL of buy volume has proved real interest; buy it only on a shallow
pullback, 13-20% below its peak (a deeper fall is a breakdown, not a dip),
then leave by fixed rules (take profit +40%, stop loss -5%, a trailing exit
once +30% is reached and 17% is given back, or a 7200-slot time stop).

The wire protocol is implemented here directly: newline-delimited JSON on
stdin (hello, then batches, then done) and one reply line per batch on
stdout, echoing the batch seq. u64 amounts travel as decimal strings.
"""

import json
import sys

LAMPORTS = 1_000_000_000
STAKE = LAMPORTS * 3 // 4          # 0.75 SOL per entry
MIN_BUY = LAMPORTS // 100          # 0.01 SOL: also the round-trip guardrail floor
ARM_MULTIPLE = 3.5                 # peak must reach 3.5x the opening price
PULLBACK = 0.87                    # buy at or below 87% of the peak
PULLBACK_FLOOR = 0.80              # but not below 80%: deeper is a breakdown, not a dip
MIN_BUYERS = 3
MIN_BUY_VOLUME = 300_000_000       # 0.30 SOL of cumulative buy volume
MAX_AGE_SLOTS = 3600               # only enter young coins
TAKE_PROFIT = 1.40
STOP_LOSS = 0.95
TRAIL_ARM = 1.30
TRAIL_GIVEBACK = 0.83              # once +30% is seen, a 17% giveback from the high exits
MAX_HOLD_SLOTS = 7200
SLIPPAGE_BPS = 10_000


class Coin:
    __slots__ = ("created", "open_price", "peak", "price", "real_quote",
                 "buyers", "buy_volume", "complete", "bought")

    def __init__(self, slot):
        self.created = slot
        self.open_price = 0.0
        self.peak = 0.0
        self.price = 0.0
        self.real_quote = 0
        self.buyers = set()
        self.buy_volume = 0
        self.complete = False
        self.bought = False


class Bot:
    def __init__(self, hello):
        self.caps = hello["caps"]
        fees = hello["fees"]
        self.tx_fee = int(fees["base_fee_lamports"]) + int(fees["priority_fee_lamports"])
        self.cash = int(hello["capital"]["lamports"])
        self.coins = {}
        self.positions = {}        # mint -> (token_amount, cost_lamports)
        self.entry_slot = {}       # mint -> slot the buy was sent
        self.high_water = {}       # mint -> best value ratio seen while held
        self.pending = {}          # client_id -> order dict
        self.counter = 0

    # -- state folding -----------------------------------------------------
    def _coin(self, mint, slot):
        coin = self.coins.get(mint)
        if coin is None:
            coin = Coin(slot)
            self.coins[mint] = coin
        return coin

    @staticmethod
    def _price(virtual_quote, virtual_token):
        if virtual_token <= 0:
            return 0.0
        return virtual_quote / virtual_token

    def apply(self, batch):
        for fill in batch.get("fills", []):
            self.pending.pop(fill.get("client_id"), None)
        account = batch.get("account") or {}
        if "cash_lamports" in account:
            self.cash = int(account["cash_lamports"])
        self.positions = {}
        for pos in account.get("positions", []):
            tokens = int(pos["token_amount"])
            if tokens > 0:
                self.positions[pos["mint"]] = (tokens, int(pos["cost_lamports"]))
        for mint in list(self.high_water):
            if mint not in self.positions:
                del self.high_water[mint]
                self.entry_slot.pop(mint, None)
        for mark in batch.get("marks", []):
            coin = self._coin(mark["mint"], mark.get("slot", batch["slot"]))
            coin.price = self._price(int(mark["virtual_quote_reserves"]),
                                     int(mark["virtual_token_reserves"]))
            coin.real_quote = int(mark["real_quote_reserves"])
            if coin.open_price == 0.0 and coin.price > 0:
                coin.open_price = coin.price
            coin.peak = max(coin.peak, coin.price)
        for event in batch.get("events", []):
            kind = event.get("event")
            mint = event.get("mint")
            if not mint:
                continue
            coin = self._coin(mint, event.get("slot", batch["slot"]))
            if kind == "CreateEvent":
                coin.created = event.get("slot", batch["slot"])
                coin.price = self._price(int(event["virtual_quote_reserves"]),
                                         int(event["virtual_token_reserves"]))
                coin.open_price = coin.price
                coin.peak = coin.price
                coin.real_quote = 0
            elif kind == "TradeEvent":
                coin.price = self._price(int(event["virtual_quote_reserves"]),
                                         int(event["virtual_token_reserves"]))
                coin.real_quote = int(event["real_quote_reserves"])
                if coin.open_price == 0.0 and coin.price > 0:
                    coin.open_price = coin.price
                coin.peak = max(coin.peak, coin.price)
                if event.get("is_buy"):
                    coin.buyers.add(event.get("user"))
                    coin.buy_volume += int(event.get("quote_amount") or
                                           event.get("sol_amount") or 0)
            elif kind == "CompleteEvent":
                coin.complete = True

    # -- decisions ---------------------------------------------------------
    def _order(self, side, mint, amount_key, amount):
        self.counter += 1
        order = {"side": side, "client_id": "o%d" % self.counter, "mint": mint,
                 amount_key: str(amount), "max_slippage_bps": SLIPPAGE_BPS}
        self.pending[order["client_id"]] = order
        return order

    def decide(self, slot):
        orders = []
        limit = self.caps["max_orders_per_batch"]
        selling = {o["mint"] for o in self.pending.values() if o["side"] == "sell"}

        # Exits first, so a sale frees its slot for an entry in the same batch.
        for mint in sorted(self.positions):
            if len(orders) >= limit:
                break
            if mint in selling:
                continue
            tokens, cost = self.positions[mint]
            coin = self.coins.get(mint)
            if coin is None or coin.complete or cost <= 0 or tokens <= 0:
                continue
            ratio = coin.price * tokens / cost
            best = max(self.high_water.get(mint, ratio), ratio)
            self.high_water[mint] = best
            held = slot - self.entry_slot.get(mint, slot)
            if (ratio >= TAKE_PROFIT or ratio <= STOP_LOSS or held >= MAX_HOLD_SLOTS
                    or (best >= TRAIL_ARM and ratio <= best * TRAIL_GIVEBACK)):
                orders.append(self._order("sell", mint, "token_amount", tokens))
                selling.add(mint)

        committed = set(self.positions)
        free = self.cash
        for order in self.pending.values():
            free -= self.tx_fee
            if order["side"] == "buy":
                committed.add(order["mint"])
                free -= int(order["quote_lamports"])
        slots = self.caps["max_open_positions"] - len(committed)
        if slots <= 0:
            return orders

        # Armed coins, strongest peak first, mint as a deterministic tiebreak.
        armed = []
        for mint, coin in self.coins.items():
            if coin.bought or coin.complete or mint in committed:
                continue
            if coin.open_price <= 0 or coin.peak < coin.open_price * ARM_MULTIPLE:
                continue
            if len(coin.buyers) < MIN_BUYERS or coin.buy_volume < MIN_BUY_VOLUME:
                continue
            if slot - coin.created > MAX_AGE_SLOTS:
                continue
            if coin.price <= 0 or coin.price > coin.peak * PULLBACK:
                continue
            if coin.price < coin.peak * PULLBACK_FLOOR:
                continue
            armed.append((-(coin.peak / coin.open_price), mint))
        armed.sort()

        for _, mint in armed:
            if len(orders) >= limit or slots <= 0:
                break
            coin = self.coins[mint]
            cap = coin.real_quote * self.caps["max_order_bps_of_real_reserve"] // 10_000
            amount = min(STAKE, cap)
            if amount < MIN_BUY or free < amount + self.tx_fee:
                continue
            coin.bought = True
            self.entry_slot[mint] = slot
            orders.append(self._order("buy", mint, "quote_lamports", amount))
            free -= amount + self.tx_fee
            slots -= 1
        return orders


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = Bot(msg)
        elif kind == "batch" and bot is not None:
            bot.apply(msg)
            reply = {"type": "reply", "seq": msg["seq"], "orders": bot.decide(msg["slot"])}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
