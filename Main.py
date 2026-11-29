import math
import time

SPREAD = 0.005  # 0.5% bank spread applied to reverse rates

# Direct quoted rates: (from, to) -> rate
BASE_RATES = {
    ("USD", "BDT"): 122.00,
    ("USD", "EUR"): 0.92,
    ("USD", "GBP"): 0.79,
    ("USD", "INR"): 83.50,
    ("USD", "JPY"): 150.00,
    ("EUR", "GBP"): 0.86,
    ("EUR", "BDT"): 132.00,
    ("INR", "BDT"): 1.45,
}


# ----------------------------------------------------------------------
# Graph building
# ----------------------------------------------------------------------
def build_rates(base):
    """Return a dictionary containing exchange rates in both directions."""
    rates = {}

    for (u, v), rate in base.items():
        rates[(u, v)] = rate
        rates[(v, u)] = (1.0 / rate) * (1.0 - SPREAD)

    return rates


def build_edges(rates):
    """Build graph edges with weight = -log(exchange rate)."""
    nodes = sorted({currency for pair in rates for currency in pair})
    edges = [
        (u, v, -math.log(rate))
        for (u, v), rate in rates.items()
    ]
    return nodes, edges


# ----------------------------------------------------------------------
# Algorithm 1: Bellman-Ford (best conversion path)
# ----------------------------------------------------------------------
def bellman_ford(nodes, edges, source):
    """
    Find the shortest paths in -log space.
    Returns (dist, prev, has_negative_cycle).
    """
    dist = {node: math.inf for node in nodes}
    prev = {node: None for node in nodes}
    dist[source] = 0.0

    for _ in range(len(nodes) - 1):
        changed = False

        for u, v, weight in edges:
            if dist[u] + weight < dist[v] - 1e-12:
                dist[v] = dist[u] + weight
                prev[v] = u
                changed = True

        if not changed:
            break

    # A further relaxation means a negative cycle exists.
    negative_cycle = any(
        dist[u] + weight < dist[v] - 1e-12
        for u, v, weight in edges
    )

    return dist, prev, negative_cycle


def get_path(prev, source, target):
    """Reconstruct the conversion path."""
    path = []
    seen = set()
    current = target

    while current is not None and current not in seen:
        seen.add(current)
        path.append(current)
        current = prev[current]

    path.reverse()

    return path if path and path[0] == source else []


# ----------------------------------------------------------------------
# Algorithm 2: Arbitrage detection
# ----------------------------------------------------------------------
def find_arbitrage(nodes, edges):
    """Return a list of currencies forming an arbitrage cycle, or None."""
    # Virtual source connected to every currency with weight zero.
    dist = {node: 0.0 for node in nodes}
    prev = {node: None for node in nodes}
    last = None

    for _ in range(len(nodes)):
        last = None

        for u, v, weight in edges:
            if dist[u] + weight < dist[v] - 1e-12:
                dist[v] = dist[u] + weight
                prev[v] = u
                last = v

        if last is None:
            return None

    # Move back V times to ensure that we are inside the cycle.
    x = last

    for _ in range(len(nodes)):
        x = prev[x]

    cycle = [x]
    current = prev[x]

    while current != x:
        cycle.append(current)
        current = prev[current]

    cycle.append(x)
    cycle.reverse()

    return cycle


# ----------------------------------------------------------------------
# Converter logic
# ----------------------------------------------------------------------
def convert(amount, src, dst, rates, nodes, edges):
    if src == dst:
        print(
            f"\n  Same currency: {amount:,.2f} {src} "
            f"= {amount:,.2f} {dst}"
        )
        return

    start = time.perf_counter()
    dist, prev, negative_cycle = bellman_ford(nodes, edges, src)
    elapsed = (time.perf_counter() - start) * 1000

    if negative_cycle:
        # Best path is undefined if an arbitrage cycle exists.
        cycle = find_arbitrage(nodes, edges)

        print("\n  [!] Rate table is inconsistent: arbitrage cycle found.")

        if cycle:
            print(f"      Cycle: {' -> '.join(cycle)}")

        direct = rates.get((src, dst))

        if direct is not None:
            print(
                f"  Using the direct rate instead: "
                f"1 {src} = {direct:.6f} {dst}"
            )
            print(
                f"  Result: {amount:,.2f} {src} "
                f"= {amount * direct:,.2f} {dst}"
            )
        else:
            print(
                "  No direct rate available. Fix the rates "
                "with option 3 and try again."
            )

        return

    if dist[dst] == math.inf:
        print("  No conversion path found.")
        return

    best_rate = math.exp(-dist[dst])
    path = get_path(prev, src, dst)

    print(f"\n  Best path     : {' -> '.join(path)}")
    print(f"  Effective rate: 1 {src} = {best_rate:.6f} {dst}")
    print(
        f"  Result        : {amount:,.2f} {src} "
        f"= {amount * best_rate:,.2f} {dst}"
    )

    direct = rates.get((src, dst))

    if direct is not None:
        print(
            f"  Direct rate   : 1 {src} = {direct:.6f} {dst}"
            f"  ({amount * direct:,.2f} {dst})"
        )

        if best_rate > direct + 1e-9:
            gain = (best_rate / direct - 1) * 100
            print(
                f"  >> Indirect path is {gain:.2f}% "
                "better than the direct rate!"
            )

    print(
        f"  Bellman-Ford time: {elapsed:.4f} ms "
        f"(V={len(nodes)}, E={len(edges)})"
    )


def show_rates(rates):
    print("\n  Direct exchange rates:")

    for (u, v), rate in sorted(rates.items()):
        print(f"    1 {u} = {rate:.6f} {v}")


def ask_currency(prompt, nodes):
    while True:
        currency = input(prompt).strip().upper()

        if currency in nodes:
            return currency

        print(f"  Unknown currency. Available: {', '.join(nodes)}")


def ask_amount():
    while True:
        try:
            amount = float(input("  Amount: "))

            if not math.isfinite(amount) or amount < 0:
                raise ValueError

            return amount

        except ValueError:
            print("  Please enter a valid non-negative number.")


def ask_rate():
    while True:
        try:
            rate = float(input("  New rate: "))

            if not math.isfinite(rate) or rate <= 0:
                raise ValueError

            return rate

        except ValueError:
            print("  Rate must be a positive number.")


# ----------------------------------------------------------------------
# Main menu
# ----------------------------------------------------------------------
def main():
    base = dict(BASE_RATES)
    rates = build_rates(base)
    nodes, edges = build_edges(rates)

    while True:
        print("\n=========== SMART CURRENCY CONVERTER ===========")
        print(" 1. Convert currency (best path)")
        print(" 2. Show all rates")
        print(" 3. Update a rate")
        print(" 4. Exit")

        choice = input(" Choose: ").strip()

        if choice == "1":
            print(f"  Currencies: {', '.join(nodes)}")

            src = ask_currency("  From: ", nodes)
            dst = ask_currency("  To  : ", nodes)
            amount = ask_amount()

            convert(amount, src, dst, rates, nodes, edges)

        elif choice == "2":
            show_rates(rates)

        elif choice == "3":
            u = ask_currency("  From: ", nodes)
            v = ask_currency("  To  : ", nodes)
            new_rate = ask_rate()

            base[(u, v)] = new_rate
            base.pop((v, u), None)  # Avoid duplicate/conflicting pairs.

            rates = build_rates(base)
            nodes, edges = build_edges(rates)

            print("  Rate updated.")

        elif choice == "4":
            print("  Goodbye!")
            break

        else:
            print("  Invalid choice.")


if __name__ == "__main__":
    main()
