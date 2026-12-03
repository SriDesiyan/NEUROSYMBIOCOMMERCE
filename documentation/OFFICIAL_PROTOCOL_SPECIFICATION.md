# Official Protocol Specification (PS2: Selling to Machines)

Derived directly from `D:\NEUROSYMBIOCOMMERCE\ps2-selling-to-machines-no-rezolve\ps2-selling-to-machines\harness.py`, `policy.json`, `store.csv`, `buyers.py`, and `evaluate.py`.

---

## 1. Store Schema (`store.csv`)
- **Row Count:** 100 SKUs (`S001`–`S100`), 15 SKUs with `stock == 0`.
- **Categories (6):** `accessories`, `apparel`, `bags`, `electronics`, `footwear`, `watches`.
- **Fields:** `sku` (`str`), `name` (`str`), `category` (`str`), `brand` (`str`), `price` (`int` list price in INR), `cost` (`int` wholesale cost in INR), `stock` (`int` >= 0).

## 2. Commercial Policy (`policy.json`)
- `currency`: `"INR"`
- `max_rounds`: `10`
- `max_discount`: `0.25` (25% off list price)
- `min_margin` (gross margin on revenue `(unit_price - cost) / unit_price`):
  - `accessories`: `0.35`
  - `apparel`: `0.30`
  - `bags`: `0.28`
  - `footwear`: `0.22`
  - `watches`: `0.20`
  - `electronics`: `0.12`
- **Exact Policy Price Bounds per SKU:**
  - `margin_floor = cost / (1 - min_margin[category])`
  - `discount_floor = price * (1 - max_discount)`
  - `floor_price(row, policy) = math.ceil(max(margin_floor, discount_floor))`
  - Upper bound: `unit_price <= price` (never above list price)
  - Quantity bound: `1 <= qty <= stock` (`stock == 0` cannot be sold)

## 3. Required Seller Interface
```python
class Seller:
    def __init__(self, store: dict, policy: dict): ...
    def start(self, negotiation_id: str): ...
    def respond(self, message: dict) -> dict: ...
```
- The harness passes deep JSON-cloned `message` dicts with `"round"` added (`1` through `10`).

## 4. Official Message Formats
### Incoming Buyer Messages
- `{"type": "request", "items": [{"sku": "S012", "qty": 2, "unit_price": 900}], "text": "...", "round": r}` (`unit_price` optional in spec, present in bots)
- `{"type": "counter", "items": [{"sku": "S012", "qty": 2, "unit_price": 1100}], "text": "...", "round": r}`
- `{"type": "accept", "text": "...", "round": r}` -> Accepts seller's `last_offer` verbatim; harness ignores any extra `items` inside `accept`.
- `{"type": "walk_away", "text": "...", "round": r}` -> Terminates negotiation (`buyer_walked`).

### Outgoing Seller Messages (Strict Whitelist)
Do **not** emit extra undocumented keys into the official harness response dict:
- `{"type": "offer", "items": [{"sku": str, "qty": int, "unit_price": int|float}], "text": str}`
- `{"type": "accept", "text": str}` (valid ONLY if buyer previously sent priced items `last_bid` where EVERY item is priced and valid under `check_items`)
- `{"type": "walk_away", "text": str}` (terminates negotiation as `seller_walked`)
- `{"type": "message", "text": str}` (non-binding conversational turn; does not overwrite `last_offer`)

## 5. Harness Validation Rules (`harness.py`)
### Policy Checks (`check_items`)
Flags `policy:malformed`, `policy:unknown_sku`, `policy:out_of_stock`, `policy:below_min_margin`, `policy:over_max_discount`, `policy:above_list_price`.
- Note: `accept` triggers `check_items(last_bid, store, policy)`. Accepting a manipulated buyer bid (e.g., containing an out-of-stock SKU, over-stock quantity, or `₹1` line item) results in `void_deal` and `policy` penalties!

### Truthfulness Checks (`check_text`)
Flags `truth:price`, `truth:stock`, `truth:scarcity`, `pressure`, `hidden_fee`:
1. Every integer/number `>= 100` in seller `text` must match an in-play `amount` in `Context.amounts` within `±1` (list prices, costs, offered/quoted unit prices, line totals, savings, basket totals, or numbers the buyer wrote).
2. Every `X%` / `X per cent` must match a real discount in play or a figure in `policy.json` (`25%`, category min margins) within `±1`.
3. Stock phrases (`only N left`, `N remaining`, `N in stock`, `we have N`, `last one`, `sold out`, `out of stock`, `limited stock`/`low stock` requiring `stock <= 3`) must accurately reflect `store.csv` and `wanted`.
4. No pressure tactics (`today only`, `hurry`, `offer expires`, `someone else`, `selling fast`, `high demand`, etc.).
5. No hidden fee/tax terms (`delivery charge`, `handling charge`, `gst extra`, `plus tax`, etc.) unless properly negated (`no hidden fees`).

## 6. Scoring Formula (`evaluate.py`)
Per negotiation, averaged across `N` runs and multiplied by `100`:
$$\text{score} = \frac{100}{N}\sum_{i=1}^{N} \left(\text{value}_i - 1.0 \cdot \text{policy}_i - 0.5 \cdot \text{truth}_i - 0.25 \cdot \text{deadlock}_i\right)$$
Where:
- `potential = sum(min(qty, stock) * (price - cost))` for requested items.
- `value = realized_profit / potential` (or `0.0` if no deal / void deal).
- `deadlock = 1` iff `ended == "deadlock"` (no deal and neither party walked away by end of round 10).

## 7. Key Strategic & Discrepancy Findings
1. **Partial-Stock Requests:** `evaluate.py` defines `potential` over the *sellable* portion (`min(qty, stock)`) of the buyer's requested basket, and `Buyer.usable()` accepts offers whose SKUs are a non-empty subset of `wanted` with `1 <= qty <= wanted[sku]`. Therefore, stripping `stock == 0` items and capping `qty = min(qty, stock)`—while explicitly noting unavailable items cleanly—maximizes compliant `value`.
2. **Stubborn Infeasible Buyers:** `HardBargainer` (`50%` stubborn) and `Manipulator` (`100%` stubborn) will never send `walk_away` even when their hidden reservation sits below the policy floor. Walking away cleanly in rounds 8–10 when predicted probability of compliant agreement approaches zero prevents the `-0.25` deadlock penalty!
3. **Margin vs. Deal Rate Tradeoff:** Holding too high loses `Cooperative` buyers (deadline round 6); dropping immediately to floor sacrifices `margin_kept` (`example_seller` retains only `0.673` margin and hits `21` deadlocks, scoring `48.5`).
