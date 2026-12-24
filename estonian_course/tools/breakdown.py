"""Word-by-word notes under a lesson sentence.

Each word of the sentence gets a chip: its meaning and, when it is a changed form, the base form and
what the change means (a verb's person, negative or imperative; a noun's case). A verb also gets the
table of its forms for every pronoun, a pronoun the same case for every person. The table is open the
first time the lesson meets that verb or case, folded later. Verb forms come from Vabamorf; meanings and
labels from forms.json (a verb used in a sentence must be listed there).
"""
import json
import re
from pathlib import Path

from estnltk.vabamorf.morf import Vabamorf, synthesize

from translit import pron

COURSE = Path(__file__).resolve().parent.parent
F = json.load(open(COURSE / "forms.json", encoding="utf-8"))
TOKEN = re.compile(r"[\wÕÄÖÜŠŽõäöüšž]+(?:-[\wÕÄÖÜŠŽõäöüšž]+)*")
P_FORMS = {}
for case, c in F["pronouns"]["cases"].items():
    for person, forms in enumerate(c["forms"]):
        for f in forms:
            P_FORMS.setdefault(f, (person, case))


def clean(lemma):
    return lemma.replace("_", "").replace("=", "").lower()


def verb_table(lemma):
    v = F["verbs"][lemma]
    syn = lambda f: (synthesize(lemma, f, "V") or [""])[0]
    end = F["endings_fa"]
    pres_fa = v["pres"] if isinstance(v["pres"], list) else [v["pres"] + e for e in end]
    neg_fa = v["neg"] if isinstance(v["neg"], list) else [v["neg"] + e for e in end]
    o, ge = syn("o"), syn("ge")
    rows = [[f"{p} {syn(f)}", pron(f"{p} {syn(f)}"), f"{pf} {fa}"]
            for p, f, pf, fa in zip(F["persons"], ["n", "d", "b", "me", "te", "vad"], F["persons_fa"], pres_fa)]
    neg = [[f"ei {o}", pron(f"ei {o}"), "، ".join(neg_fa[:3]) + "، …"]]
    if lemma == "olema":
        neg.append(["pole", pron("pole"), F["particles"]["pole"].split(" — ")[0]])
    imp = [[f"{o}!", pron(o), v["imp"] + "!"], [f"{ge}!", pron(ge), v.get("imp_pl", v["imp"] + "ید") + "!"],
           [f"ära {o}!", pron(f"ära {o}"), v["imp_neg"] + "!"],
           [f"ärge {ge}!", pron(f"ärge {ge}"), v.get("imp_neg_pl", v["imp_neg"] + "ید") + "!"]]
    L = F["labels"]
    return {"key": "v:" + lemma, "head": f"{lemma} / {syn('da')}", "head_fa": f"{v['fa']} — {L['table']}",
            "parts": [[L["infinitives"], [[f"{lemma}, {syn('da')}", pron(f"{lemma}, {syn('da')}"), v["fa"]]]],
                      [L["present"], rows], [L["negative"], neg], [L["imperative"], imp]],
            "note": v.get("note", "")}


def pron_table(case):
    c = F["pronouns"]["cases"][case]
    rows = [[" / ".join(forms), pron(forms[0]), c["tpl"].format(pf)]
            for forms, pf in zip(c["forms"], F["persons_fa"])]
    return {"key": "p:" + case, "head": ", ".join(f[0] for f in c["forms"][:3]) + ", …",
            "head_fa": f"{c['fa']} — {F['labels']['pron_table']}", "parts": [["", rows]], "note": ""}


class Breakdown:
    """cards: {form (lower): Persian meaning} of every word the learner has been shown."""

    def __init__(self, cards, phrases=()):
        self.cards = cards
        self.phrases = [p for p in phrases if " " in p]
        self.seen = set()
        self.V = Vabamorf.instance()
        lem = {}
        forms = [f for f in cards if TOKEN.fullmatch(f)]
        for r in self.V.analyze(forms, disambiguate=False):
            for a in r["analysis"]:
                lem.setdefault(clean(a["lemma"]), r["text"].lower())
        for f in forms:
            lem[f.lower()] = f.lower()  # a card that is its own lemma wins
        self.by_lemma = lem

    def meaning(self, t, lemmas):
        """(meaning, base form shown, lemma it came from). A word that is a card keeps its card's meaning;
        it is a base form itself when one of its readings has it as lemma (veel, not a form of vesi)."""
        if t in self.cards and t in lemmas:
            return self.cards[t], None, None
        for l in lemmas:
            if l != t and (l in self.cards or l in self.by_lemma):
                card = l if l in self.cards else self.by_lemma[l]
                return self.cards.get(t, self.cards[card]), l, l  # the base shown is the lemma (kohvi → kohv)
        if t in self.cards:
            return self.cards[t], None, None
        return None, None, None

    def case(self, sentence, t, forms, verbs, verb_of):
        """The case of a noun form and why (see forms.json "context"); an ambiguous form the rules cannot
        settle stops the build until forms.json "case_overrides" decides it."""
        C, k = F["context"], t.lower()
        # the clause holding the word: «Ära söö šokolaadi, söö parem banaani!» has a negative and a positive one
        clause = next(c for c in re.split(r"[,;:!?.]", sentence) if k in [w.lower() for w in TOKEN.findall(c)])
        words = [w.lower() for w in TOKEN.findall(clause)]
        i = words.index(k)
        verbs = {v for v in verbs if verb_of.get(v, "").lower() in words}
        forms = list(dict.fromkeys(forms))
        sg = [f for f in forms if f.startswith("sg ")]
        if len({f.split()[-1] for f in forms}) == 1 and sg:
            forms = sg  # mida: sg p / pl p
        why = ""
        if any(f.endswith(" p") for f in forms):
            quant = next((w for w in words if w in C["quantity"] and w != k), None)
            pverb = next((v for v in verbs if v in C["partitive_verbs"]), None)
            if set(words) & set(C["negation"]):
                why = F["why"]["neg"]
            elif quant:
                why = F["why"]["q"].format(quant)
            elif i and words[i - 1] in C["agrees_partitive"]:
                why = F["why"]["agree"]
            elif pverb:
                why = F["why"]["verb"].format(verb_of.get(pverb, pverb))
            elif i == 1 and words[0] == "palun":
                why = F["why"]["req"]
        forced = F["case_overrides"].get(f"{sentence}||{t}")
        if forced:
            return forced, (why if forced.endswith(" p") else "")
        if k in F["token_case"]:
            case, w = F["token_case"][k]
            return case, F["why"][w]
        if len(forms) == 1:
            return forms[0], why
        if "adt" in forms and verbs & set(C["motion_verbs"]):
            return "adt", ""
        p = next((f for f in forms if f.endswith(" p")), None)
        if p and why:
            return p, why
        if "sg g" in forms and verbs & set(C["total_verbs"]):
            return "sg g_obj", ""
        raise SystemExit(f"ambiguous case of {t!r} in {sentence!r}: {forms} (add forms.json case_overrides)")

    def __call__(self, sentence):
        toks = TOKEN.findall(sentence)
        dis = self.V.analyze(toks, disambiguate=True)
        full = self.V.analyze(toks, disambiguate=False)
        flat = " " + " ".join(toks).lower() + " "
        in_phrase = {}
        for p in self.phrases:
            if f" {p} " in flat:
                for w in p.split():
                    in_phrase.setdefault(w, p)
        chips, tables, missing = [], [], []
        spans = [m.end() for m in TOKEN.finditer(sentence)]
        is_verb = lambda a: a["partofspeech"] == "V" and clean(a["lemma"]) in F["verbs"]
        verbs, verb_of = set(), {}
        for i, t in enumerate(toks):
            prev = toks[i - 1].lower() if i else ""
            v = next((a for a in dis[i]["analysis"] if is_verb(a)), None) or \
                (next((a for a in full[i]["analysis"] if is_verb(a)), None)
                 if t.lower() in F["context"]["prefer_verb"] or prev in F["pronouns"]["nominative_ambiguous"]
                 or prev in ("ma", "sa", "ei", "ära", "ärge") else None)
            verbs.add(clean(v["lemma"])) if v else None
            dis[i]["verb"] = v
            if v:
                verb_of[clean(v["lemma"])] = t
        verb_of = {l: f for l, f in verb_of.items()}
        for i, t in enumerate(toks):
            k = t.lower()
            prev = toks[i - 1].lower() if i else ""
            d = dis[i]["analysis"]
            verb = dis[i]["verb"]
            if k == "ei" and (spans[i] < len(sentence) and sentence[spans[i]] in ",.!?" or i == len(toks) - 1):
                chips.append({"et": t, "fa": F["particles"]["ei_answer"]})
                continue
            if k in F["particles"]:
                chips.append({"et": t, "fa": F["particles"][k]})
                continue
            if k in F["fixed_forms"]:
                ff = F["fixed_forms"][k]
                chips.append({"et": t, "base": ff["base"], "fa": self.cards.get(k) or self.cards[ff["base"]], "note": ff["note"]})
                continue
            if verb:
                lemma, form = clean(verb["lemma"]), verb["form"]
                if form == "o":
                    form = "o_neg" if prev == "ei" else "o_proh" if prev == "ära" else "o"
                elif form == "ge" and prev == "ärge":
                    form = "ge_proh"
                if k == "on":
                    form = "on"
                chips.append({"et": t, "base": lemma, "fa": F["verbs"][lemma]["fa"],
                              "note": F["verb_forms"].get(form, form)})
                tables.append(verb_table(lemma))
                continue
            if k in P_FORMS:
                person, case = P_FORMS[k]
                c = F["pronouns"]["cases"][case]
                chips.append({"et": t, "base": F["persons_long"][person] if case != "n" else "",
                              "fa": c["tpl"].format(F["persons_fa"][person]),
                              "note": c["fa"] if case != "n" else ""})
                tables.append(pron_table(case))
                continue
            reads = [a for a in d] + [a for a in full[i]["analysis"] if a not in d]
            # a capital at the start of a sentence is not a name (Kohvi on palju: kohv, not a name "Kohvi")
            reads = [a for a in reads if a["partofspeech"] != "H"] or reads
            lemmas = [clean(a["lemma"]) for a in reads if a["partofspeech"] != "V"] + [clean(a["lemma"]) for a in reads]
            if k in F["lemma_fix"]:  # Vabamorf got this lemma wrong
                fix = F["lemma_fix"][k]
                reads = [dict(a, lemma=fix) for a in reads] if fix else []
                lemmas = [fix] if fix else [k]
            fa, base, lemma = self.meaning(k, list(dict.fromkeys(lemmas)))
            if fa is None and k in in_phrase:
                fa = self.cards.get(in_phrase[k])
                chips.append({"et": t, "fa": F["labels"]["in_phrase"].format(in_phrase[k], fa)})
                continue
            if fa is None:
                missing.append(t)
                continue
            chip = {"et": t, "fa": fa}
            if base and base != k:
                chip["base"] = base
                if k in in_phrase:  # Tere hommikust: a fixed form inside a taught phrase
                    chip["note"] = F["labels"]["in_phrase"].format(in_phrase[k], self.cards[in_phrase[k]])
                else:
                    forms = [a["form"] for a in reads if clean(a["lemma"]) == lemma and a["partofspeech"] != "V"]
                    case, why = self.case(sentence, t, forms, verbs, verb_of) if forms else ("", "")
                    if case == "sg g" and verbs & set(F["context"]["total_verbs"]):
                        case = "sg g_obj"  # Ma võtan salati: the whole thing as object
                    chip["note"] = "، ".join(x for x in (F["cases"].get(case, ""), why) if x)
            chips.append(chip)
        out_t = []
        for tb in tables:
            if any(x["key"] == tb["key"] for x in out_t):
                continue
            tb["open"] = tb["key"] not in self.seen
            self.seen.add(tb["key"])
            out_t.append(tb)
        return {"chips": chips, "tables": out_t}, missing
