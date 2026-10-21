"""Operator requests with their correct constraints, to measure the LLM as an interface.

Generated from templates over real instances, half in English and half in Spanish (Colombian terminals such as
Cartagena or Buenaventura plan in Spanish), referring to ships by name the way people do, and sometimes asking for two
things at once.
"""
import random

from port_agents.domain.berth import Instance

DELAY = {
    "en": ["{name} is running {h} hours late.", "Heads up: {name} will arrive {h} h behind schedule."],
    "es": ["El {name} viene con {h} horas de retraso.", "Nos avisan que el {name} llega {h} horas tarde."],
}
NOT_BEFORE = {
    "en": ["Don't berth {name} before hour {t}.", "{name} can't start until hour {t}, customs hold."],
    "es": ["El {name} no puede atracar antes de la hora {t}.", "Que el {name} no empiece antes de la hora {t}."],
}
KEEP = {
    "en": ["Leave {name} exactly where it is.", "Whatever you do, don't touch {name}'s berth."],
    "es": ["No muevan al {name}, ya está confirmado con la naviera.", "Mantengan el plan del {name} como está."],
}
ZONE = {
    "en": ["{name} must berth between metre {lo} and {hi}, near its yard block.",
           "Put {name} with its stern somewhere from {lo} m to {hi} m."],
    "es": ["El {name} tiene que quedar entre el metro {lo} y el {hi}.",
           "Ubiquen al {name} con la popa entre {lo} y {hi} metros."],
}
CRANES = {
    "en": ["One of the cranes on {name} is down; it can only get {c}.", "{name} gets at most {c} cranes this call."],
    "es": ["Se dañó una grúa: el {name} solo puede trabajar con {c}.", "Máximo {c} grúas para el {name}."],
}


def short(name: str) -> str:
    return name.split(" (", maxsplit=1)[0]


def one(rng: random.Random, inst: Instance, used: set[str], lang: str) -> tuple[str, dict]:
    v = rng.choice([x for x in inst.vessels if x.id not in used])
    used.add(v.id)
    kind = rng.choice(["delay", "not_before", "keep", "zone", "cranes"])
    name = short(v.name)
    if kind == "delay":
        h = rng.randint(2, 12)
        truth = {"delays": [{"vessel": v.id, "earliest_hour": v.arrival + h}]}
        return rng.choice(DELAY[lang]).format(name=name, h=h), truth
    if kind == "not_before":
        t = v.arrival + rng.randint(3, 20)
        return rng.choice(NOT_BEFORE[lang]).format(name=name, t=t), {"delays": [{"vessel": v.id, "earliest_hour": t}]}
    if kind == "keep":
        return rng.choice(KEEP[lang]).format(name=name), {"keep": [v.id]}
    if kind == "zone":
        lo = rng.randrange(0, inst.quay_length - v.length - 100, 10)
        hi = lo + rng.randrange(50, 150, 10)
        return rng.choice(ZONE[lang]).format(name=name, lo=lo, hi=hi), {
            "positions": [{"vessel": v.id, "min_metre": lo, "max_metre": hi}]}
    c = rng.randint(1, max(1, v.max_cranes - 1))
    return rng.choice(CRANES[lang]).format(name=name, c=c), {"max_cranes": [{"vessel": v.id, "cranes": c}]}


def generate_requests(inst: Instance, n: int, seed: int) -> list[tuple[str, dict, str]]:
    """(request, correct constraints, language)"""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        used: set[str] = set()
        lang = "en" if i % 2 == 0 else "es"
        parts = [one(rng, inst, used, lang) for _ in range(rng.choice([1, 1, 2]))]
        truth = {"delays": [], "keep": [], "positions": [], "max_cranes": []}
        for _, t in parts:
            for k, v in t.items():
                truth[k] += v
        out.append((" ".join(text for text, _ in parts), truth, lang))
    return out


def same(parsed: dict, truth: dict) -> bool:
    """Exact match, order-insensitive."""
    def key(x):
        return repr(sorted(x.items())) if isinstance(x, dict) else repr(x)

    def norm(d):
        return {k: sorted(map(key, d.get(k, []))) for k in ("delays", "keep", "positions", "max_cranes")}
    return norm(parsed) == norm(truth)
