"""Step 2. One row per FDA product with its market: ingredient with salt | dosage form | route | equivalence group.

The Orange Book is used first. Drugs@FDA fills in products the Orange Book no longer lists.
The Orange Book splits some markets into groups (AB1, AB2) when two brands are not interchangeable.
"""
import re
from collections import defaultdict

from database import connect, save
from names import base_ingredient, clean_strength, form_kind, is_branded, route_group, same_strength

con = connect()
products = []
for r in con.execute("""
        with status as (select ApplNo, ProductNo, min(MarketingStatusID) as status from fda_status group by all)
        select coalesce(o.Appl_No, f.ApplNo)::int, coalesce(o.Product_No, f.ProductNo), a.ApplType,
            coalesce(o.Ingredient, f.ActiveIngredient), coalesce(o."DF;Route", f.Form), coalesce(o.Strength, f.Strength),
            coalesce(o.Trade_Name, f.DrugName), f.DrugName, o.TE_Code,
            coalesce(o.Type, case s.status when '1' then 'RX' when '2' then 'OTC' when '3' then 'DISCN' else 'TENTATIVE' end),
            o.Appl_No is not null
        from fda_products f full join orange_book o on o.Appl_No = f.ApplNo and o.Product_No = f.ProductNo
        left join fda_applications a on a.ApplNo = coalesce(o.Appl_No, f.ApplNo)
        left join status s on s.ApplNo = f.ApplNo and s.ProductNo = f.ProductNo
        order by 1, 2""").fetchall():
    application, product, kind, ingredient, form_route, strength, name, other_name, code, status, in_orange_book = r
    if not ingredient or status == "TENTATIVE":
        continue
    ingredient = "; ".join(re.sub(r"\s+", " ", x).strip() for x in ingredient.upper().split(";"))
    form_route = re.sub(r"\s+", " ", re.sub(r"\*\*.*", "", form_route.upper())).strip()
    form, _, route = (x.strip() for x in form_route.partition(";"))
    route = route or ("ORAL" if form.startswith(("TABLET", "CAPSULE")) else "UNKNOWN")
    products.append(dict(
        application=application, product=product, type=kind or "UNKNOWN", ingredient=ingredient,
        base_ingredient=base_ingredient(ingredient), form=form, route=route, route_group=route_group(route),
        strength=clean_strength(strength), name=(name or "").upper().strip(), other_name=(other_name or "").upper().strip(),
        code=code or "", status=status, in_orange_book=in_orange_book, branded=is_branded(name, ingredient)))

# Brands that left the Orange Book lost their code there, but Medicaid's file remembers it (A1 means AB1).
old_code = defaultdict(set)
for application, code in con.execute("select distinct application, te_code from mdrp where regexp_matches(te_code, '^A[1-9]$')").fetchall():
    old_code[application].add("AB" + code[1])

same_kind = defaultdict(list)
for p in products:
    same_kind[p["ingredient"], p["form"], p["route"]].append(p)
for group in same_kind.values():
    numbered = {c for p in group for c in p["code"].split(",") if re.search(r"\d", c)}
    own = defaultdict(set)
    for p in group:
        # a product with two codes (AB1,AB2) takes the first
        p["equivalence_group"] = next((c for c in p["code"].split(",") if c in numbered), "")
        if p["equivalence_group"]:
            own[p["application"]].add(p["equivalence_group"])
    if not numbered:
        continue
    for p in group:
        if not p["equivalence_group"]:
            for known in (own[p["application"]], old_code[p["application"]] & numbered):
                if len(known) == 1:
                    p["equivalence_group"] = min(known)
                    break
            else:
                if p["code"] and p["code"][0] != "B":
                    p["equivalence_group"] = "AB"
                elif p["type"] != "ANDA":
                    p["equivalence_group"] = f"NDA{p['application']}"        # a brand without a code is its own market
    for p in group:
        if not p["equivalence_group"]:                                       # a generic without a code follows its strength
            fits = {q["equivalence_group"] for q in group if q["equivalence_group"][:3] not in ("", "NDA")
                    and same_strength(p["strength"], q["strength"])}
            p["equivalence_group"] = min(fits) if len(fits) == 1 else "UNKNOWN"

for p in products:
    p["market_id"] = "|".join(x for x in (p["ingredient"], p["form"], p["route"], p["equivalence_group"]) if x)
    p["form_kind"] = form_kind(p["form"], p["route_group"], p["strength"])
save(con, "products", products)

# Which strengths in a market are the same, although written differently (1% = 10MG/ML)?
strengths = defaultdict(set)
for p in products:
    strengths[p["market_id"]].add(p["strength"])
save(con, "same_strength", [dict(market_id=m, strength=a, other=b) for m, s in strengths.items() for a in s for b in s if same_strength(a, b)])
print(len(products), "products in", len(strengths), "markets")
