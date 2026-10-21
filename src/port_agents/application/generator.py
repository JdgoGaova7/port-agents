"""Seeded instances that look like a week at a mid-size container terminal.

Ship classes and handling loads follow the usual shape of the berth-allocation literature (feeders, Panamax,
post-Panamax; e.g. Meisel and Bierwirth, 2009): longer ships move more boxes and take more cranes. Arrivals are
uniform over the horizon, so congestion grows with the number of vessels.
"""
import random

from port_agents.domain.berth import Instance, Vessel

# class: (length range in m incl. safety gap, crane-hours range, max cranes, share of calls)
CLASSES = {
    "feeder": ((140, 200), (8, 20), 2, 0.45),
    "panamax": ((230, 300), (18, 40), 4, 0.35),
    "post-panamax": ((320, 400), (30, 60), 5, 0.20),
}
NAMES = ["Aurora", "Baru", "Caribe", "Dorado", "Esmeralda", "Faro", "Galeon", "Humboldt", "Iguana", "Jaguar",
         "Kogui", "Lucero", "Magdalena", "Nevado", "Orinoco", "Pacifico", "Quindio", "Rosario", "Sinu", "Tayrona",
         "Uraba", "Vaupes", "Wayuu", "Yurumangui", "Zenu"]


def generate(n: int, seed: int, quay_length: int = 800, cranes: int = 8, horizon: int = 72) -> Instance:
    rng = random.Random(seed)
    kinds = list(CLASSES)
    vessels = []
    for i in range(n):
        kind = rng.choices(kinds, weights=[CLASSES[k][3] for k in kinds])[0]
        (lo, hi), (wlo, whi), max_cranes, _ = CLASSES[kind]
        vessels.append(Vessel(id=f"V{i + 1:02d}", name=f"{NAMES[i % len(NAMES)]} ({kind})",
                              arrival=rng.randrange(0, horizon), length=rng.randrange(lo, hi + 1, 10),
                              work=rng.randint(wlo, whi), max_cranes=max_cranes, weight=rng.choice([1, 1, 2, 3])))
    vessels.sort(key=lambda v: (v.arrival, v.id))
    return Instance(name=f"n{n}-s{seed}", quay_length=quay_length, cranes=cranes, vessels=tuple(vessels))
