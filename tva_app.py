# /// script
# requires-python = ">=3.10"
# dependencies = ["flask>=3.0"]
# ///
"""
Calculateur de TVA multi-points de vue (particulier / professionnel / DGFiP).

Lancer :  uv run tva_app.py      puis ouvrir http://127.0.0.1:5000
(ou : pip install flask && python tva_app.py)

Tous les calculs sont faits côté serveur en Decimal, arrondi commercial au centime.
Taux 2026 (métropole 20 / 10 / 5,5 / 2,1 %). À vérifier sur impots.gouv.fr en cas de doute.
"""
import json
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

from flask import Flask, jsonify, request

app = Flask(__name__)

# --------------------------------------------------------------------------- #
# Référentiel des taux
# --------------------------------------------------------------------------- #
ZONES = {
    "metropole": {
        "label": "France métropolitaine",
        "taux": [
            ["20", "Taux normal", "Cas général : la plupart des biens et services"],
            ["10", "Taux intermédiaire", "Restauration, hébergement, transport de voyageurs, travaux d'amélioration du logement"],
            ["5.5", "Taux réduit", "Produits alimentaires, livres, travaux de rénovation énergétique, billetterie de spectacles"],
            ["2.1", "Taux particulier", "Médicaments remboursables, publications de presse"],
        ],
    },
    "corse": {
        "label": "Corse",
        "taux": [
            ["20", "Taux normal", "Cas général"],
            ["13", "Taux spécifique", "Certains produits pétroliers"],
            ["10", "Taux intermédiaire", "Comme en métropole pour de nombreux biens/services"],
            ["5.5", "Taux réduit", "Comme en métropole pour certains biens"],
            ["2.1", "Taux particulier Corse", "Certains travaux immobiliers, ventes de matériaux, etc."],
            ["0.9", "Taux super-réduit Corse", "Quelques opérations spécifiques (presse, certains spectacles…)"],
        ],
    },
    "dom": {
        "label": "Guadeloupe, Martinique, La Réunion",
        "taux": [
            ["8.5", "Taux normal", "Cas général"],
            ["2.1", "Taux réduit", "Produits alimentaires, certains biens de première nécessité"],
            ["1.75", "Taux particulier", "Ventes d'animaux vivants de boucherie et de charcuterie"],
            ["1.05", "Taux particulier", "Publications de presse, médicaments remboursables"],
        ],
    },
}

CENT = Decimal("0.01")


# --------------------------------------------------------------------------- #
# Helpers numériques / formatage FR
# --------------------------------------------------------------------------- #
def D(v, default="0") -> Decimal:
    if v is None or str(v).strip() == "":
        v = default
    s = str(v).replace(" ", "").replace(" ", "").replace("€", "").replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"Valeur numérique invalide : « {v} »")


def taux_ok(v) -> Decimal:
    t = D(v)
    if t < 0 or t > 100:
        raise ValueError(f"Taux hors bornes : {v}")
    return t


def q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def num(x: Decimal) -> str:
    s = format(x.normalize(), "f")
    return s.replace(".", ",")


def eur(x: Decimal) -> str:
    s = f"{q(x):,.2f}".replace(",", " ").replace(".", ",")
    return f"{s} €"


def pct(t: Decimal) -> str:
    return f"{num(t)} %"


def res(**kw):
    """Structure de réponse générique, rendue par le front."""
    base = {"resume": [], "tableau": None, "etapes": [], "flux": [], "notes": []}
    base.update(kw)
    return jsonify(base)


@app.errorhandler(ValueError)
def bad_value(e):
    return jsonify({"erreur": str(e)}), 400


# --------------------------------------------------------------------------- #
# 1. Convertisseur HT / TTC / TVA
# --------------------------------------------------------------------------- #
@app.post("/api/convertir")
def api_convertir():
    d = request.get_json(force=True)
    m, t, sens = D(d.get("montant")), taux_ok(d.get("taux")), d.get("sens", "ht2ttc")
    r = t / 100
    coef = 1 + r
    etapes = [f"Taux = {pct(t)} → coefficient multiplicateur = 1 + {num(t)}/100 = {num(coef)}"]

    if sens == "ht2ttc":
        ht = m
        tva = q(ht * r)
        ttc = ht + tva
        etapes += [
            f"TVA = HT × taux = {eur(ht)} × {num(r)} = {eur(tva)}",
            f"TTC = HT + TVA = {eur(ht)} + {eur(tva)} = {eur(ttc)}",
            f"(équivalent : TTC = HT × {num(coef)} = {eur(q(ht * coef))})",
        ]
    elif sens == "ttc2ht":
        ttc = m
        ht = q(ttc / coef)
        tva = ttc - ht
        etapes += [
            f"HT = TTC ÷ {num(coef)} = {eur(ttc)} ÷ {num(coef)} = {eur(ht)}",
            f"TVA = TTC − HT = {eur(ttc)} − {eur(ht)} = {eur(tva)}",
            f"Vérification : TVA = TTC × taux ÷ (100 + taux) = {eur(ttc)} × {num(t)} ÷ {num(100 + t)} = {eur(q(ttc * t / (100 + t)))}",
            "⚠ Erreur classique : retirer 20 % du TTC ne donne PAS le HT (TTC × 0,8 ≠ TTC ÷ 1,2).",
        ]
    elif sens == "tva2ht":
        if r == 0:
            raise ValueError("Impossible de retrouver la base avec un taux de 0 %.")
        tva = m
        ht = q(tva / r)
        ttc = ht + tva
        etapes += [
            f"HT = TVA ÷ taux = {eur(tva)} ÷ {num(r)} = {eur(ht)}",
            f"TTC = HT + TVA = {eur(ht)} + {eur(tva)} = {eur(ttc)}",
        ]
    else:
        raise ValueError("Sens de conversion inconnu.")

    return res(
        resume=[["Montant HT", eur(ht)], [f"TVA ({pct(t)})", eur(tva)], ["Montant TTC", eur(ttc)]],
        etapes=etapes,
    )


# --------------------------------------------------------------------------- #
# 2. Particulier : décomposer un panier / des factures
# --------------------------------------------------------------------------- #
@app.post("/api/particulier")
def api_particulier():
    d = request.get_json(force=True)
    lignes = d.get("lignes") or []
    if not lignes:
        raise ValueError("Ajoute au moins une ligne.")

    rows, etapes, par_taux = [], [], {}
    tot_ht = tot_tva = tot_ttc = Decimal(0)
    for i, l in enumerate(lignes, 1):
        lib = (l.get("libelle") or f"Article {i}").strip()
        t = taux_ok(l.get("taux"))
        ttc = D(l.get("ttc"))
        ht = q(ttc / (1 + t / 100))
        tva = ttc - ht
        rows.append([lib, pct(t), eur(ht), eur(tva), eur(ttc)])
        etapes.append(f"{lib} : HT = {eur(ttc)} ÷ {num(1 + t / 100)} = {eur(ht)} ; TVA = {eur(ttc)} − {eur(ht)} = {eur(tva)}")
        tot_ht += ht
        tot_tva += tva
        tot_ttc += ttc
        p = par_taux.setdefault(t, [Decimal(0), Decimal(0)])
        p[0] += ht
        p[1] += tva

    rows.append(["TOTAL", "", eur(tot_ht), eur(tot_tva), eur(tot_ttc)])
    part = (tot_tva / tot_ttc * 100).quantize(Decimal("0.1")) if tot_ttc else Decimal(0)
    for t, (ht, tva) in sorted(par_taux.items(), reverse=True):
        etapes.append(f"Récap {pct(t)} : base HT {eur(ht)} → TVA {eur(tva)}")

    return res(
        resume=[
            ["Vous payez (TTC)", eur(tot_ttc)],
            ["dont TVA", eur(tot_tva)],
            ["Valeur hors taxe", eur(tot_ht)],
            ["Part de taxe dans le panier", f"{num(part)} %"],
        ],
        tableau={"cols": ["Article", "Taux", "HT", "TVA", "TTC"], "rows": rows},
        etapes=etapes,
        flux=[
            {"de": "Vous (particulier)", "vers": "Commerçant", "montant": eur(tot_ttc),
             "comment": f"Paiement du prix TTC, dont {eur(tot_tva)} de TVA."},
            {"de": "Commerçant", "vers": "DGFiP", "montant": "≤ " + eur(tot_tva),
             "comment": "Il reverse la TVA collectée sur vos achats, diminuée de la TVA qu'il a lui-même payée à ses fournisseurs (déclaration CA3 mensuelle/trimestrielle ou CA12 annuelle)."},
            {"de": "Fournisseurs en amont", "vers": "DGFiP", "montant": "le reste",
             "comment": f"Le solde est versé par les maillons précédents. Au total, l'État encaisse exactement {eur(tot_tva)}."},
        ],
        notes=[
            "Le particulier est le « consommateur final » : il supporte la TVA définitivement et ne peut pas la récupérer.",
            "Il ne verse jamais la TVA directement à la DGFiP : ce sont les entreprises qui la collectent pour le compte de l'État.",
        ],
    )


# --------------------------------------------------------------------------- #
# 3. Professionnel : déclaration de TVA (collectée / déductible / solde)
# --------------------------------------------------------------------------- #
@app.post("/api/pro")
def api_pro():
    d = request.get_json(force=True)
    regime = d.get("regime", "reel")
    ventes = d.get("ventes") or []
    achats = d.get("achats") or []
    credit_ant = D(d.get("credit_anterieur"))

    if regime == "franchise":
        ca = sum((D(v.get("ht")) for v in ventes), Decimal(0))
        rows, tva_perdue, ttc_achats = [], Decimal(0), Decimal(0)
        for a in achats:
            ht, t = D(a.get("ht")), taux_ok(a.get("taux"))
            tva = q(ht * t / 100)
            tva_perdue += tva
            ttc_achats += ht + tva
            rows.append([a.get("libelle") or "Achat", pct(t), eur(ht), eur(tva), eur(ht + tva)])
        return res(
            resume=[
                ["Chiffre d'affaires encaissé (sans TVA)", eur(ca)],
                ["Coût réel des achats (TTC)", eur(ttc_achats)],
                ["TVA payée non récupérable", eur(tva_perdue)],
                ["TVA à reverser à la DGFiP", eur(Decimal(0))],
            ],
            tableau={"cols": ["Achat", "Taux", "HT", "TVA", "TTC = coût"], "rows": rows} if rows else None,
            etapes=[
                "Franchise en base : vous ne facturez pas de TVA → TVA collectée = 0.",
                "Contrepartie : vous ne déduisez pas la TVA de vos achats → TVA déductible = 0.",
                f"La TVA sur vos achats ({eur(tva_perdue)}) devient une charge : votre coût est le TTC.",
            ],
            flux=[
                {"de": "Clients", "vers": "Vous", "montant": eur(ca), "comment": "Prix facturé sans TVA (mention d'exonération obligatoire sur la facture)."},
                {"de": "Vous", "vers": "Fournisseurs", "montant": eur(ttc_achats), "comment": f"Dont {eur(tva_perdue)} de TVA que vous supportez comme un particulier."},
                {"de": "Vous", "vers": "DGFiP", "montant": eur(Decimal(0)), "comment": "Aucune déclaration de TVA à déposer tant que vous restez sous les seuils."},
            ],
            notes=["Seuils de la franchise en base : à vérifier sur impots.gouv.fr (ils ont fait l'objet de débats en 2025-2026).",
                   "En cas de dépassement des seuils, la TVA devient exigible selon les règles en vigueur."],
        )

    rows, etapes = [], []
    collectee = deductible = Decimal(0)
    ca_ht = ca_ttc = Decimal(0)

    for v in ventes:
        lib = v.get("libelle") or "Vente"
        ht, t = D(v.get("ht")), taux_ok(v.get("taux"))
        ca_ht += ht
        if v.get("autoliq"):
            rows.append(["Vente", lib, pct(t), eur(ht), "0 (autoliq.)", "—"])
            etapes.append(f"Vente « {lib} » autoliquidée : facture HT {eur(ht)}, c'est le client qui déclare la TVA → 0 € collectée chez vous.")
            ca_ttc += ht
            continue
        tva = q(ht * t / 100)
        collectee += tva
        ca_ttc += ht + tva
        rows.append(["Vente", lib, pct(t), eur(ht), eur(tva), "collectée"])
        etapes.append(f"TVA collectée « {lib} » = {eur(ht)} × {pct(t)} = {eur(tva)}")

    for a in achats:
        lib = a.get("libelle") or "Achat"
        ht, t = D(a.get("ht")), taux_ok(a.get("taux"))
        coef = D(a.get("coef"), "100")
        if coef < 0 or coef > 100:
            raise ValueError("Le % de déduction doit être entre 0 et 100.")
        tva = q(ht * t / 100)
        tva_ded = q(tva * coef / 100)
        if a.get("autoliq"):
            collectee += tva
            rows.append(["Achat", lib, pct(t), eur(ht), eur(tva), "autoliquidée → collectée"])
            etapes.append(f"Achat autoliquidé « {lib} » : vous auto-déclarez {eur(ht)} × {pct(t)} = {eur(tva)} en TVA collectée…")
        deductible += tva_ded
        rows.append(["Achat", lib, pct(t), eur(ht), eur(tva_ded), f"déductible ({num(coef)} %)"])
        msg = f"TVA déductible « {lib} » = {eur(ht)} × {pct(t)}"
        msg += f" × {num(coef)} % = {eur(tva_ded)}" if coef != 100 else f" = {eur(tva_ded)}"
        if a.get("autoliq"):
            msg = "…et la même TVA en déductible : " + msg
        etapes.append(msg)

    solde = collectee - deductible - credit_ant
    etapes.append(f"Solde = collectée − déductible − crédit antérieur = {eur(collectee)} − {eur(deductible)} − {eur(credit_ant)} = {eur(solde)}")

    if solde > 0:
        verdict = ["TVA à décaisser (à payer)", eur(solde)]
        flux_etat = {"de": "Votre entreprise", "vers": "DGFiP", "montant": eur(solde),
                     "comment": "Paiement par télérèglement depuis l'espace professionnel impots.gouv.fr, avec la déclaration CA3 (régime réel normal) ou les acomptes/CA12 (régime simplifié)."}
    elif solde < 0:
        verdict = ["Crédit de TVA", eur(-solde)]
        flux_etat = {"de": "DGFiP", "vers": "Votre entreprise", "montant": eur(-solde),
                     "comment": "Crédit reportable sur les déclarations suivantes, ou remboursable sur demande (sous conditions)."}
    else:
        verdict = ["Solde", eur(Decimal(0))]
        flux_etat = {"de": "Votre entreprise", "vers": "DGFiP", "montant": eur(Decimal(0)), "comment": "Rien à payer, rien à récupérer."}

    return res(
        resume=[
            ["TVA collectée", eur(collectee)],
            ["TVA déductible", eur(deductible)],
            ["Crédit antérieur imputé", eur(credit_ant)],
            verdict,
        ],
        tableau={"cols": ["Type", "Libellé", "Taux", "Base HT", "TVA", "Nature"], "rows": rows},
        etapes=etapes,
        flux=[
            {"de": "Vos clients", "vers": "Votre entreprise", "montant": eur(ca_ttc),
             "comment": f"Vous encaissez {eur(ca_ht)} HT + la TVA collectée, que vous détenez pour le compte de l'État (ce n'est pas votre argent)."},
            {"de": "Votre entreprise", "vers": "Vos fournisseurs", "montant": "TTC",
             "comment": f"Vous avancez {eur(deductible)} de TVA déductible, récupérée en la soustrayant de la TVA collectée."},
            flux_etat,
        ],
        notes=[
            "Pour un pro, la TVA est neutre : elle ne doit pas peser sur le résultat, seulement sur la trésorerie.",
            "Certaines dépenses n'ouvrent pas (ou partiellement) droit à déduction : véhicules de tourisme, cadeaux au-delà d'un plafond, etc. Utilise le % de déduction.",
            "Autoliquidation (achats intra-UE de biens, sous-traitance BTP…) : le fournisseur facture HT, l'acheteur déclare la TVA en collectée ET en déductible.",
        ],
    )


# --------------------------------------------------------------------------- #
# 4. Point de vue DGFiP : la chaîne de la TVA
# --------------------------------------------------------------------------- #
@app.post("/api/chaine")
def api_chaine():
    d = request.get_json(force=True)
    t = taux_ok(d.get("taux"))
    r = t / 100
    acteurs = d.get("acteurs") or []
    if len(acteurs) < 1:
        raise ValueError("Ajoute au moins un acteur.")

    rows, etapes, flux = [], [], []
    prec_ht = Decimal(0)
    prec_nom = None
    total_etat = Decimal(0)
    for i, a in enumerate(acteurs):
        nom = (a.get("nom") or f"Acteur {i + 1}").strip()
        pv = D(a.get("pv_ht"))
        va = pv - prec_ht
        coll = q(pv * r)
        ded = q(prec_ht * r)
        verse = coll - ded
        total_etat += verse
        rows.append([nom, eur(prec_ht), eur(pv), eur(va), eur(coll), eur(ded), eur(verse)])
        etapes.append(
            f"{nom} : collecte {eur(pv)} × {pct(t)} = {eur(coll)} ; déduit {eur(prec_ht)} × {pct(t)} = {eur(ded)} ; "
            f"reverse {eur(coll)} − {eur(ded)} = {eur(verse)} (= valeur ajoutée {eur(va)} × {pct(t)})"
        )
        if prec_nom:
            flux.append({"de": nom, "vers": prec_nom, "montant": eur(prec_ht + q(prec_ht * r)),
                         "comment": f"Achat {eur(prec_ht)} HT + {eur(q(prec_ht * r))} TVA"})
        flux.append({"de": nom if verse >= 0 else "DGFiP", "vers": "DGFiP" if verse >= 0 else nom,
                     "montant": eur(abs(verse)),
                     "comment": "TVA nette reversée" if verse >= 0 else "Crédit de TVA (vente à perte)"})
        prec_ht, prec_nom = pv, nom

    tva_conso = q(prec_ht * r)
    ttc_conso = prec_ht + tva_conso
    flux.append({"de": "Consommateur final", "vers": prec_nom, "montant": eur(ttc_conso),
                 "comment": f"Paie {eur(prec_ht)} HT + {eur(tva_conso)} TVA, qu'il ne récupère pas."})
    rows.append(["TOTAL DGFiP", "", "", "", "", "", eur(total_etat)])
    etapes.append(f"Contrôle : Σ TVA reversées = {eur(total_etat)} ; TVA payée par le consommateur = {eur(prec_ht)} × {pct(t)} = {eur(tva_conso)}")
    ecart = total_etat - tva_conso
    if ecart:
        etapes.append(f"Écart d'arrondi : {eur(ecart)}")

    return res(
        resume=[
            ["Prix final payé par le consommateur", eur(ttc_conso)],
            ["TVA supportée par le consommateur", eur(tva_conso)],
            ["Recette totale de l'État", eur(total_etat)],
            ["Nombre de maillons collecteurs", str(len(acteurs))],
        ],
        tableau={"cols": ["Acteur", "Achat HT", "Vente HT", "Valeur ajoutée", "TVA collectée", "TVA déductible", "Versé à la DGFiP"], "rows": rows},
        etapes=etapes,
        flux=flux,
        notes=[
            "Mécanisme des paiements fractionnés : chaque entreprise ne reverse que la TVA sur SA valeur ajoutée.",
            "Pour la DGFiP, la recette totale = taux × prix HT final, quelle que soit la longueur de la chaîne.",
            "Si un maillon ne reverse pas (fraude « carrousel », défaillance), l'État perd sa part alors que le maillon suivant a déduit : d'où les contrôles et la facturation électronique.",
        ],
    )


# --------------------------------------------------------------------------- #
# 5. TVA sur la marge (biens d'occasion)
# --------------------------------------------------------------------------- #
@app.post("/api/marge")
def api_marge():
    d = request.get_json(force=True)
    pa, pv, t = D(d.get("achat")), D(d.get("vente_ttc")), taux_ok(d.get("taux"))
    marge_ttc = pv - pa
    if marge_ttc <= 0:
        tva, marge_ht = Decimal(0), marge_ttc
        etapes = [f"Marge = {eur(pv)} − {eur(pa)} = {eur(marge_ttc)} ≤ 0 → aucune TVA due sur cette vente (la marge négative ne s'impute pas sur d'autres ventes en régime de marge au cas par cas)."]
    else:
        tva = q(marge_ttc * t / (100 + t))
        marge_ht = marge_ttc - tva
        etapes = [
            f"Marge TTC = prix de vente − prix d'achat = {eur(pv)} − {eur(pa)} = {eur(marge_ttc)}",
            f"TVA = marge TTC × {num(t)} ÷ {num(100 + t)} = {eur(tva)}",
            f"Marge HT = {eur(marge_ttc)} − {eur(tva)} = {eur(marge_ht)}",
        ]
    return res(
        resume=[["Marge TTC", eur(marge_ttc)], ["TVA due (sur la marge)", eur(tva)], ["Marge nette HT", eur(marge_ht)]],
        etapes=etapes,
        flux=[
            {"de": "Acheteur", "vers": "Revendeur", "montant": eur(pv), "comment": "La facture ne fait pas apparaître la TVA (mention du régime de la marge)."},
            {"de": "Revendeur", "vers": "Vendeur d'origine (particulier…)", "montant": eur(pa), "comment": "Achat sans TVA récupérable."},
            {"de": "Revendeur", "vers": "DGFiP", "montant": eur(tva), "comment": "TVA calculée uniquement sur la marge."},
        ],
        notes=["Régime utilisé pour les biens d'occasion, œuvres d'art, antiquités, véhicules d'occasion, agences de voyage…"],
    )


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #
@app.get("/")
def index():
    return PAGE.replace("__ZONES__", json.dumps(ZONES, ensure_ascii=False))


PAGE = r"""<!doctype html>
<html lang="fr"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Calculateur de TVA</title>
<style>
:root{--bg:#f4f2ec;--card:#fff;--ink:#1d2329;--mut:#6b7178;--acc:#1f5e8c;--acc2:#e8f0f6;--ok:#2e7d4f;--warn:#b3541e;--line:#e1ddd3}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:18px 20px 0;max-width:1100px;margin:auto}h1{margin:0 0 4px;font-size:22px}header p{margin:0;color:var(--mut)}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:14px 0}
nav{display:flex;gap:6px;flex-wrap:wrap;max-width:1100px;margin:0 auto;padding:0 20px}
nav button{border:1px solid var(--line);background:#fff;padding:8px 13px;border-radius:999px;cursor:pointer;font:inherit}
nav button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
main{max-width:1100px;margin:auto;padding:16px 20px 60px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:14px}
.tab{display:none}.tab.on{display:block}
h2{font-size:18px;margin:0 0 4px}h3{font-size:15px;margin:14px 0 6px}.mut{color:var(--mut);margin:0 0 10px}
label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:3px}
input,select{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);min-width:0}
input[type=checkbox]{width:18px;height:18px}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end}
.lines .ln{display:flex;flex-wrap:wrap;gap:8px;align-items:flex-end;padding:8px 0;border-bottom:1px dashed var(--line)}
.ln label.cb{flex-direction:row;align-items:center;gap:5px;padding-bottom:8px}
button.go{background:var(--acc);color:#fff;border:0;padding:9px 16px;border-radius:8px;font:inherit;cursor:pointer}
button.sm{background:var(--acc2);color:var(--acc);border:0;padding:6px 10px;border-radius:7px;cursor:pointer;font:inherit}
button.x{background:none;border:0;color:var(--warn);font-size:18px;cursor:pointer;padding-bottom:6px}
.out:empty{display:none}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin-bottom:12px}
.kpi{background:var(--acc2);border-radius:10px;padding:10px 12px}.kpi b{display:block;font-size:19px}.kpi span{font-size:12px;color:var(--mut)}
table{width:100%;border-collapse:collapse;font-size:13.5px}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}tr:last-child td{font-weight:600}
.scroll{overflow-x:auto}
ol.steps{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px;background:#fbfaf7;border:1px solid var(--line);border-radius:8px;padding:10px 10px 10px 32px}
ol.steps li{margin:3px 0}
.flux{display:flex;flex-direction:column;gap:8px}
.f{display:grid;grid-template-columns:1fr auto 1fr;gap:8px;align-items:center;border:1px solid var(--line);border-radius:10px;padding:8px 10px}
.f .a{font-weight:600}.f .arr{text-align:center;color:var(--acc);font-weight:700;white-space:nowrap}.f .b{font-weight:600;text-align:right}
.f .c{grid-column:1/-1;font-size:12.5px;color:var(--mut)}
.notes{font-size:13px;color:var(--mut)}.err{color:#b00020;font-weight:600}
@media(max-width:600px){.f{grid-template-columns:1fr}.f .b{text-align:left}}
</style></head><body>
<header>
  <h1>Calculateur de TVA</h1>
  <p>Qui paie quoi, à qui, comment — avec le détail de chaque calcul.</p>
  <div class="bar"><label>Zone géographique <select id="zone"></select></label></div>
</header>
<nav id="nav"></nav>
<main>

<section class="tab" id="t-conv"><div class="card">
  <h2>Convertisseur HT ⇄ TTC</h2><p class="mut">Le calcul de base, dans les trois sens.</p>
  <div class="row">
    <label>Je connais <select id="c-sens">
      <option value="ht2ttc">le montant HT</option><option value="ttc2ht">le montant TTC</option><option value="tva2ht">le montant de TVA</option></select></label>
    <label>Montant (€) <input id="c-m" inputmode="decimal" value="100"></label>
    <label>Taux <select class="taux" id="c-t"></select></label>
    <button class="go" onclick="go('convertir',{sens:v('c-sens'),montant:v('c-m'),taux:v('c-t')},'o-conv')">Calculer</button>
  </div></div><div class="out" id="o-conv"></div></section>

<section class="tab" id="t-part"><div class="card">
  <h2>Particulier — combien de TVA je paie ?</h2>
  <p class="mut">Saisis tes achats TTC (ticket de caisse, factures) : on décompose la taxe.</p>
  <div class="lines" id="l-part"></div>
  <div class="row" style="margin-top:10px"><button class="sm" onclick="addLine('l-part')">+ article</button>
  <button class="go" onclick="go('particulier',{lignes:read('l-part')},'o-part')">Calculer</button></div>
</div><div class="out" id="o-part"></div></section>

<section class="tab" id="t-pro"><div class="card">
  <h2>Professionnel — ma déclaration de TVA</h2>
  <p class="mut">TVA collectée sur les ventes − TVA déductible sur les achats = TVA à payer (ou crédit).</p>
  <div class="row"><label>Régime <select id="p-reg">
    <option value="reel">Assujetti (réel normal / simplifié)</option><option value="franchise">Franchise en base (micro-entreprise)</option></select></label>
    <label>Crédit de TVA antérieur (€) <input id="p-cred" inputmode="decimal" value="0"></label></div>
  <h3>Ventes (HT)</h3><div class="lines" id="l-ventes"></div><button class="sm" onclick="addLine('l-ventes')">+ vente</button>
  <h3>Achats / dépenses (HT)</h3><div class="lines" id="l-achats"></div><button class="sm" onclick="addLine('l-achats')">+ achat</button>
  <div class="row" style="margin-top:12px"><button class="go" onclick="go('pro',{regime:v('p-reg'),credit_anterieur:v('p-cred'),ventes:read('l-ventes'),achats:read('l-achats')},'o-pro')">Calculer la déclaration</button></div>
</div><div class="out" id="o-pro"></div></section>

<section class="tab" id="t-dgfip"><div class="card">
  <h2>DGFiP — la chaîne de la TVA</h2>
  <p class="mut">Du producteur au consommateur : chaque maillon collecte, déduit et reverse. Vérifie que l'État touche exactement la TVA payée par le consommateur final.</p>
  <div class="row"><label>Taux appliqué <select class="taux" id="d-t"></select></label></div>
  <h3>Acteurs, dans l'ordre (prix de vente HT)</h3>
  <div class="lines" id="l-chaine"></div>
  <div class="row" style="margin-top:10px"><button class="sm" onclick="addLine('l-chaine')">+ acteur</button>
  <button class="go" onclick="go('chaine',{taux:v('d-t'),acteurs:read('l-chaine')},'o-dgfip')">Simuler la chaîne</button></div>
</div><div class="out" id="o-dgfip"></div></section>

<section class="tab" id="t-marge"><div class="card">
  <h2>TVA sur la marge</h2><p class="mut">Biens d'occasion, véhicules d'occasion, antiquités : la TVA porte uniquement sur la marge.</p>
  <div class="row">
    <label>Prix d'achat (€) <input id="m-a" inputmode="decimal" value="5000"></label>
    <label>Prix de vente TTC (€) <input id="m-v" inputmode="decimal" value="6200"></label>
    <label>Taux <select class="taux" id="m-t"></select></label>
    <button class="go" onclick="go('marge',{achat:v('m-a'),vente_ttc:v('m-v'),taux:v('m-t')},'o-marge')">Calculer</button>
  </div></div><div class="out" id="o-marge"></div></section>

<section class="tab" id="t-taux"><div class="card">
  <h2>Taux en vigueur</h2><p class="mut">Exemples indicatifs : la liste exacte des biens par taux est sur impots.gouv.fr / economie.gouv.fr. En Guyane et à Mayotte, la TVA n'est provisoirement pas applicable.</p>
  <div id="taux-ref"></div>
  <h3>Formules</h3>
  <ol class="steps">
    <li>TVA = HT × taux</li><li>TTC = HT × (1 + taux)</li><li>HT = TTC ÷ (1 + taux)</li>
    <li>TVA = TTC × taux ÷ (100 + taux)   (taux en %)</li>
    <li>TVA à payer = TVA collectée − TVA déductible − crédit antérieur</li>
  </ol>
</div></section>
</main>

<script>
const ZONES = __ZONES__;
const TABS = [["conv","HT ⇄ TTC"],["part","Particulier"],["pro","Professionnel"],["dgfip","DGFiP / chaîne"],["marge","TVA sur marge"],["taux","Taux & formules"]];
const LINES = {
  "l-part":   {f:[["libelle","Article","text","Courses"],["ttc","Montant TTC €","num","50"],["taux","Taux","taux","5.5"]],
               init:[["Courses alimentaires","84.40","5.5"],["Restaurant","45","10"],["Smartphone","599","20"],["Médicaments","12.30","2.1"]]},
  "l-ventes": {f:[["libelle","Libellé","text","Vente"],["ht","Montant HT €","num","1000"],["taux","Taux","taux","20"],["autoliq","Autoliquidée (client UE / BTP)","cb",false]],
               init:[["Prestations","12000","20",false],["Ventes à emporter","3000","5.5",false]]},
  "l-achats": {f:[["libelle","Libellé","text","Achat"],["ht","Montant HT €","num","100"],["taux","Taux","taux","20"],["coef","% déductible","num","100"],["autoliq","Autoliquidé (achat UE…)","cb",false]],
               init:[["Matériel informatique","2500","20","100",false],["Fournitures","400","20","100",false],["Carburant véhicule","300","20","80",false],["Marchandises (achat intra-UE)","1000","20","100",true]]},
  "l-chaine": {f:[["nom","Acteur","text","Acteur"],["pv_ht","Prix de vente HT €","num","100"]],
               init:[["Agriculteur","100"],["Industriel","180"],["Grossiste","230"],["Supermarché","300"]]},
};
const $ = id => document.getElementById(id);
const v = id => $(id).value;
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function tauxOptions(sel){
  const z = ZONES[v("zone")], cur = sel.value || sel.dataset.def;
  sel.innerHTML = z.taux.map(([t,l]) => `<option value="${t}">${t.replace(".",",")} % — ${l}</option>`).join("");
  const has = z.taux.some(x => x[0] === cur);
  sel.value = has ? cur : z.taux[0][0];
}
function refreshTaux(){ document.querySelectorAll("select.taux").forEach(tauxOptions); renderTauxRef(); }

function addLine(id, vals){
  const spec = LINES[id], d = document.createElement("div"); d.className = "ln";
  spec.f.forEach(([k,lab,type,def],i) => {
    const val = vals ? vals[i] : def;
    if(type==="cb") d.insertAdjacentHTML("beforeend",`<label class="cb"><input type="checkbox" data-k="${k}" ${val?"checked":""}>${lab}</label>`);
    else if(type==="taux") d.insertAdjacentHTML("beforeend",`<label>${lab}<select class="taux" data-k="${k}" data-def="${val}"></select></label>`);
    else d.insertAdjacentHTML("beforeend",`<label>${lab}<input data-k="${k}" ${type==="num"?'inputmode="decimal" style="width:120px"':''} value="${esc(val)}"></label>`);
  });
  d.insertAdjacentHTML("beforeend",`<button class="x" title="Supprimer" onclick="this.parentNode.remove()">×</button>`);
  $(id).appendChild(d);
  d.querySelectorAll("select.taux").forEach(tauxOptions);
}
function read(id){
  return [...$(id).querySelectorAll(".ln")].map(ln => {
    const o = {}; ln.querySelectorAll("[data-k]").forEach(e => o[e.dataset.k] = e.type==="checkbox" ? e.checked : e.value); return o;
  });
}

async function go(api, body, outId){
  const out = $(outId); out.innerHTML = '<div class="card">Calcul…</div>';
  try{
    const r = await fetch("/api/"+api,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const j = await r.json();
    if(j.erreur){ out.innerHTML = `<div class="card err">${esc(j.erreur)}</div>`; return; }
    out.innerHTML = render(j); out.scrollIntoView({behavior:"smooth",block:"start"});
  }catch(e){ out.innerHTML = `<div class="card err">Erreur : ${esc(e)}</div>`; }
}
function render(j){
  let h = '<div class="card"><h3 style="margin-top:0">Résultat</h3><div class="kpis">' +
    j.resume.map(([l,x]) => `<div class="kpi"><span>${esc(l)}</span><b>${esc(x)}</b></div>`).join("") + "</div>";
  if(j.tableau) h += '<div class="scroll"><table><tr>' + j.tableau.cols.map(c=>`<th>${esc(c)}</th>`).join("") + "</tr>" +
    j.tableau.rows.map(r=>"<tr>"+r.map(c=>`<td>${esc(c)}</td>`).join("")+"</tr>").join("") + "</table></div>";
  h += "</div>";
  if(j.flux.length) h += '<div class="card"><h3 style="margin-top:0">Qui doit quoi à qui</h3><div class="flux">' +
    j.flux.map(f=>`<div class="f"><div class="a">${esc(f.de)}</div><div class="arr">— ${esc(f.montant)} →</div><div class="b">${esc(f.vers)}</div><div class="c">${esc(f.comment)}</div></div>`).join("") + "</div></div>";
  if(j.etapes.length) h += '<div class="card"><h3 style="margin-top:0">Détail des calculs</h3><ol class="steps">' + j.etapes.map(e=>`<li>${esc(e)}</li>`).join("") + "</ol></div>";
  if(j.notes.length) h += '<div class="card notes"><ul>' + j.notes.map(n=>`<li>${esc(n)}</li>`).join("") + "</ul></div>";
  return h;
}
function renderTauxRef(){
  $("taux-ref").innerHTML = Object.entries(ZONES).map(([k,z]) =>
    `<h3>${esc(z.label)}</h3><div class="scroll"><table><tr><th>Taux</th><th>Nom</th><th style="text-align:left">Exemples</th></tr>` +
    z.taux.map(([t,l,e])=>`<tr><td>${t.replace(".",",")} %</td><td>${esc(l)}</td><td style="text-align:left">${esc(e)}</td></tr>`).join("") +
    "</table></div>").join("");
}
function show(id){
  document.querySelectorAll(".tab").forEach(t=>t.classList.toggle("on",t.id==="t-"+id));
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.t===id));
}

$("zone").innerHTML = Object.entries(ZONES).map(([k,z])=>`<option value="${k}">${z.label}</option>`).join("");
$("zone").onchange = refreshTaux;
$("nav").innerHTML = TABS.map(([k,l])=>`<button data-t="${k}" onclick="show('${k}')">${l}</button>`).join("");
document.querySelectorAll("main > section select.taux").forEach(s => s.dataset.def = "20");
Object.entries(LINES).forEach(([id,s]) => s.init.forEach(vals => addLine(id, vals)));
refreshTaux(); show("conv");
</script>
</body></html>
"""

if __name__ == "__main__":
    app.run(port=5124,debug=True)
