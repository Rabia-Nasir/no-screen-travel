"""No Screens: a travel MCP server (sample data, no real bookings or payments)."""
import json, os
from datetime import date
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("no-screens-travel")
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trip.json")

# id: (kind, city, name, price in rupees, rating, note)
# flight price is per person one way; hotel is per room per night (2 people)
CATALOG = {
    "F1": ("flight", "Goa", "Mumbai-Goa 07:00", 3200, 4.0, "early, cheapest"),
    "F2": ("flight", "Goa", "Mumbai-Goa 11:30", 4500, 4.4, "comfortable timing"),
    "F3": ("flight", "Mumbai", "Goa-Mumbai 18:00", 3500, 4.1, "full last day"),
    "F4": ("flight", "Mumbai", "Goa-Mumbai 09:00", 2900, 3.9, "cheap, early"),
    "H1": ("hotel", "Goa", "Palm Hostel", 1500, 3.8, "budget, near beach"),
    "H2": ("hotel", "Goa", "Sea View Stay", 3200, 4.5, "beach, breakfast"),
    "A1": ("activity", "Goa", "Scuba diving", 2500, 4.6, "adventure"),
    "A2": ("activity", "Goa", "Old Goa heritage walk", 600, 4.4, "culture"),
}
CANCEL_FEE = {"flight": 20, "hotel": 10, "activity": 0}  # percent

def load():
    if not os.path.exists(DB):
        raise ValueError("No trip yet. Call create_trip first.")
    with open(DB) as f:
        return json.load(f)

def save(t):
    with open(DB, "w") as f:
        json.dump(t, f, indent=2)

def spent(t):
    return sum(e["amount"] for e in t["ledger"])

def price(t, item_id, start, end):
    if item_id not in CATALOG:
        raise ValueError("Unknown item id. Search first.")
    kind, _, _, unit, _, _ = CATALOG[item_id]
    d = date.fromisoformat(start)
    first, last = date.fromisoformat(t["start"]), date.fromisoformat(t["end"])
    if not first <= d <= last:
        raise ValueError("Date is outside the trip.")
    if kind != "hotel":
        return unit * t["people"]
    if not end or not d < date.fromisoformat(end) <= last:
        raise ValueError("Hotel needs a check-out date after check-in, within the trip.")
    return unit * ((t["people"] + 1) // 2) * (date.fromisoformat(end) - d).days

@mcp.tool()
def create_trip(travellers: list[str], budget: int, start: str, end: str, preferences: str = "", reset: bool = False) -> dict:
    """Start a Mumbai-Goa trip. Dates are YYYY-MM-DD. reset=True erases an existing trip."""
    if os.path.exists(DB) and not reset:
        raise ValueError("A trip exists. Ask the user before using reset=True.")
    if not travellers or budget <= 0 or date.fromisoformat(end) <= date.fromisoformat(start):
        raise ValueError("Need travellers, a positive budget and end after start.")
    t = dict(travellers=travellers, people=len(travellers), budget=budget, start=start,
             end=end, preferences=preferences, bookings={}, ledger=[], next=1)
    save(t)
    return t

@mcp.tool()
def search(kind: str, city: str = "Goa") -> list[dict]:
    """Options for kind = flight, hotel or activity. Flights use the destination city.
    Compare price, rating and note with the trip preferences and explain your pick."""
    rows = [dict(id=i, name=n, unit_price=p, rating=r, note=note)
            for i, (k, c, n, p, r, note) in CATALOG.items() if k == kind and c.lower() == city.lower()]
    return sorted(rows, key=lambda x: x["unit_price"])

@mcp.tool()
def book(item_id: str, start: str, end: str = "", confirm: bool = False) -> dict:
    """Book an item. First call with confirm=False, tell the user the cost, then confirm=True."""
    t = load()
    cost = price(t, item_id, start, end)
    left = t["budget"] - spent(t) - cost
    if left < 0:
        raise ValueError(f"Over budget by Rs {-left}. Nothing was booked.")
    if any(b["item"] == item_id and b["start"] == start for b in t["bookings"].values()):
        raise ValueError("Already booked for that date.")
    if not confirm:
        return {"preview": CATALOG[item_id][2], "cost": cost, "remaining_after": left}
    bid = f"B{t['next']}"
    t["next"] += 1
    t["bookings"][bid] = dict(item=item_id, start=start, end=end, paid=cost)
    t["ledger"].append(dict(booking=bid, type="charge", amount=cost))
    save(t)
    return {"booked": bid, "cost": cost, "remaining": left}

@mcp.tool()
def change(booking_id: str, new_item_id: str = "", start: str = "", end: str = "", confirm: bool = False) -> dict:
    """Move or swap a booking (cancellation fee applies). Preview first, then confirm=True."""
    t = load()
    old = t["bookings"].get(booking_id)
    if not old:
        raise ValueError("No such active booking.")
    item = new_item_id or old["item"]
    start, end = start or old["start"], end or old["end"]
    if (item, start, end) == (old["item"], old["start"], old["end"]):
        raise ValueError("Nothing to change.")
    kind = CATALOG[old["item"]][0]
    if item in CATALOG and CATALOG[item][0] != kind:
        raise ValueError("Swap only within the same kind.")
    cost = price(t, item, start, end)
    fee = old["paid"] * CANCEL_FEE[kind] // 100
    refund = old["paid"] - fee
    left = t["budget"] - spent(t) + refund - cost
    if left < 0:
        raise ValueError(f"Over budget by Rs {-left}. Old booking is unchanged.")
    result = dict(refund=refund, fee=fee, new_cost=cost, remaining=left)
    if confirm:
        t["ledger"] += [dict(booking=booking_id, type="refund", amount=-refund),
                        dict(booking=booking_id, type="charge", amount=cost)]
        t["bookings"][booking_id] = dict(item=item, start=start, end=end, paid=cost)
        save(t)
    return {"changed" if confirm else "preview": booking_id, **result}

@mcp.tool()
def cancel(booking_id: str, confirm: bool = False) -> dict:
    """Cancel a booking. Preview the refund first, then confirm=True."""
    t = load()
    b = t["bookings"].get(booking_id)
    if not b:
        raise ValueError("No such active booking.")
    fee = b["paid"] * CANCEL_FEE[CATALOG[b["item"]][0]] // 100
    if confirm:
        t["ledger"].append(dict(booking=booking_id, type="refund", amount=-(b["paid"] - fee)))
        del t["bookings"][booking_id]
        save(t)
    return dict(cancelled=confirm, refund=b["paid"] - fee, fee=fee)

@mcp.tool()
def summary() -> dict:
    """Itinerary, budget reconciliation and cost split."""
    t = load()
    total, n = spent(t), t["people"]
    plan = sorted((dict(booking=k, name=CATALOG[b["item"]][2], **b) for k, b in t["bookings"].items()),
                  key=lambda x: x["start"])
    split = {p: total // n + (1 if i < total % n else 0) for i, p in enumerate(t["travellers"])}
    return dict(preferences=t["preferences"], itinerary=plan, budget=t["budget"], spent=total,
                remaining=t["budget"] - total, split=split, ledger=t["ledger"])

if __name__ == "__main__":
    mcp.run()
