"""Rules for reading drug names, dosage forms and strengths out of text. Used by 02_products.py and 03_link.py."""
import functools
import itertools
import re

# Salt and ester words. "Ingredient ignoring salt" is the ingredient without them (atomoxetine hydrochloride -> atomoxetine).
SALTS = set("""
HYDROCHLORIDE DIHYDROCHLORIDE MONOHYDROCHLORIDE TRIHYDROCHLORIDE HCL SODIUM DISODIUM TRISODIUM MONOSODIUM POTASSIUM
DIPOTASSIUM CALCIUM HEMICALCIUM MAGNESIUM ZINC SULFATE BISULFATE DISULFATE ACETATE DIACETATE PHOSPHATE DIPHOSPHATE
MONOPHOSPHATE MALEATE DIMALEATE FUMARATE HEMIFUMARATE SUCCINATE HEMISUCCINATE TARTRATE BITARTRATE DITARTRATE
HEMITARTRATE MESYLATE DIMESYLATE MESILATE BESYLATE TOSYLATE DITOSYLATE CITRATE DIHYDROGEN HYDROBROMIDE BROMIDE CHLORIDE
IODIDE NITRATE LACTATE GLUCONATE BENZOATE TROMETHAMINE DITROMETHAMINE MONOHYDRATE DIHYDRATE TRIHYDRATE HEMIHYDRATE
HEMIPENTAHYDRATE SESQUIHYDRATE HEPTAHYDRATE HYDRATE ANHYDROUS HYDROUS PAMOATE EMBONATE PROPIONATE DIPROPIONATE VALERATE
FUROATE MEDOXOMIL CILEXETIL MOFETIL PROXETIL AXETIL HYCLATE ESTOLATE STEARATE ETHYLSUCCINATE NAPSYLATE XINAFOATE MALATE
OXALATE EDISYLATE SACCHARATE ASPARTATE BICARBONATE CARBONATE MEGLUMINE ARGININE LYSINE ERBUMINE DECANOATE ENANTHATE
CYPIONATE PALMITATE LAUROXIL PIVALATE BUTYRATE PROBUTATE ACETONIDE HEXACETONIDE ETABONATE DIETHYLAMINE EPOLAMINE OLAMINE
CHOLINE ETHANOLATE METHYLSULFATE ISETHIONATE ESYLATE CAMSYLATE ORTHOTOLUENESULFONATE DISOPROXIL DIPIVOXIL SALICYLATE
MUCATE POLISTIREX RESINATE COMPLEX BASE TANNATE UNDECANOATE TEBUTATE HIPPURATE MANDELATE
""".split())
# If only one of these is left, the salt word was part of the drug's name (dimethyl fumarate).
NOT_A_DRUG = set("""DIMETHYL DIROXIMEL MONOMETHYL FERRIC FERROUS AMMONIUM ALUMINUM BISMUTH METHYL ACETYL PHENYL
LANTHANUM CUPRIC MANGANESE IRON STRONTIUM BARIUM SILVER""".split())
SAME_DRUG = {"DIVALPROEX": "VALPROATE", "VALPROIC ACID": "VALPROATE", "OXYBATES": "OXYBATE",
             "FENOFIBRIC ACID": "FENOFIBRATE", "NICOTINIC ACID": "NIACIN"}
# Words on labels that say nothing about which drug it is.
PLAIN = SALTS | set("""
AND IN WITH OR OF PLASTIC CONTAINER USP FOR INJECTION INJECTABLE KIT ER XR DR EXTENDED DELAYED RELEASE RELEASED TABLET
TABLETS CAPSULE CAPSULES ORAL SOLUTION SUSPENSION CREAM OINTMENT GEL LOTION PRESERVATIVE FREE PHARMACY BULK PACKAGE
DEXTROSE WATER STERILE SINGLE DOSE MULTI VIAL PATCH TOPICAL SPRAY NASAL OPHTHALMIC CONCENTRATE AUTOINJECTOR SYRINGE
PREFILLED PEN GENERIC MICRONIZED LACTATED RINGER RINGERS BACTERIOSTATIC SULFITE ALCOHOL SUGAR ACID ACIDS VITAMIN
TRANSDERMAL SYSTEM VAGINAL RECTAL ACTUATION ONE HUNDRED TWO EQ UNITS DUPLEX ELECTROLYTE NORMAL SALINE LOCK FLUSH
THERMOJECT CARDIAC OUTPUT USE DISTILLED MOLAR DOUBLE PLAIN DEPOT SCORED ALLERGY HIVES RELIEF F18 REDUCED LOW STRENGTH
DISINTEGRATING ORALLY FILM COATED CHEWABLE PEDIATRIC ADULT AMPUL
""".split())
INJECTED = """INJECT INTRAVEN SUBCUT INTRAMUS INTRATHEC IM-IV EPIDURAL PERINEURAL INFILTRATION PARENTERAL INTRAVITREAL
INTRA-ART INTRADERMAL INTRACAVERN SPINAL INTRAVESICAL INTRAPERITONEAL""".split() + ["IV (INF"]
ROUTES = ["ORAL", "OPHTHALMIC", "OTIC", "NASAL", "VAGINAL", "RECTAL", "TRANSDERMAL", "INHALATION", "TOPICAL",
          "SUBLINGUAL", "BUCCAL"]
NUMBER = r"(\d[\d,]*\.?\d*|\.\d+)"
IN_MG = {"MG": 1, "MCG": .001, "UG": .001, "G": 1000, "GM": 1000}


def words(text):
    return [w for w in re.split(r"[^A-Z0-9]+", (text or "").upper()) if w]


def base_ingredient(ingredient):
    """'B SODIUM; A HYDROCHLORIDE' -> 'A; B'."""
    out = set()
    for part in ingredient.split(";"):
        w = re.sub(r"\(.*?\)|,", " ", part.upper()).split()
        kept = " ".join(x for x in w if x not in SALTS)
        if not kept or kept in NOT_A_DRUG:
            kept = " ".join(w)
        if kept:
            out.add(SAME_DRUG.get(kept, kept))
    return "; ".join(sorted(out))


def route_group(route):
    """FDA has renamed many injection routes over the years, so all injections count as one route."""
    route = (route or "").upper()
    if not route or route == "UNKNOWN":
        return "UNKNOWN"
    if any(k in route for k in INJECTED):
        return "INJECTION"
    found = next((k for k in ROUTES if k in route), route)
    return "BUCCAL/SUBLINGUAL" if found in ("BUCCAL", "SUBLINGUAL") else found


def form_kind(form, group, strength=""):
    """Dosage form for the question 'could a pharmacist swap these?'. Injections reduce to a few kinds."""
    f = re.sub(r",? ?(FILM|SUGAR|ENTERIC)? ?COATED|, (LIQUID FILLED|MULTILAYER|GELATIN COATED|LYOPHILIZED)", "",
               (form or "").upper().replace("/ ", "/")).strip(" ,")
    if group != "INJECTION":
        return re.sub(r"^POWDER, FOR ", "FOR ", f)
    if "LIPOSOM" in f or "LIPID" in f:
        return "LIPID"
    if "EXTENDED" in f:
        return "DEPOT"
    if "POWDER" in f or f.startswith("FOR "):
        return "POWDER"
    if any(k in f for k in ("SOLUTION", "EMULSION", "LIQUID", "CONCENTRATE")):
        return "SOLUTION"
    return "POWDER" if "/VIAL" in strength else "SOLUTION" if "ML" in strength else ""


def brand_words(name, ingredient):
    """Words in a product name that are neither the ingredient nor packaging language."""
    ing = words(ingredient)
    near = lambda w: any(w == i or (len(i) >= 5 and i in w and len(w) - len(i) <= 1) for i in ing)
    return {w for w in words(name) if len(w) >= 3 and not w[0].isdigit() and w not in PLAIN and not near(w)}


def is_branded(name, ingredient):
    w = words(name)
    return bool(brand_words(name, ingredient)) or (
        bool(w) and not set(w) & set(words(ingredient)) and w[0] not in PLAIN)      # D.H.E. 45


def similar(a, b):
    """Same drug word, allowing for the short forms on Medicaid files (BUPRENORPH for BUPRENORPHINE)."""
    return (a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))
            or (min(len(a), len(b)) >= 5 and a[:5] == b[:5]))


def number(x):
    return float(x.replace(",", ""))


def short(x):
    return float(f"{x:.4g}")


def clean_strength(s):
    return re.sub(r"\s+", " ", re.sub(r"\*\*.*", "", (s or "").upper())).strip()


def amounts(part):
    """One ingredient's strength as amounts and concentrations: '5MG/10ML (0.5MG/ML)' -> {amount 5, conc 0.5}."""
    out = {("conc", short(number(a) * 10)) for a in re.findall(NUMBER + r"\s*%", part)}      # 1% = 10 mg per mL
    pair = (NUMBER + r"\s*(MG|MCG|UG|GM|G|MEQ|UNITS?|USP UNITS|MMOL|\[?IU\]?|\[?USP'?U\]?)(?: [A-Z ]*?)?\s*/\s*" + NUMBER
            + r"?\s*(ML|L|GM|G|MG|VIAL|ACTUATION|HR|SPRAY|INH|PACKET|1)?\b")
    for a, unit, per, per_unit in re.findall(pair, part):
        x, n = number(a) * IN_MG.get(unit, 1), number(per) if per else 1
        if n == 0:
            continue
        if per_unit in ("ML", "G", "GM", "L"):
            out.add(("conc", short(x / (n * (1000 if per_unit == "L" else 1)))))
        if per_unit not in ("ML", "G", "GM", "L") or (per and n != 1):
            out.add(("amount", short(x)))
    if not out:
        for a, unit in re.findall(NUMBER + r"\s*(MG|MCG|UG|GM|G|MEQ|UNITS?|USP UNITS)?", part):
            out.add(("amount", short(number(a) * IN_MG.get(unit, 1))))
    return out


@functools.lru_cache(None)
def same_strength(a, b):
    """True if two strengths agree for every ingredient, in any order, with 2% room for rounding."""
    if a == b:
        return True
    A, B = ([amounts(p) for p in clean_strength(s).split(";") if p.strip()] for s in (a, b))
    if not A or len(A) != len(B):
        return False

    def agree(x, y):
        pick = lambda z, kind: {v for k, v in z if k == kind}
        near = lambda p, q: any(abs(i - j) <= .02 * max(i, j) for i in p for j in q)
        ax, ay, cx, cy = pick(x, "amount"), pick(y, "amount"), pick(x, "conc"), pick(y, "conc")
        if ax and ay:
            return near(ax, ay) and not (cx and cy and not near(cx, cy))
        return near(cx, cy)
    orders = [B] if len(B) > 3 else itertools.permutations(B)
    return any(all(agree(x, y) for x, y in zip(A, order)) for order in orders)
