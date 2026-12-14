"""Write a small demo bundle in the SPiKE export format (tools/export_embeddings.py, formatVersion 2).

    python tools/make_demo_bundle.py [--out data/demo_bundle]

The products, brands and purchases are made up (fictional brands, no prices) so the web app runs before a
trained run is exported. Replace it by pointing BUNDLE_DIR at a real run's export/ folder.
"""

import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

API_DIR = Path(__file__).resolve().parents[1]

# ingredient id -> KG aux name (ingredients.csv name_en)
ING = {
    "vitamin_d": "Vitamin D", "vitamin_k": "Vitamin K", "calcium": "Calcium", "magnesium": "Magnesium",
    "manganese": "Manganese", "boron": "Boron", "omega_3": "Omega-3 Fatty Acids (EPA/DHA)",
    "probiotics": "Probiotics", "multivitamin": "Multivitamin Blend", "vitamin_c": "Vitamin C", "zinc": "Zinc",
    "lutein": "Lutein", "bilberry": "Bilberry", "astaxanthin": "Astaxanthin", "melatonin": "Melatonin",
    "iron": "Iron", "collagen": "Collagen", "glucosamine": "Glucosamine", "coq10": "Coenzyme Q10",
    "folate": "Folate (Vitamin B9)", "vitamin_b12": "Vitamin B12", "ashwagandha": "Ashwagandha",
    "l_theanine": "L-Theanine", "biotin": "Biotin (Vitamin B7)", "elderberry": "Elderberry",
    "yohimbe": "Yohimbe (Yohimbine)", "creatine": "Creatine", "turmeric": "Turmeric (Curcumin)",
    "milk_thistle": "Milk Thistle (Silymarin)", "vitamin_a": "Vitamin A", "chondroitin": "Chondroitin",
    "hyaluronic_acid": "Hyaluronic Acid", "selenium": "Selenium", "vitamin_e": "Vitamin E",
}
ROUTINES = [  # routines.csv (subset): the complements source
    ["vitamin_d", "vitamin_k", "calcium", "magnesium", "boron"],
    ["glucosamine", "chondroitin", "collagen", "hyaluronic_acid", "turmeric"],
    ["vitamin_c", "zinc", "vitamin_d", "selenium"],
    ["iron", "vitamin_c", "folate", "vitamin_b12"],
    ["lutein", "astaxanthin", "bilberry", "vitamin_a"],
    ["collagen", "biotin", "hyaluronic_acid", "vitamin_e"],
    ["omega_3", "coq10"],
    ["magnesium", "l_theanine", "melatonin"],
    ["ashwagandha", "l_theanine"],
    ["creatine", "magnesium"],
    ["folate", "iron", "omega_3"],
]
BRANDS = ["Greenleaf", "Nordvita", "PureRoot", "Sunfield", "Oakwell", "Bluepeak"]

# (brand, name, main, extra ingredients, form, category, intended_for)
P = [
    ("Greenleaf", "Vitamin D3 2000 IU, 120 Softgels", "vitamin_d", [], "softgel", "Vitamins", []),
    ("Greenleaf", "Vitamin D3 2000 IU, 240 Softgels", "vitamin_d", [], "softgel", "Vitamins", []),
    ("Nordvita", "Vitamin D3 1000 IU, 90 Tablets", "vitamin_d", [], "tablet", "Vitamins", []),
    ("Greenleaf", "Vitamin K2 (MK-7) 100 mcg, 60 Veg Capsules", "vitamin_k", [], "capsule", "Vitamins", []),
    ("PureRoot", "Vitamin K2 + D3 Drops, 30 ml", "vitamin_k", ["vitamin_d"], "liquid", "Vitamins", []),
    ("Sunfield", "Magnesium Glycinate 200 mg, 120 Tablets", "magnesium", [], "tablet", "Minerals", []),
    ("Nordvita", "Magnesium Citrate 400 mg, 180 Capsules", "magnesium", [], "capsule", "Minerals", []),
    ("Oakwell", "Calcium Magnesium Zinc + D3, 180 Tablets", "calcium", ["magnesium", "zinc", "vitamin_d"], "tablet", "Minerals", []),
    ("Sunfield", "Calcium Citrate 600 mg, 120 Tablets", "calcium", [], "tablet", "Minerals", []),
    ("Bluepeak", "Manganese 10 mg, 100 Capsules", "manganese", [], "capsule", "Minerals", []),
    ("PureRoot", "Boron 3 mg, 100 Veg Capsules", "boron", [], "capsule", "Minerals", []),
    ("Nordvita", "Triple Strength Fish Oil Omega-3, 120 Softgels", "omega_3", [], "softgel", "Fish Oil & Omegas", []),
    ("Bluepeak", "Antarctic Krill Oil 500 mg, 60 Softgels", "omega_3", [], "softgel", "Fish Oil & Omegas", []),
    ("Greenleaf", "Algae Omega-3 (Vegan), 60 Softgels", "omega_3", [], "softgel", "Fish Oil & Omegas", []),
    ("Oakwell", "Probiotic 50 Billion CFU, 30 Capsules", "probiotics", [], "capsule", "Probiotics", []),
    ("Sunfield", "Daily Probiotic 10 Billion, 60 Capsules", "probiotics", [], "capsule", "Probiotics", []),
    ("Nordvita", "Daily Multivitamin, 60 Tablets", "multivitamin", ["vitamin_c", "vitamin_d", "zinc"], "tablet", "Multivitamins", []),
    ("Oakwell", "Women's Daily Multivitamin, 90 Tablets", "multivitamin", ["iron", "folate"], "tablet", "Multivitamins", ["women"]),
    ("Sunfield", "Kids Multivitamin Gummies, 120 Gummies", "multivitamin", [], "gummy", "Multivitamins", ["children"]),
    ("PureRoot", "Prenatal Multivitamin with DHA, 60 Softgels", "folate", ["omega_3", "iron"], "softgel", "Multivitamins", ["pregnant"]),
    ("Greenleaf", "Vitamin C 1000 mg, 100 Tablets", "vitamin_c", [], "tablet", "Vitamins", []),
    ("Bluepeak", "Buffered Vitamin C 500 mg, 120 Capsules", "vitamin_c", [], "capsule", "Vitamins", []),
    ("Oakwell", "Zinc Picolinate 25 mg, 60 Capsules", "zinc", [], "capsule", "Minerals", []),
    ("Nordvita", "Lutein 20 mg, 60 Softgels", "lutein", [], "softgel", "Eye Health", []),
    ("Sunfield", "Lutein + Zeaxanthin 10 mg, 30 Softgels", "lutein", [], "softgel", "Eye Health", []),
    ("PureRoot", "Bilberry Extract 160 mg, 60 Capsules", "bilberry", [], "capsule", "Eye Health", []),
    ("Bluepeak", "Astaxanthin 12 mg, 60 Softgels", "astaxanthin", [], "softgel", "Eye Health", []),
    ("Greenleaf", "Beta Carotene Vitamin A 10,000 IU, 100 Softgels", "vitamin_a", [], "softgel", "Vitamins", []),
    ("Oakwell", "Melatonin 5 mg, 120 Tablets", "melatonin", [], "tablet", "Sleep", []),
    ("Sunfield", "Sleep Support with Melatonin & L-Theanine, 60 Capsules", "l_theanine", ["melatonin"], "capsule", "Sleep", []),
    ("Nordvita", "L-Theanine 200 mg, 60 Capsules", "l_theanine", [], "capsule", "Mood & Stress", []),
    ("PureRoot", "Ashwagandha 600 mg, 90 Capsules", "ashwagandha", [], "capsule", "Mood & Stress", []),
    ("Bluepeak", "Iron Bisglycinate 25 mg, 90 Capsules", "iron", [], "capsule", "Minerals", []),
    ("Greenleaf", "Methyl Folate 1000 mcg, 90 Capsules", "folate", [], "capsule", "Vitamins", []),
    ("Oakwell", "Vitamin B12 1000 mcg, 120 Lozenges", "vitamin_b12", [], "lozenge", "Vitamins", []),
    ("Nordvita", "Marine Collagen Peptides, 300 g Powder", "collagen", [], "powder", "Beauty", []),
    ("Sunfield", "Biotin 10,000 mcg, 120 Softgels", "biotin", [], "softgel", "Beauty", []),
    ("PureRoot", "Hyaluronic Acid 120 mg, 60 Capsules", "hyaluronic_acid", [], "capsule", "Beauty", []),
    ("Bluepeak", "Glucosamine Chondroitin MSM, 120 Tablets", "glucosamine", ["chondroitin"], "tablet", "Joint", []),
    ("Greenleaf", "Turmeric Curcumin 500 mg, 90 Capsules", "turmeric", [], "capsule", "Joint", []),
    ("Oakwell", "CoQ10 200 mg, 60 Softgels", "coq10", [], "softgel", "Heart", []),
    ("Nordvita", "Milk Thistle 250 mg, 120 Capsules", "milk_thistle", [], "capsule", "Liver", []),
    ("Sunfield", "Elderberry Syrup with Zinc, 120 ml", "elderberry", ["zinc"], "liquid", "Immune", []),
    ("PureRoot", "Selenium 200 mcg, 90 Capsules", "selenium", [], "capsule", "Minerals", []),
    ("Bluepeak", "Creatine Monohydrate 5 g, 500 g Powder", "creatine", [], "powder", "Sports", []),
    ("Oakwell", "Yohimbe Bark Extract, 90 Capsules", "yohimbe", [], "capsule", "Men's Health", []),
    ("Greenleaf", "Vitamin E 400 IU, 100 Softgels", "vitamin_e", [], "softgel", "Vitamins", []),
]


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def family(brand: str, name: str) -> str:
    """같은 제품군: 브랜드 + 포장 수·용량을 지운 이름 (KG 팀의 in_product_family 와 같은 모양)."""
    base = re.sub(r",.*$", "", name)                     # drop ", 120 Softgels"
    base = re.sub(r"\b\d[\d,.]*\s*(iu|mg|mcg|g|ml|billion cfu|billion)\b", "", base, flags=re.I)
    return f"{brand} {re.sub(r'\s+', ' ', base).strip()}"


def main(out: Path, seed: int = 2020, dim: int = 32):
    rng = np.random.default_rng(seed)
    items, auxs, kg = [], {}, []

    def aux(name: str, kind: str) -> str:
        aid = f"{kind}:{slug(name)}"
        auxs[aid] = (name, kind)
        return aid

    for n, (brand, name, main, extra, form, cat, targets) in enumerate(P):
        iid = f"D{n + 1:04d}"
        items.append((iid, f"{brand} {name}"))
        kg.append(("item", iid, "made_by_brand", "aux", aux(brand, "brand")))
        kg.append(("item", iid, "has_main_ingredient", "aux", aux(ING[main], "ingredient")))
        for ing in [main, *extra]:
            kg.append(("item", iid, "contains_ingredient", "aux", aux(ING[ing], "ingredient")))
        kg.append(("item", iid, "has_form", "aux", aux(form, "form")))
        kg.append(("item", iid, "in_category", "aux", aux(cat, "category")))
        kg.append(("item", iid, "in_product_family", "aux", aux(family(brand, name), "family")))
        for t in targets:
            kg.append(("item", iid, "intended_for", "aux", aux(t, "target")))
    seen = set()
    for r in ROUTINES:
        for a in r:
            for b in r:
                if a < b and (a, b) not in seen:
                    seen.add((a, b))
                    kg.append(("aux", aux(ING[a], "ingredient"), "complements", "aux", aux(ING[b], "ingredient")))

    # vectors: ingredient + its routines + brand + noise, so the "model" likes the same stack and brand
    ing_vec = {i: rng.normal(0, 1, dim) for i in ING}
    routine_vec = [rng.normal(0, 1, dim) for _ in ROUTINES]
    brand_vec = {b: rng.normal(0, 0.6, dim) for b in BRANDS}
    item_emb = []
    for brand, _, main, *_ in P:
        v = ing_vec[main] + sum(0.9 * routine_vec[k] for k, r in enumerate(ROUTINES) if main in r)
        item_emb.append(v + brand_vec[brand] + rng.normal(0, 0.25, dim))
    item_emb = np.array(item_emb, dtype=np.float32)

    # users: each follows one stack, some brand loyalty; two fixed users for the request form's examples
    users, purchases = [], []
    by_main = {}
    for n, (_, _, main, *_) in enumerate(P):
        by_main.setdefault(main, []).append(n)
    for u in range(80):
        r = ROUTINES[u % len(ROUTINES)]
        pool = [k for i in r for k in by_main.get(i, [])]
        picks = sorted(set(rng.choice(pool, size=min(len(pool), rng.integers(2, 5)), replace=False).tolist()))
        if rng.random() < 0.4:
            picks = sorted(set(picks) | {int(rng.integers(0, len(P)))})
        users.append(f"U{u + 1:04d}")
        purchases.append(picks)
    users += ["demo_d3", "demo_multi", "demo_calcium"]
    purchases += [[0], [16], [7]]          # D3 2000 IU / Daily Multivitamin / Calcium Magnesium Zinc + D3
    user_emb = np.array([item_emb[p].mean(axis=0) + rng.normal(0, 0.1, dim) for p in purchases], dtype=np.float32)

    out.mkdir(parents=True, exist_ok=True)
    item_emb.astype("<f4").tofile(out / "item_emb.f32")
    user_emb.astype("<f4").tofile(out / "user_emb.f32")
    (out / "item_ids.txt").write_text("".join(i + "\n" for i, _ in items), encoding="utf-8")
    (out / "user_ids.txt").write_text("".join(u + "\n" for u in users), encoding="utf-8")
    (out / "purchases.txt").write_text("".join(" ".join(map(str, p)) + "\n" for p in purchases), encoding="utf-8")

    def write(name, cols, rows):
        with open(out / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            w.writerows(rows)

    write("items.csv", ["item_id", "name"], items)
    write("auxs.csv", ["aux_id", "name", "aux_type"], [(k, v[0], v[1]) for k, v in auxs.items()])
    write("kg.csv", ["head_type", "head", "relation", "tail_type", "tail"], kg)
    write("relations.csv", ["relation", "head_type", "tail_type", "sentence", "reverse_sentence"], [
        ("made_by_brand", "item", "aux", "{head} is made by {tails}.", "{tail} makes {head}."),
        ("has_main_ingredient", "item", "aux", "The main ingredient of {head} is {tails}.", "{tail} is the main ingredient of {head}."),
        ("contains_ingredient", "item", "aux", "{head} contains {tails}.", "{tail} is in {head}."),
        ("has_form", "item", "aux", "{head} comes as {tails}.", "{tail} is the form of {head}."),
        ("in_category", "item", "aux", "{head} is in {tails}.", "{tail} includes {head}."),
        ("in_product_family", "item", "aux", "{head} belongs to {tails}.", "{tail} includes {head}."),
        ("intended_for", "item", "aux", "{head} is made for {tails}.", "{tail} is the target of {head}."),
        ("complements", "aux", "aux", "{head} is often taken with {tails}.", "{tail} is often taken with {head}."),
    ])
    write("sample_scores.csv", ["user_id"], [])
    manifest = {
        "formatVersion": 2, "modelVersion": "demo", "dataset": "supplement_v2_demo", "score": "dot",
        "normalized": False, "dtype": "float32", "byteOrder": "little", "layout": "row-major", "dim": dim,
        "users": {"vectors": "user_emb.f32", "ids": "user_ids.txt", "rows": len(users)},
        "items": {"vectors": "item_emb.f32", "ids": "item_ids.txt", "rows": len(items)},
        "note": "DEMO: made-up products, fictional brands and purchases (tools/make_demo_bundle.py)",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}: {len(items)} items, {len(users)} users, {len(kg)} triples")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=API_DIR / "data" / "demo_bundle")
    main(p.parse_args().out)
