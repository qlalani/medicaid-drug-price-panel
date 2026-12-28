"""Step 3. Link every NDC9 to one FDA application and product, and say what it is:
brand, anda, authorized_generic, other_nda (an NDA sold under a generic name), unlinked, or excluded.
Excluded products are biologics, vitamins and over-the-counter products. excluded_as says which.

Medicaid's file has some wrong application numbers, so the drug name must fit the application too.
"""
import functools
import re
from collections import Counter, defaultdict

from database import connect, save
from names import (IN_MG, NUMBER, PLAIN, base_ingredient, brand_words, form_kind, number, route_group, same_strength, short,
                   similar, words)

con = connect()


def rows(sql):
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


# ---- What each source says about an NDC9
fda = defaultdict(list)
for p in rows("select * from products order by application, product"):
    fda[p["application"]].append(p)

medicaid = {r["ndc9"]: r for r in rows("""
    with n as (select ndc9, list(name order by q desc, name) as names from (select ndc9, name, max(q) as q from mdrp group by all) group by 1),
    a as (select ndc9, list(application order by q desc, application) as applications from
        (select ndc9, application, max(q) as q from mdrp where application is not null group by all) group by 1)
    select ndc9, any_value(names) as names, coalesce(any_value(applications), []) as applications,
        max_by(cod_status, (q, ndc11)) filter (cod_status > 0) as cod_status, max_by(otc, (q, ndc11)) as otc, max(q) as last_quarter,
        list(distinct unit) as units, list(distinct 'AB' || te_code[2]) filter (regexp_matches(te_code, '^A[0-9]$')) as codes
    from mdrp left join n using (ndc9) left join a using (ndc9) group by 1""")}
latest_file = max(r["last_quarter"] for r in medicaid.values())

directory = {}
for r in rows("""
        select to_ndc9(PRODUCTNDC) as ndc9,
            coalesce(upper(PROPRIETARYNAME), '') as name, coalesce(upper(NONPROPRIETARYNAME), '') as generic_name,
            coalesce(upper(DOSAGEFORMNAME), '') as form, coalesce(upper(ROUTENAME), '') as route,
            coalesce(MARKETINGCATEGORYNAME, '') as category, PRODUCTTYPENAME like '%OTC%' as otc, upper(SUBSTANCENAME) as substance,
            try_cast(regexp_extract(APPLICATIONNUMBER, '^(?:NDA|ANDA|BLA|BN).*?([0-9]+)$', 1) as int) as application,
            coalesce(ACTIVE_NUMERATOR_STRENGTH, '') as amounts, coalesce(upper(ACTIVE_INGRED_UNIT), '') as amount_units
        from ndc_directory"""):
    r["strength"] = "; ".join(f"{a.strip()} {u.strip()}".replace("[IU]", "UNITS").replace("[USP'U]", "UNITS")
                              for a, u in zip(r["amounts"].split(";"), r["amount_units"].split(";")) if a.strip())
    directory[r["ndc9"]] = r

sales_names = {r["ndc9"]: r["names"] for r in rows("""
    select ndc9, list(name order by q desc, name) as names from sales_names group by 1""")}

# ---- Words that identify each application
NOT_ONLY_BRANDS = {"ODT", "HCT", "HFA", "TTS", "MICRO", "EMOLLIENT", "PENNKINETIC", "LIPOSOMAL", "SOLUTAB", "CARTRIDGE", "FORTE", "PLUS"}
ingredient_words, drug_words, brands = {}, {}, {}
for a, ps in fda.items():
    text = [w for p in ps for t in (p["name"], p["other_name"], p["ingredient"]) for w in words(t)]
    ingredient_words[a] = {w for p in ps for w in words(p["ingredient"])}
    drug_words[a] = {w for w in text if len(w) >= 3 and w not in PLAIN} or ingredient_words[a]
    b = {w for p in ps for t in (p["name"], p["other_name"]) for w in brand_words(t, p["ingredient"])}
    b = b or {w for p in ps if p["branded"] for w in words(p["name"])}
    brands[a] = b - NOT_ONLY_BRANDS or b

# ---- Guess the ingredient from a name, for NDCs without an application
by_first_word, by_brand, by_start = defaultdict(set), defaultdict(set), defaultdict(set)
squeeze = lambda text: re.sub(r"[^A-Z0-9]", "", text)[:10]                  # sales records cut names at 10 letters
for ps in fda.values():
    for p in ps:
        need = frozenset(words(p["base_ingredient"]))
        by_first_word[min(words(p["base_ingredient"].split("; ")[0]))].add((p["base_ingredient"], need))
        for w in brand_words(p["name"], p["ingredient"]):
            if len(w) >= 5:
                by_brand[w].add(p["base_ingredient"])
        for text, kind in ((p["name"], "brand name" if p["branded"] else "ingredient name"), (p["ingredient"], "ingredient name")):
            for n in range(6, len(squeeze(text)) + 1):
                by_start[squeeze(text)[:n]].add((p["base_ingredient"], kind))


@functools.lru_cache(None)
def guess(name):
    """(base ingredient, whether the name is an ingredient name or a brand name)"""
    w = set(words(name))
    brand = {i for k in w for i in by_brand.get(k, ())}
    if brand:
        return min(brand, key=lambda i: (i.count(";"), i)), "brand name"     # Atacand before Atacand HCT
    whole = [(len(need), i) for k in w for i, need in by_first_word.get(k, ()) if need <= w]
    if whole:
        return max(whole)[1], "ingredient name"
    hits = by_start.get(squeeze(name), ())
    if len({i for i, _ in hits}) == 1:
        return min(hits)[0], "ingredient name" if any(k == "ingredient name" for _, k in hits) else "brand name"
    return "", ""


# ---- Step by step for one NDC9
def name_fits(application, names):
    found = {w for n in names for w in words(n) if len(w) >= 3}
    return any(similar(w, d) for w in found - PLAIN or found for d in drug_words[application])


def choose_application(ndc9, names, in_medicaid, in_directory):
    """Returns (application, problem)."""
    listed = [a for a in in_medicaid["applications"] if a in fda] if in_medicaid else []
    other = in_directory["application"] if in_directory and in_directory["application"] in fda else None
    if not listed:
        listed = [other] if other else []
    fits = [a for a in listed if name_fits(a, names)]
    if other in fits:
        return other, ""
    if len(listed) == 1 and not fits:
        a = listed[0]
        if a == other:
            return a, ""
        if other and name_fits(other, names):
            return other, ""
        guesses = {guess(n)[0] for n in in_medicaid["names"]} - {""}
        if guesses and not guesses & {p["base_ingredient"] for p in fda[a]}:
            return None, "application number belongs to another drug"
        return a, ""
    if len(fits) == 1 or len({frozenset(p["market_id"] for p in choose_products(a, ndc9, in_medicaid, in_directory)) for a in fits}) == 1:
        return fits[0], ""                                                   # the most recent one
    return None, "several application numbers fit" if fits else "no application number at FDA" if not listed else "no application number fits the name"


@functools.lru_cache(None)
def label_numbers(strength):
    """Every number in a strength with the other ways a label could write it: 0.025MG = 25 (mcg), 1GM = 1000 (mg)."""
    out = {}
    for x, unit in re.findall(NUMBER + r"\s*(?:(MG|MCG|UG|GM|G)\b)?", strength):
        v = number(x)
        mg = v * IN_MG[unit] if unit else None
        out[short(mg) if unit else x] = {short(v)} | ({short(mg), short(mg * 1000)} if unit else set())
    return list(out.values())


def best_by_numbers(products, found):
    """Products with a number from the name in every ingredient, then those with most of their numbers in the name."""
    scores = []
    for p in products:
        parts = [label_numbers(s) for s in p["strength"].split(";") if re.search(r"\d", s)]
        if parts and all(any(n & found for n in part) for part in parts):
            ns = {frozenset(n) for part in parts for n in part}
            hits = sum(bool(n & found) for n in ns)
            scores.append(((hits, hits / len(ns)), p))
    top = max((s for s, _ in scores), default=None)
    return [p for s, p in scores if s == top]


def choose_products(application, ndc9, in_medicaid, in_directory):
    """The FDA products (strengths and forms) of this application that fit the NDC9."""
    left = fda[application]

    def keep(test):
        nonlocal left
        left = [p for p in left if test(p)] or left

    units = set(in_medicaid["units"]) if in_medicaid else set()
    names = in_medicaid["names"] if in_medicaid else []
    solid = ("TABLET", "CAPSULE")
    if units == {"TAB"} or units == {"CAP"}:
        keep(lambda p: p["form"].startswith("TABLET" if units == {"TAB"} else "CAPSULE"))
    elif units and units <= {"ML", "GM"}:
        keep(lambda p: not p["form"].startswith(solid))
    # one application can hold two brand names (Tazorac and Avage)
    seen = {w for n in names + ([in_directory["name"]] if in_directory else []) for w in words(n)}
    keep(lambda p: brand_words(p["name"], p["ingredient"]) and brand_words(p["name"], p["ingredient"]) <= seen)
    if in_directory and in_directory["strength"] and len(left) > 1:
        same = [p for p in left if same_strength(p["strength"], in_directory["strength"])]
        if same:
            left = same
            first = lambda f: (f.split(",")[0], "EXTENDED" in f)
            keep(lambda p: first(p["form"]) == first(in_directory["form"]))
            if len(left) == 1:
                return left
    if in_medicaid and in_medicaid["last_quarter"] == latest_file:           # still sold, so not a discontinued strength
        keep(lambda p: p["status"] != "DISCN")
    if len(left) == 1:
        return left
    # last, numbers in the product name. Sales records cut names at 10 letters, so a last digit there may be incomplete.
    for name in names + [n for n in sales_names.get(ndc9, []) if len(n) < 10 or not n[-1].isdigit()]:
        for pattern in (NUMBER + r"\s*(?=MG|MCG|UG|GM|G\b|%|MEQ|UNIT|IU|/)", NUMBER):
            found = {short(number(x)) for x in re.findall(pattern, name)}
            best = best_by_numbers(left, found) if found else []
            if best:
                return best
    return left


def carries(names, targets, ignore=frozenset()):
    return any(similar(w, t) if not ignore else w not in ignore and (w == t or (min(len(w), len(t)) >= 5 and (w.startswith(t) or t.startswith(w))))
               for n in names for w in words(n) if len(w) >= 3 or ignore for t in targets)


def classify(application, ndc9, in_medicaid, in_directory):
    """Is this NDA product sold under its brand name?"""
    plain = ingredient_words[application] - PLAIN
    names = in_medicaid["names"] if in_medicaid else []
    directory_ag = bool(in_directory) and in_directory["category"] == "NDA AUTHORIZED GENERIC"
    verdict = "other name"
    for source in ([in_directory["name"]] if in_directory and in_directory["name"] else [], names[:1], names, sales_names.get(ndc9, [])[:1]):
        if carries(source, brands[application], plain or {""}):
            verdict = "brand"
            break
        if carries(source, plain):
            verdict = "generic name"
            break
    if directory_ag or (in_medicaid and in_medicaid["cod_status"] == 4 and verdict != "brand"):
        return "authorized_generic"
    if not any(p["branded"] for p in fda[application]):
        return "other_nda"
    return {"brand": "brand", "generic name": "authorized_generic", "other name": "other_nda"}[verdict]


out, chosen = [], []
for ndc9 in sorted(set(medicaid) | {r["ndc9"] for r in rows("select distinct ndc9 from rx")}):
    m, d, sold_as = medicaid.get(ndc9), directory.get(ndc9), sales_names.get(ndc9, [])[:1]
    if m and d and not any(similar(a, b) for a in words(d["name"] + " " + d["generic_name"]) if a not in PLAIN and len(a) >= 3
                           for n in m["names"] for b in words(n) if len(b) >= 3):
        d = None                                                             # the code was reused for another drug
    names = (m["names"] if m else [d["name"], d["generic_name"]] if d else []) + sold_as
    cod = m["cod_status"] if m else None
    application, problem = choose_application(ndc9, names, m, d)
    row = dict(ndc9=ndc9, class_="unlinked", application=application, market_id="", base_ingredient="", route_group="", form="",
               form_kind="", units=sorted(m["units"]) if m else [], name=names[0] if names else "", matched_on="", cod_status=cod, excluded_as="")
    if application:
        ps = choose_products(application, ndc9, m, d)
        if m and m["codes"]:
            ps = [p for p in ps if p["equivalence_group"] in m["codes"]] or ps
        ps = [p for p in ps if p["in_orange_book"]] or ps
        if len({p["strength"] for p in ps}) == 1:
            ps = [p for p in ps if p["status"] != "DISCN"] or ps
        shared = lambda key: ps[0][key] if len({p[key] for p in ps}) == 1 else ""
        row.update(market_id=shared("market_id"), base_ingredient=shared("base_ingredient") or fda[application][0]["base_ingredient"],
                   route_group=shared("route_group") or fda[application][0]["route_group"])
        chosen += [dict(ndc9=ndc9, application=application, product=p["product"]) for p in ps]
        type_ = ps[0]["type"]
        if type_ == "BLA" or cod == 2 or (m["otc"] if m else d["otc"]) or all(p["status"] == "OTC" for p in ps):
            row["class_"] = "excluded"
            row["excluded_as"] = "biologic" if type_ == "BLA" or cod == 2 else "over the counter"
        else:
            row["class_"] = "anda" if type_ == "ANDA" else classify(application, ndc9, m, d)
    else:
        if d and d["substance"]:
            row["base_ingredient"] = base_ingredient(d["substance"][:3000])
            row["matched_on"] = "brand name" if guess(d["name"])[1] == "brand name" and brand_words(d["name"], d["substance"]) else "ingredient name"
        else:
            row["base_ingredient"], row["matched_on"] = next((guess(n) for n in names if guess(n)[0]), ("", ""))
        row["route_group"] = route_group(d["route"]) if d else "ORAL" if m and set(m["units"]) <= {"TAB", "CAP"} else "UNKNOWN"
        row["form"] = d["form"] if d else ""
        row["form_kind"] = form_kind(row["form"], row["route_group"])
        if cod in (2, 7, 8, 9, 10) or (m["otc"] if m else bool(d and d["otc"])) or (d and d["category"] == "BLA"):
            row["class_"] = "excluded"
            row["excluded_as"] = ("biologic" if cod == 2 or (d and d["category"] == "BLA") else "vitamin" if cod in (7, 8)
                                  else "over the counter")
    out.append(row)

# A brand can change its name (Brintellix became Trintellix): same company, same application, coded as an NDA.
home = {(r["application"], r["ndc9"][:5]) for r in out if r["class_"] == "brand"}
for r in out:
    if r["class_"] == "other_nda" and r["cod_status"] == 3 and (r["application"], r["ndc9"][:5]) in home:
        r["class_"] = "brand"
save(con, "link", out)
save(con, "link_products", chosen)
print(Counter(r["class_"] for r in out))
