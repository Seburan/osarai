"""Audit déterministe de fidélité au BO (`curriculum/`) et sonde préalable des ressources libres."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from osarai import ExitCode, OsaraiError
from osarai.commons_fetcher import search_commons
from osarai.grounding_fetcher import search_grounding
from osarai.schemas import (
    CYCLE_CODE_MAP,
    CYCLE_GRADES,
    EXPECTED_SUBJECTS_BY_CYCLE,
    GRADE_ORDER,
    SUBJECT_CODE_MAP,
    WHITESPACE_RE,
    BoManifest,
    CurriculumFile,
    CurriculumTheme,
    SourcesPolicy,
    normalize_search_text,
)
from osarai.yaml_io import load_yaml_with_lines

REQUIRED_THEME_FILENAMES: tuple[str, ...] = (
    "meta.yaml",
    "assets.yaml",
    "summary.md",
    "flashcards.yaml",
    "quiz.yaml",
    "resources.yaml",
)

STRICT_ANNUAL_SUBJECTS: frozenset[str] = frozenset(
    {"mathematiques", "histoire-geographie", "emc", "francais", "anglais"}
)
CYCLE_PROGRESSION_SUBJECTS: frozenset[str] = frozenset({"physique-chimie", "svt", "technologie"})

INTRA_CYCLE_EXCLUSION_RE = re.compile(
    r"(?:r[eé]serv[eé]e?s?|trait[eé]e?s?|introduite?s?|travaill[eé]e?s?|abord[eé]e?s?|"
    r"exig[eé]e?s?|[eé]tudi[eé]e?s?|initi[eé]e?s?)\s+"
    r"(?:à|en|dès|à partir de|dans)\s+"
    r"(?:(?:la\s+)?classe\s+de\s+|les\s+classes\s+de\s+|la\s+)?"
    r"(?:4\s*(?:[eè]me|e)|3\s*(?:[eè]me|e))\b",
    re.IGNORECASE,
)
LYCEE_BOUNDARY_RE = re.compile(r"\b(?:lyc[eé]e|seconde|premi[eè]re|terminale)\b", re.IGNORECASE)

FR_PEDAGOGICAL_STOPWORDS: frozenset[str] = frozenset(
    {
        "abord",
        "aborder",
        "abordes",
        "activite",
        "activites",
        "aide",
        "ainsi",
        "alors",
        "annee",
        "annees",
        "appeler",
        "appliquer",
        "approfondir",
        "apres",
        "argumenter",
        "associe",
        "associee",
        "associees",
        "associes",
        "attendu",
        "attendues",
        "attendus",
        "aucun",
        "aucune",
        "autour",
        "autre",
        "autres",
        "avant",
        "avec",
        "avoir",
        "base",
        "bases",
        "besoin",
        "cadre",
        "capacite",
        "capacites",
        "caracteriser",
        "caracteristique",
        "caracteristiques",
        "celle",
        "celles",
        "celui",
        "cependant",
        "certain",
        "certaine",
        "certaines",
        "certains",
        "cette",
        "ceux",
        "chacun",
        "chacune",
        "chaque",
        "choisir",
        "choix",
        "citer",
        "classe",
        "classes",
        "college",
        "comme",
        "comment",
        "comparer",
        "competence",
        "competences",
        "completer",
        "comprendre",
        "concevoir",
        "conduire",
        "connaissance",
        "connaissances",
        "connaitre",
        "consequence",
        "consequences",
        "consolider",
        "constituer",
        "construire",
        "contexte",
        "contextes",
        "contre",
        "contribuer",
        "controler",
        "correspondant",
        "correspondante",
        "cours",
        "cycle",
        "cycles",
        "dans",
        "decrire",
        "decouvrir",
        "definir",
        "definition",
        "degager",
        "demarche",
        "demarches",
        "demontrer",
        "depuis",
        "determiner",
        "deux",
        "developper",
        "devient",
        "different",
        "differente",
        "differentes",
        "differents",
        "distinguer",
        "divers",
        "diverse",
        "diverses",
        "diversite",
        "document",
        "documents",
        "doit",
        "doivent",
        "domaine",
        "domaines",
        "donc",
        "donnee",
        "donnees",
        "donner",
        "dont",
        "echelle",
        "echelles",
        "ecrit",
        "ecriture",
        "effet",
        "effets",
        "effectuer",
        "egalement",
        "element",
        "elementaire",
        "elementaires",
        "elements",
        "eleve",
        "eleves",
        "elle",
        "elles",
        "enfin",
        "enjeu",
        "enjeux",
        "enseignement",
        "enseignements",
        "ensemble",
        "ensembles",
        "entre",
        "entretenir",
        "envisager",
        "especes",
        "etablir",
        "etape",
        "etapes",
        "etat",
        "etats",
        "etre",
        "etres",
        "etude",
        "etudier",
        "evaluer",
        "eventuel",
        "eventuelle",
        "eventuelles",
        "eventuels",
        "evidence",
        "evolution",
        "exemple",
        "exemples",
        "exigible",
        "experience",
        "experiences",
        "experimental",
        "experimentale",
        "experimentalement",
        "expliquer",
        "exploiter",
        "exprimer",
        "facteur",
        "facteurs",
        "faire",
        "fait",
        "faits",
        "fin",
        "fois",
        "fonction",
        "fonctionnel",
        "fonctionnelle",
        "fonctionnement",
        "fonctions",
        "fondamental",
        "fondamentale",
        "forme",
        "formuler",
        "formes",
        "general",
        "generale",
        "grand",
        "grande",
        "grandes",
        "grandeur",
        "grandeurs",
        "grands",
        "humain",
        "humaine",
        "humaines",
        "humains",
        "identifier",
        "illustrer",
        "impact",
        "importance",
        "important",
        "importante",
        "indiquer",
        "individu",
        "individus",
        "information",
        "informations",
        "interet",
        "interpreter",
        "intervenir",
        "introduire",
        "juge",
        "jusqu",
        "justifier",
        "lequel",
        "lesquels",
        "leur",
        "leurs",
        "liee",
        "liees",
        "lien",
        "liens",
        "lies",
        "lieu",
        "lieux",
        "limite",
        "limites",
        "lire",
        "local",
        "locale",
        "locales",
        "locaux",
        "long",
        "lors",
        "lorsque",
        "lycee",
        "mais",
        "maitriser",
        "maniere",
        "meme",
        "memes",
        "mener",
        "mesure",
        "mesurer",
        "mesures",
        "methode",
        "methodes",
        "mettre",
        "mieux",
        "milieu",
        "milieux",
        "mise",
        "mobiliser",
        "mode",
        "modele",
        "modeles",
        "modeliser",
        "modes",
        "modification",
        "modifications",
        "moins",
        "monde",
        "montrer",
        "moyen",
        "moyenne",
        "moyens",
        "multiple",
        "multiples",
        "nature",
        "necessaire",
        "necessaires",
        "niveau",
        "niveaux",
        "nombre",
        "nombres",
        "nommer",
        "notamment",
        "notion",
        "notions",
        "nouveau",
        "nouvelle",
        "nouvelles",
        "nouveaux",
        "objectif",
        "objectifs",
        "objet",
        "objets",
        "observation",
        "observations",
        "observer",
        "obtenir",
        "occasion",
        "oeuvre",
        "ordre",
        "ordres",
        "organisation",
        "organisme",
        "organismes",
        "origine",
        "outil",
        "outils",
        "particulier",
        "particuliere",
        "partie",
        "parties",
        "partir",
        "passer",
        "pendant",
        "permet",
        "permettant",
        "permettent",
        "petit",
        "petite",
        "petites",
        "petits",
        "peut",
        "peuvent",
        "phenomene",
        "phenomenes",
        "place",
        "placer",
        "plus",
        "plusieurs",
        "point",
        "points",
        "possible",
        "possibles",
        "pour",
        "pourquoi",
        "pratique",
        "pratiquer",
        "precis",
        "precise",
        "preciser",
        "premier",
        "premiere",
        "premieres",
        "premiers",
        "prendre",
        "presenter",
        "prevoir",
        "principal",
        "principale",
        "principales",
        "principaux",
        "principe",
        "principes",
        "privilegier",
        "probleme",
        "problemes",
        "processus",
        "produire",
        "programme",
        "programmes",
        "proposer",
        "propriete",
        "proprietes",
        "puis",
        "quand",
        "quel",
        "quelle",
        "quelles",
        "quelque",
        "quelques",
        "quels",
        "question",
        "questions",
        "quotidien",
        "quotidienne",
        "raisonner",
        "rapport",
        "realiser",
        "rechercher",
        "reconnaitre",
        "recueillir",
        "regle",
        "regles",
        "relation",
        "relations",
        "relier",
        "rendre",
        "reperer",
        "reperes",
        "repondre",
        "representation",
        "representations",
        "representer",
        "resoudre",
        "respecter",
        "ressource",
        "ressources",
        "resultat",
        "resultats",
        "retenir",
        "role",
        "roles",
        "sans",
        "savoir",
        "savoirs",
        "scientifique",
        "scientifiques",
        "seconde",
        "selon",
        "sens",
        "simple",
        "simples",
        "situation",
        "situations",
        "sixieme",
        "socle",
        "soit",
        "sont",
        "sous",
        "suivant",
        "suivante",
        "suivantes",
        "suivants",
        "sujet",
        "sujets",
        "support",
        "supports",
        "systeme",
        "systemes",
        "telle",
        "telles",
        "tels",
        "temps",
        "tester",
        "theme",
        "thematique",
        "thematiques",
        "themes",
        "tout",
        "toute",
        "toutes",
        "tous",
        "traduire",
        "traiter",
        "travailler",
        "travers",
        "tres",
        "trois",
        "troisieme",
        "trouver",
        "type",
        "types",
        "uniquement",
        "utiliser",
        "valeur",
        "valeurs",
        "varier",
        "vers",
        "verifier",
        "vivant",
        "vivante",
        "vivantes",
        "vivants",
        "voir",
    }
)

LATEX_CMD_CLEAN_RE = re.compile(r"\\[a-zA-Z]+")
TOKEN_ALPHA_RE = re.compile(r"[a-z]{4,}")
PAGE_SPLIT_RE = re.compile(r"^## Page (\d+)\s*$", re.MULTILINE)
STATEMENT_SPLIT_RE = re.compile(
    r"(?:[\uf0b7•]|\s-\s|(?<=[.;])\s+(?=(?:Relier|Expliquer|Identifier|Décrire|Mettre|"
    r"Caractériser|Interpréter|Distinguer|Exploiter|Comparer|Définir|Calculer|Construire|"
    r"Résoudre|Modéliser|Connaître|Connaitre|Repérer|Reconnaitre|Reconnaître)\b))"
)
TECHNO_INFINITIVE_SPLIT_RE = re.compile(
    r"(?<=[a-zàâéèêëîïôùûüç0-9)])\s+(?=[A-ZÉÈÊÀÔÛÇ][a-zàâéèêëîïôùûüç]{3,}(?:er|ir|re)\b)"
)
ANGLAIS_AXE_RE = re.compile(r"^Axe\s+[1-6]\.\s+.+$")
IPA_SLASH_RE = re.compile(r"/[^/\s]{1,30}/")
CECRL_LEVEL_CELLS: frozenset[str] = frozenset({"a1", "a1+", "a2", "a2+", "b1", "b1+"})
TECHNO_GRADE_CELLS: frozenset[str] = frozenset({"5e", "4e", "3e"})

# En-têtes de sections disciplinaires dans le BO consolidé du Cycle 4 (BO n° 31 du 30/07/2020)
C4_CONSOLIDATED_HEADERS: dict[str, tuple[str, tuple[str, ...]]] = {
    "francais": ("francais", ("langues vivantes",)),
    "anglais": ("langues vivantes (etrangeres ou regionales)", ("arts plastiques",)),
    "emc": ("enseignement moral et civique", ("histoire et geographie",)),
    "histoire-geographie": ("histoire et geographie", ("physique-chimie",)),
    "physique-chimie": ("physique-chimie", ("sciences de la vie et de la terre",)),
    "svt": ("sciences de la vie et de la terre", ("technologie",)),
    "technologie": ("technologie", ("mathematiques",)),
    "mathematiques": ("mathematiques", ("education aux medias et a l'information",)),
}

# En-têtes thématiques dans le BO Sciences et technologie du Cycle 3 (BO n° 25 du 22/06/2023)
C3_SCIENCES_SECTIONS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "physique-chimie": (
        ("matiere, mouvement, energie, information",),
        (
            "le vivant, sa diversite",
            "les objets techniques au coeur",
            "la terre, une planete peuplee",
        ),
    ),
    "svt": (
        ("le vivant, sa diversite", "la terre, une planete peuplee"),
        ("matiere, mouvement, energie, information", "les objets techniques au coeur"),
    ),
}


def stem_fr(word: str) -> str:
    """Réduit un mot français normalisé (`[a-z]{4,}`) à son singulier canonique sans tronquer."""
    w = word.strip().lower()
    if len(w) >= 5 and w.endswith("eaux"):
        return w[:-1]
    if len(w) >= 5 and w.endswith("aux"):
        return w[:-3] + "al"
    if len(w) >= 5 and w.endswith(("s", "x")) and not w.endswith(("is", "us", "as", "os")):
        return w[:-1]
    return w


def extract_domain_stems(text: str) -> dict[str, str]:
    """Extrait `{racine: mot_exemple}` des termes disciplinaires porteurs d'un texte français."""
    cleaned = LATEX_CMD_CLEAN_RE.sub(" ", text)
    norm = normalize_search_text(cleaned)
    out: dict[str, str] = {}
    for match in TOKEN_ALPHA_RE.finditer(norm):
        tok = match.group(0)
        if tok in FR_PEDAGOGICAL_STOPWORDS:
            continue
        st = stem_fr(tok)
        if st in FR_PEDAGOGICAL_STOPWORDS or len(st) < 4:
            continue
        out.setdefault(st, tok)
    return out


def is_stem_matched(stem: str, corpus_stems: set[str]) -> bool:
    """Teste si `stem` figure dans `corpus_stems` (égalité exacte ou racine commune `>= 5` car.)."""
    if stem in corpus_stems:
        return True
    if len(stem) >= 5:
        p5 = stem[:5]
        return any(len(cs) >= 5 and cs[:5] == p5 for cs in corpus_stems)
    return False


def compute_stem_recall(
    target_stems: dict[str, str],
    corpus_stems: set[str],
) -> tuple[float, list[str]]:
    """Retourne `(taux_de_rappel, mots_absents)` de `target_stems` dans `corpus_stems`."""
    if not target_stems:
        return 1.0, []
    missing_words = [
        word for st, word in target_stems.items() if not is_stem_matched(st, corpus_stems)
    ]
    matched = len(target_stems) - len(missing_words)
    return matched / len(target_stems), missing_words


def split_coordinated_title_poles(title: str) -> tuple[str, str] | None:
    """Isole les deux pôles `X` et `Y` d'un titre `X et Y` (hors tête nominale partagée)."""
    base_title = re.sub(r"\([^)]*\)", "", title).strip()
    if " et " not in base_title.lower():
        return None
    parts = re.split(r"\s+et\s+", base_title, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2:
        return None
    left_raw, right_raw = parts[0].strip(), parts[1].strip()
    if re.match(r"^(?:de|du|des|d['’]|à|au|aux)\b", right_raw, flags=re.IGNORECASE):
        m_left = re.match(
            r"^.+?\b(?:de|du|des|d['’]|à|au|aux)\s+(.+)$",
            left_raw,
            flags=re.IGNORECASE,
        )
        if m_left:
            left_raw = m_left.group(1).strip()
    return left_raw, right_raw


def check_composite_title_imbalance(
    title: str,
    corpus_texts: list[str],
) -> tuple[str, str, float, float] | None:
    """Détecte un titre coordonné `X et Y` dont l'un des deux pôles est quasi absent du corpus."""
    poles = split_coordinated_title_poles(title)
    if poles is None:
        return None
    left_stems = extract_domain_stems(poles[0])
    right_stems = extract_domain_stems(poles[1])
    shared = set(left_stems) & set(right_stems)
    left_only = {k: v for k, v in left_stems.items() if k not in shared}
    right_only = {k: v for k, v in right_stems.items() if k not in shared}
    if not left_only or not right_only or not corpus_texts:
        return None

    left_hits = 0
    right_hits = 0
    for txt in corpus_texts:
        txt_stems = set(extract_domain_stems(txt))
        if any(is_stem_matched(s, txt_stems) for s in left_only):
            left_hits += 1
        if any(is_stem_matched(s, txt_stems) for s in right_only):
            right_hits += 1

    total = len(corpus_texts)
    left_ratio = left_hits / total
    right_ratio = right_hits / total
    # Signaler uniquement un déséquilibre massif (un pôle >= 60 % et l'autre <= 8 %)
    if right_ratio >= 0.60 and left_ratio <= 0.08:
        return (
            ", ".join(left_only.values()),
            ", ".join(right_only.values()),
            left_ratio,
            right_ratio,
        )
    if left_ratio >= 0.60 and right_ratio <= 0.08:
        return (
            ", ".join(right_only.values()),
            ", ".join(left_only.values()),
            right_ratio,
            left_ratio,
        )
    return None


@dataclass(slots=True)
class CurriculumAuditIssue:
    """Anomalie ou alerte de couverture détectée sur un programme `curriculum/*.yaml`."""

    severity: Literal["error", "warning"]
    code: str
    subject_key: str
    message: str
    page: int | None = None
    theme_slug: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "code": self.code,
            "subject_key": self.subject_key,
            "theme_slug": self.theme_slug,
            "page": self.page,
            "message": self.message,
        }


@dataclass(slots=True)
class ThemeResourceProbe:
    """Résultat du pré-audit de disponibilité des ressources libres d'un thème."""

    theme_path: str
    theme_slug: str
    title: str
    reperes_levels: list[str]
    published: bool
    vikidia_hits: int
    vikidia_words: int
    wikipedia_hits: int
    wikipedia_words: int
    commons_diagrams: int
    commons_photos: int
    readiness: Literal["ready", "partial_resources", "bo_gap_or_missing_grounding"]
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "theme_path": self.theme_path,
            "theme_slug": self.theme_slug,
            "title": self.title,
            "reperes_levels": list(self.reperes_levels),
            "published": self.published,
            "vikidia_hits": self.vikidia_hits,
            "vikidia_words": self.vikidia_words,
            "wikipedia_hits": self.wikipedia_hits,
            "wikipedia_words": self.wikipedia_words,
            "commons_diagrams": self.commons_diagrams,
            "commons_photos": self.commons_photos,
            "readiness": self.readiness,
            "notes": list(self.notes),
        }


@dataclass(slots=True)
class SubjectCurriculumAudit:
    """Bilan d'audit de fidélité BO et de disponibilité des ressources pour une matière."""

    curriculum_path: str
    cycle: str
    subject: str
    subject_label: str
    bo_texts_status: Literal["audited", "not_extracted"]
    bo_statements_checked: int
    bo_statements_covered: int
    themes_count: int
    issues: list[CurriculumAuditIssue] = field(default_factory=list)
    resource_probes: list[ThemeResourceProbe] = field(default_factory=list)

    @property
    def bo_recall_ratio(self) -> float | None:
        if self.bo_statements_checked == 0:
            return None
        return round(self.bo_statements_covered / self.bo_statements_checked, 3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "curriculum_path": self.curriculum_path,
            "cycle": self.cycle,
            "subject": self.subject,
            "subject_label": self.subject_label,
            "bo_texts_status": self.bo_texts_status,
            "bo_statements_checked": self.bo_statements_checked,
            "bo_statements_covered": self.bo_statements_covered,
            "bo_recall_ratio": self.bo_recall_ratio,
            "themes_count": self.themes_count,
            "issues": [i.to_dict() for i in self.issues],
            "resource_probes": [p.to_dict() for p in self.resource_probes],
        }


def _slice_pages_from_markdown(md_text: str) -> list[tuple[int, str]]:
    """Découpe un fichier Markdown issu de `sync-bo` en `[(num_page, contenu), ...]`."""
    matches = list(PAGE_SPLIT_RE.finditer(md_text))
    if not matches:
        return [(1, md_text)]
    pages: list[tuple[int, str]] = []
    for idx, m in enumerate(matches):
        page_num = int(m.group(1))
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(md_text)
        pages.append((page_num, md_text[start:end]))
    return pages


def _filter_emc_pages(cycle: str, pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Isole les pages du cycle cible dans le BO EMC 2024 (CP à Terminale, <= 50 pages)."""
    start_prefix = "cinquieme :" if cycle == "cycle-4" else "sixieme :"
    stop_marker = "lycee" if cycle == "cycle-4" else "cinquieme :"
    selected: list[tuple[int, str]] = []
    active = False
    for p_num, body in pages:
        if p_num < 2:
            continue
        lines = body.splitlines()
        norm_non_table = [
            normalize_search_text(ln)
            for ln in lines
            if ln.strip() and not ln.lstrip().startswith("|")
        ]
        if active and any(
            (n == stop_marker if stop_marker == "lycee" else n.startswith(stop_marker))
            for n in norm_non_table
        ):
            break
        if not active and any(n.startswith(start_prefix) for n in norm_non_table):
            active = True
            if cycle == "cycle-4":
                # Sur la page partagée 6e/5e, exclure le chapeau 6e et le 1er tableau 6e.
                table_hdr_idxs = [
                    idx
                    for idx, ln in enumerate(lines)
                    if ln.lstrip().startswith("|")
                    and "notions abordees" in normalize_search_text(ln)
                ]
                start_idx = next(
                    (
                        idx
                        for idx, ln in enumerate(lines)
                        if not ln.lstrip().startswith("|")
                        and normalize_search_text(ln).startswith(start_prefix)
                    ),
                    0,
                )
                if len(table_hdr_idxs) >= 2:
                    first_tbl, second_tbl = table_hdr_idxs[0], table_hdr_idxs[1]
                    kept = lines[start_idx:first_tbl] + lines[second_tbl:]
                else:
                    kept = lines[start_idx:]
                selected.append((p_num, "\n".join(kept)))
                continue
        if active:
            selected.append((p_num, body))
    return selected or pages


def _filter_anglais_pages(cycle: str, pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Isole les classes du cycle cible dans le BO Anglais 2025 (6e à 3e, <= 50 pages)."""
    start_hdr = "classe de cinquieme" if cycle == "cycle-4" else "classe de sixieme"
    stop_hdr = None if cycle == "cycle-4" else "classe de cinquieme"
    selected: list[tuple[int, str]] = []
    active = False
    for p_num, body in pages:
        if p_num < 2:
            continue
        kept_lines: list[str] = []
        for raw_ln in body.splitlines():
            n_ln = normalize_search_text(raw_ln)
            if not raw_ln.lstrip().startswith("|"):
                if n_ln == start_hdr:
                    active = True
                elif stop_hdr is not None and n_ln == stop_hdr:
                    active = False
            if active:
                kept_lines.append(raw_ln)
        if kept_lines:
            selected.append((p_num, "\n".join(kept_lines)))
    return selected or pages


def _filter_subject_pages(
    cycle: str,
    subject: str,
    pages: list[tuple[int, str]],
) -> list[tuple[int, str]]:
    """Isole la tranche disciplinaire pertinente dans un BO multi-matières ou multi-cycles."""
    if len(pages) > 50 and cycle == "cycle-4" and subject in C4_CONSOLIDATED_HEADERS:
        start_hdr, stop_hdrs = C4_CONSOLIDATED_HEADERS[subject]
        selected: list[tuple[int, str]] = []
        active = False
        for p_num, body in pages:
            top_lines = [
                normalize_search_text(ln)
                for ln in body.splitlines()[:8]
                if ln.strip()
                and not normalize_search_text(ln).startswith("d'apres le boen")
                and not normalize_search_text(ln).startswith("volet 3")
            ]
            head = top_lines[0] if top_lines else ""
            if not active and head == start_hdr:
                active = True
            elif active and head in stop_hdrs:
                break
            if active:
                selected.append((p_num, body))
        if selected:
            return selected

    if cycle == "cycle-3" and subject in C3_SCIENCES_SECTIONS:
        include_prefixes, exclude_prefixes = C3_SCIENCES_SECTIONS[subject]
        selected_c3: list[tuple[int, str]] = []
        active_c3 = False
        for p_num, body in pages:
            kept_lines: list[str] = []
            for raw_ln in body.splitlines():
                n_ln = normalize_search_text(raw_ln)
                if n_ln and len(n_ln) < 90 and not raw_ln.strip().startswith("|"):
                    if any(n_ln.startswith(pref) for pref in include_prefixes):
                        active_c3 = True
                    elif any(n_ln.startswith(pref) for pref in exclude_prefixes):
                        active_c3 = False
                if active_c3:
                    kept_lines.append(raw_ln)
            if kept_lines:
                selected_c3.append((p_num, "\n".join(kept_lines)))
        if selected_c3:
            return selected_c3

    if len(pages) <= 50 and subject == "emc":
        return _filter_emc_pages(cycle, pages)

    if len(pages) <= 50 and subject == "anglais":
        return _filter_anglais_pages(cycle, pages)

    return pages


def _append_bo_statement(
    statements: list[tuple[int, str, dict[str, str]]],
    p_num: int,
    raw_text: str,
    *,
    stem_text: str | None = None,
    min_chars: int = 40,
    min_stems: int = 5,
) -> None:
    """Nettoie un fragment BO et l'ajoute à `statements` s'il porte assez de termes métier."""
    clean_chunk = WHITESPACE_RE.sub(" ", raw_text).strip(" -•\uf0b7\uf0be\uf02d;:")
    if len(clean_chunk) < min_chars:
        return
    stems = extract_domain_stems(stem_text if stem_text is not None else clean_chunk)
    if len(stems) >= min_stems:
        statements.append((p_num, clean_chunk, stems))


def _extract_technologie_knowledge_bullets(
    pages: list[tuple[int, str]],
) -> list[tuple[int, str, dict[str, str]]]:
    """Extrait les puces `Connaissances` (hors tableaux) du BO Technologie 2024."""
    statements: list[tuple[int, str, dict[str, str]]] = []
    in_knowledge = False
    buf_page = 1
    buf_parts: list[str] = []

    def _flush() -> None:
        if buf_parts:
            _append_bo_statement(statements, buf_page, " ".join(buf_parts))
            buf_parts.clear()

    for p_num, body in pages:
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("|"):
                continue
            n_ln = normalize_search_text(line)
            if n_ln.startswith(("bulletin officiel", "ministere de l'education")):
                continue
            if n_ln in {"connaissances", "connaissances des deux autres themes a remobiliser"}:
                _flush()
                in_knowledge = True
                continue
            if n_ln.startswith(("reperes de progressivite", "liens avec le crcn")):
                _flush()
                in_knowledge = False
                continue
            if not in_knowledge:
                continue
            if line.startswith("\uf0be") or line.startswith("o "):
                _flush()
                buf_page = p_num
                buf_parts.append(line.lstrip("\uf0be ").removeprefix("o "))
            elif buf_parts and not line[0].isupper():
                buf_parts.append(line)
            else:
                _flush()
                in_knowledge = False
    _flush()
    return statements


def _extract_anglais_non_table_statements(
    pages: list[tuple[int, str]],
) -> list[tuple[int, str, dict[str, str]]]:
    """Extrait les axes culturels (`Axe 1..6`) et les règles de `Grammaire` du BO Anglais 2025."""
    statements: list[tuple[int, str, dict[str, str]]] = []
    in_grammar = False
    axe_page = 1
    axe_parts: list[str] = []
    gram_page = 1
    gram_parts: list[str] = []

    def _flush_axe() -> None:
        if axe_parts:
            _append_bo_statement(
                statements, axe_page, " ".join(axe_parts), min_chars=30, min_stems=4
            )
            axe_parts.clear()

    def _flush_gram() -> None:
        if not gram_parts:
            return
        full = WHITESPACE_RE.sub(" ", " ".join(gram_parts)).strip(" -\uf02d")
        gram_parts.clear()
        # Conserver la règle grammaticale française avant les exemples anglais illustratifs.
        head = full.split(":", 1)[0].strip() if ":" in full else full
        head_clean = re.sub(r"\([^)]*(?:/|etc\.?)[^)]*\)", "", head).strip()
        if len(extract_domain_stems(head_clean)) >= 3:
            _append_bo_statement(
                statements, gram_page, head, stem_text=head_clean, min_chars=25, min_stems=3
            )

    for p_num, body in pages:
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("|"):
                continue
            n_ln = normalize_search_text(line)
            if ANGLAIS_AXE_RE.match(line):
                _flush_axe()
                _flush_gram()
                in_grammar = False
                axe_page = p_num
                axe_parts.append(line)
                continue
            if n_ln.startswith(("objets d'etude", "reperes linguistiques", "classe de ")):
                _flush_axe()
                _flush_gram()
                in_grammar = False
                continue
            if axe_parts:
                axe_parts.append(line)
                continue
            if n_ln.startswith("grammaire "):
                _flush_gram()
                in_grammar = True
                continue
            if not in_grammar:
                continue
            if line.startswith("\uf02d"):
                _flush_gram()
                gram_page = p_num
                gram_parts.append(line.lstrip("\uf02d "))
            elif gram_parts and (
                n_ln.startswith(("le verbe", "le nom", "les pronoms", "les adverbes", "la phrase"))
            ):
                _flush_gram()
            elif gram_parts:
                gram_parts.append(line)
    _flush_axe()
    _flush_gram()
    return statements


def _extract_atomic_bo_statements(
    cycle: str,
    pages: list[tuple[int, str]],
    subject: str | None = None,
) -> list[tuple[int, str, dict[str, str]]]:
    """Extrait `[(page, énoncé_brut, stems_disciplinaires)]` depuis le BO officiel extrait."""
    statements: list[tuple[int, str, dict[str, str]]] = []
    table_mode: Literal["off", "col0", "col1", "all_cols"] = "off"
    in_phonologie = False

    for p_num, body in pages:
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line.startswith("|") or not line.endswith("|"):
                if subject == "anglais" and line:
                    n_ln = normalize_search_text(line)
                    if n_ln == "phonologie et prosodie":
                        in_phonologie = True
                    elif n_ln.startswith(("lexique en lien", "grammaire ", "classe de ")):
                        in_phonologie = False
                        table_mode = "off"
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not cells or all(set(c) <= {"-", " ", ":"} for c in cells):
                continue

            first_norm = normalize_search_text(cells[0])
            second_norm = normalize_search_text(cells[1]) if len(cells) >= 2 else ""

            if "competences travaillees" in first_norm or "domaines du socle" in second_norm:
                table_mode = "off"
                continue
            if (
                "connaissances et competences" in first_norm
                or "attendus de fin" in first_norm
                or "objectifs d'apprentissage" in first_norm
                or "reperes annuels" in first_norm
                or "demarches et contenus" in second_norm
            ):
                table_mode = (
                    "col1" if (cycle == "cycle-3" and "fin de sixieme" in second_norm) else "col0"
                )
                continue
            if "notions abordees" in first_norm and "contenus d'enseignement" in second_norm:
                table_mode = "col1"
                continue
            non_empty_norm = {normalize_search_text(c) for c in cells if c}
            if len(non_empty_norm) >= 2 and non_empty_norm <= TECHNO_GRADE_CELLS:
                table_mode = "all_cols"
                continue
            if (
                subject == "anglais"
                and in_phonologie
                and len(cells) == 1
                and first_norm in CECRL_LEVEL_CELLS
            ):
                table_mode = "col0"
                continue
            if first_norm in {"programmation", "classe de 5e", "classe de 4e", "classe de 3e"}:
                continue
            if cycle == "cycle-3" and len(cells) == 2 and cells[1] == "" and len(cells[0]) > 200:
                # Chapeau introductif narratif sur 1 colonne en Cycle 3 (avant Attendus)
                table_mode = "off"
                continue

            if table_mode == "off":
                continue

            if table_mode == "all_cols":
                seen_cells: set[str] = set()
                for cell in cells:
                    if len(cell) < 35 or cell in seen_cells:
                        continue
                    seen_cells.add(cell)
                    for part in STATEMENT_SPLIT_RE.split(cell):
                        for sub in TECHNO_INFINITIVE_SPLIT_RE.split(part):
                            _append_bo_statement(statements, p_num, sub)
                continue

            target_cell = cells[1] if (table_mode == "col1" and len(cells) >= 2) else cells[0]
            if len(target_cell) < 35:
                continue

            for chunk in STATEMENT_SPLIT_RE.split(target_cell):
                if subject == "anglais" and in_phonologie:
                    no_ipa = IPA_SLASH_RE.sub(" ", chunk)
                    head = no_ipa.split(":", 1)[0] if ":" in no_ipa else no_ipa
                    _append_bo_statement(
                        statements, p_num, chunk, stem_text=head, min_chars=25, min_stems=3
                    )
                else:
                    _append_bo_statement(statements, p_num, chunk)

    if subject == "technologie":
        statements.extend(_extract_technologie_knowledge_bullets(pages))
    elif subject == "anglais":
        statements.extend(_extract_anglais_non_table_statements(pages))

    return statements


def _select_primary_bo_markdown(
    bo_texts_dir: Path,
    manifest_docs: list[Any],
) -> list[Path]:
    """Sélectionne le(s) fichier(s) Markdown `programme` en vigueur (le plus récent si réforme)."""
    md_files = sorted(bo_texts_dir.glob("*.md"))
    if not md_files:
        return []
    if not manifest_docs or len(md_files) == 1:
        return md_files[:1]

    prog_indices = [
        (idx, doc.publication_date)
        for idx, doc in enumerate(manifest_docs, start=1)
        if getattr(doc, "doc_type", "") == "programme"
    ]
    if not prog_indices:
        return md_files[:1]

    latest_idx, _ = max(prog_indices, key=lambda item: item[1])
    prefix = f"{latest_idx:02d}-"
    matched = [p for p in md_files if p.name.startswith(prefix)]
    return matched or md_files[:1]


TITLE_SEGMENT_SPLIT_RE = re.compile(r"[,:;—–]|\s+et\s+", re.IGNORECASE)


def _build_probe_queries(theme: CurriculumTheme) -> list[str]:
    """Construit jusqu'à 3 requêtes courtes (1 à 2 mots) depuis le titre et les attendus."""
    clean_title = re.sub(r"\([^)]*\)", "", theme.title).strip()
    queries: list[str] = []
    seen_q: set[str] = set()
    for seg in TITLE_SEGMENT_SPLIT_RE.split(clean_title):
        seg_words = list(extract_domain_stems(seg).values())[:2]
        if seg_words:
            q_str = " ".join(seg_words)
            if q_str not in seen_q:
                seen_q.add(q_str)
                queries.append(q_str)
        if len(queries) >= 3:
            break
    if not queries:
        fallback = list(extract_domain_stems(clean_title).values())[:2]
        queries.append(" ".join(fallback) if fallback else clean_title)
    if len(queries) < 3:
        title_stems = set(extract_domain_stems(clean_title))
        att_stems = extract_domain_stems(" ".join(theme.attendus_bo))
        extra_words = [w for st, w in att_stems.items() if st not in title_stems][:2]
        if extra_words:
            q_extra = " ".join(extra_words)
            if q_extra not in seen_q:
                queries.append(q_extra)
    return queries


def _probe_single_theme_resources(
    repo_root: Path,
    cycle: str,
    subject: str,
    theme: CurriculumTheme,
    sources: SourcesPolicy,
    has_bo_issue: bool,
) -> ThemeResourceProbe:
    theme_rel = f"content/{cycle}/{subject}/{theme.theme_slug}"
    t_dir = repo_root / "content" / cycle / subject / theme.theme_slug
    published = t_dir.is_dir() and all((t_dir / fn).is_file() for fn in REQUIRED_THEME_FILENAMES)

    queries = _build_probe_queries(theme)
    viki_by_url: dict[str, int] = {}
    wiki_by_url: dict[str, int] = {}
    commons_by_title: dict[str, str] = {}

    for q in queries:
        for hit in search_grounding(q, sources, domain="fr.vikidia.org", limit=5):
            viki_by_url.setdefault(hit.url, hit.wordcount)
        for hit in search_grounding(q, sources, domain="fr.wikipedia.org", limit=5):
            wiki_by_url.setdefault(hit.url, hit.wordcount)

    for q in queries[:2]:
        for cand in search_commons(q, sources, limit=6):
            commons_by_title.setdefault(cand.commons_title, cand.mime)

    vikidia_hits = len(viki_by_url)
    vikidia_words = sum(viki_by_url.values())
    wikipedia_hits = len(wiki_by_url)
    wikipedia_words = sum(wiki_by_url.values())
    commons_diagrams = sum(
        1 for mime in commons_by_title.values() if mime in {"image/svg+xml", "image/png"}
    )
    commons_photos = len(commons_by_title) - commons_diagrams

    notes: list[str] = []
    if has_bo_issue:
        notes.append("alerte de découpage BO sur ce thème")
    if vikidia_hits == 0 or vikidia_words < 150:
        notes.append("couverture Vikidia absente ou très courte (repli Wikipédia --section requis)")
    if wikipedia_hits == 0 and vikidia_hits == 0:
        notes.append("aucun article MediaWiki trouvé pour ce titre")
    if commons_diagrams == 0:
        notes.append(
            "aucun schéma SVG/PNG libre détecté sur Wikimedia Commons (MISSING_COMMONS_DIAGRAMS)"
        )

    readiness: Literal["ready", "partial_resources", "bo_gap_or_missing_grounding"]
    if has_bo_issue or (vikidia_words + wikipedia_words < 250):
        readiness = "bo_gap_or_missing_grounding"
    elif vikidia_words < 150 or commons_diagrams == 0:
        readiness = "partial_resources"
    else:
        readiness = "ready"

    return ThemeResourceProbe(
        theme_path=theme_rel,
        theme_slug=theme.theme_slug,
        title=theme.title,
        reperes_levels=list(theme.reperes_levels),
        published=published,
        vikidia_hits=vikidia_hits,
        vikidia_words=vikidia_words,
        wikipedia_hits=wikipedia_hits,
        wikipedia_words=wikipedia_words,
        commons_diagrams=commons_diagrams,
        commons_photos=commons_photos,
        readiness=readiness,
        notes=notes,
    )


def audit_curricula(
    repo_root: Path,
    *,
    cycle: str | None = None,
    subject: str | None = None,
    grade: str | None = None,
    missing_only: bool = False,
    probe_resources: bool = False,
    sources: SourcesPolicy | None = None,
) -> list[SubjectCurriculumAudit]:
    """Audite la fidélité au BO des `curriculum/*.yaml` et sonde leurs ressources."""
    if cycle is not None and cycle not in CYCLE_CODE_MAP:
        raise OsaraiError(f"`--cycle` invalide : {cycle!r}.", ExitCode.VALIDATION_ERROR)
    if subject is not None and subject not in SUBJECT_CODE_MAP:
        raise OsaraiError(f"`--subject` invalide : {subject!r}.", ExitCode.VALIDATION_ERROR)
    if grade is not None and grade not in GRADE_ORDER:
        raise OsaraiError(f"`--grade` invalide : {grade!r}.", ExitCode.VALIDATION_ERROR)

    if grade is not None:
        grade_cycle = next(c for c, gs in CYCLE_GRADES.items() if grade in gs)
        if cycle is not None and cycle != grade_cycle:
            raise OsaraiError(
                f"Le niveau `{grade}` appartient à `{grade_cycle}` (incompatible avec `{cycle}`).",
                ExitCode.VALIDATION_ERROR,
            )
        target_cycles = [grade_cycle]
    elif cycle is not None:
        target_cycles = [cycle]
    else:
        target_cycles = list(CYCLE_CODE_MAP)

    manifest_map: dict[tuple[str, str], list[Any]] = {}
    manifest_path = repo_root / "curriculum" / "sources" / "bo_manifest.yaml"
    if manifest_path.is_file():
        raw_man = load_yaml_with_lines(manifest_path)
        try:
            man = BoManifest.model_validate(raw_man)
        except ValidationError as exc:
            raise OsaraiError(
                f"`bo_manifest.yaml` invalide : {exc}",
                ExitCode.VALIDATION_ERROR,
            ) from exc
        for b_entry in man.subjects:
            manifest_map[(b_entry.cycle, b_entry.subject)] = list(b_entry.documents)

    results: list[SubjectCurriculumAudit] = []
    for cyc in target_cycles:
        for subj in EXPECTED_SUBJECTS_BY_CYCLE[cyc]:  # type: ignore[index]
            if subject is not None and subj != subject:
                continue
            curr_path = repo_root / "curriculum" / cyc / f"{subj}.yaml"
            if not curr_path.is_file():
                continue

            curr_rel = f"curriculum/{cyc}/{subj}.yaml"
            subj_key = f"{cyc}/{subj}"
            raw_curr = load_yaml_with_lines(curr_path)
            try:
                curr = CurriculumFile.model_validate(raw_curr)
            except ValidationError as exc:
                raise OsaraiError(
                    f"`{curr_rel}` invalide : {exc}",
                    ExitCode.VALIDATION_ERROR,
                ) from exc

            issues: list[CurriculumAuditIssue] = []
            man_docs = manifest_map.get((cyc, subj), [])
            doc_types = {d.doc_type for d in man_docs}
            if "programme" not in doc_types:
                issues.append(
                    CurriculumAuditIssue(
                        severity="warning",
                        code="MISSING_BO_PROGRAMME_DOC",
                        subject_key=subj_key,
                        message=(
                            f"`bo_manifest.yaml` ne déclare aucun PDF `doc_type: programme` "
                            f"pour `{subj_key}`."
                        ),
                    )
                )
            elif cyc == "cycle-4":
                latest_prog_year = max(d.publication_date.year for d in man_docs)
                if latest_prog_year < 2024 and not ({"reperes", "ressource"} & doc_types):
                    issues.append(
                        CurriculumAuditIssue(
                            severity="warning",
                            code="MISSING_REPERES_DOC",
                            subject_key=subj_key,
                            message=(
                                f"`{subj_key}` ne possède ni document `reperes` ni `ressource` "
                                "dans `bo_manifest.yaml` pour étayer la répartition 5e/4e/3e."
                            ),
                        )
                    )
                res_docs = [d for d in man_docs if d.doc_type == "ressource"]
                macros = sorted({t.macro_theme_bo for t in curr.themes})
                if res_docs and len(macros) >= 2:
                    res_titles_norm = " ".join(normalize_search_text(d.title) for d in res_docs)
                    covered_macros = [
                        m
                        for m in macros
                        if normalize_search_text(m) in res_titles_norm
                        or any(
                            len(st) >= 5 and st in res_titles_norm for st in extract_domain_stems(m)
                        )
                    ]
                    if 0 < len(covered_macros) < len(macros):
                        uncovered_m = [m for m in macros if m not in covered_macros]
                        issues.append(
                            CurriculumAuditIssue(
                                severity="warning",
                                code="PARTIAL_BO_RESOURCES_WARNING",
                                subject_key=subj_key,
                                message=(
                                    f"Documents `ressource` partiels dans `bo_manifest.yaml` : "
                                    f"couvrent {covered_macros}, mais pas {uncovered_m}."
                                ),
                            )
                        )

            # Contrôles structurels et détection de thèmes composites sur `curr.themes`
            flagged_theme_slugs: set[str] = set()
            if cyc == "cycle-4":
                for expected_g in CYCLE_GRADES["cycle-4"]:
                    if not any(expected_g in th.reperes_levels for th in curr.themes):
                        issues.append(
                            CurriculumAuditIssue(
                                severity="warning",
                                code="EMPTY_GRADE_IN_CURRICULUM",
                                subject_key=subj_key,
                                message=f"Aucun thème ne cible `{expected_g}` dans `{curr_rel}`.",
                            )
                        )

            curr_slugs = {t.theme_slug for t in curr.themes}
            for th in curr.themes:
                if cyc == "cycle-4" and subj in CYCLE_PROGRESSION_SUBJECTS:
                    other_slugs = curr_slugs - {th.theme_slug}
                    for excl in th.scope_exclusions:
                        cites_sibling_slug = any(slug in excl for slug in other_slugs)
                        if (
                            INTRA_CYCLE_EXCLUSION_RE.search(excl)
                            and not LYCEE_BOUNDARY_RE.search(excl)
                            and not cites_sibling_slug
                        ):
                            issues.append(
                                CurriculumAuditIssue(
                                    severity="warning",
                                    code="INTRA_CYCLE_EXCLUSION_WARNING",
                                    subject_key=subj_key,
                                    theme_slug=th.theme_slug,
                                    message=(
                                        f"Exclusion intra-cycle suspecte sur `{th.theme_slug}` "
                                        f"(matière à progression libre de Cycle 4) : « {excl} ». "
                                        "Ne censurez pas un attendu classique de contrôle par "
                                        "année ; réservez `scope_exclusions` au Lycée, aux limites "
                                        "explicites du BO ou citez explicitement le `theme_slug` "
                                        "du chapitre dédié."
                                    ),
                                )
                            )
                imbalance = check_composite_title_imbalance(th.title, th.attendus_bo)
                if imbalance is not None:
                    weak_pole, strong_pole, w_ratio, s_ratio = imbalance
                    flagged_theme_slugs.add(th.theme_slug)
                    issues.append(
                        CurriculumAuditIssue(
                            severity="warning",
                            code="COMPOSITE_THEME_WARNING",
                            subject_key=subj_key,
                            theme_slug=th.theme_slug,
                            message=(
                                f"Titre composite déséquilibré sur `{th.theme_slug}` : le pôle "
                                f"`{weak_pole}` n'apparaît que dans {w_ratio * 100:.0f} % des "
                                f"`attendus_bo` contre {s_ratio * 100:.0f} % pour `{strong_pole}` "
                                "(envisagez un thème dédié)."
                            ),
                        )
                    )
                elif len(th.attendus_bo) >= 6:
                    flagged_theme_slugs.add(th.theme_slug)
                    issues.append(
                        CurriculumAuditIssue(
                            severity="warning",
                            code="OVERLOADED_THEME_WARNING",
                            subject_key=subj_key,
                            theme_slug=th.theme_slug,
                            message=(
                                f"`{th.theme_slug}` concentre {len(th.attendus_bo)} `attendus_bo` "
                                "(>= 6) : vérifiez s'il regroupe deux chapitres distincts."
                            ),
                        )
                    )

            # Confrontation lexicale aux tableaux du BO extrait dans `.osarai_tmp/bo_texts/`
            bo_texts_dir = repo_root / ".osarai_tmp" / "bo_texts" / f"{cyc}-{subj}"
            primary_mds = _select_primary_bo_markdown(bo_texts_dir, man_docs)
            bo_checked = 0
            bo_covered = 0
            bo_status: Literal["audited", "not_extracted"] = "not_extracted"

            if not primary_mds:
                issues.append(
                    CurriculumAuditIssue(
                        severity="warning",
                        code="BO_TEXTS_NOT_EXTRACTED",
                        subject_key=subj_key,
                        message=(
                            f"Textes BO absents de `.osarai_tmp/bo_texts/{cyc}-{subj}/` ; "
                            f"lancez `uv run osarai sync-bo --cycle {cyc} --subject {subj}` "
                            "pour activer l'audit lexical ligne à ligne du PDF officiel."
                        ),
                    )
                )
            else:
                bo_status = "audited"
                per_theme_stems = [
                    set(
                        extract_domain_stems(
                            f"{t.title} {' '.join(t.attendus_bo)} {' '.join(t.scope_exclusions)}"
                        )
                    )
                    for t in curr.themes
                ]
                global_stems: set[str] = set().union(*per_theme_stems) if per_theme_stems else set()

                for md_path in primary_mds:
                    pages = _slice_pages_from_markdown(md_path.read_text(encoding="utf-8"))
                    subj_pages = _filter_subject_pages(cyc, subj, pages)
                    statements = _extract_atomic_bo_statements(cyc, subj_pages, subject=subj)
                    for p_num, raw_stmt, stmt_stems in statements:
                        bo_checked += 1
                        # Un énoncé du BO doit être couvert par un thème (>= 40 %)
                        # ou globalement (>= 55 %) sur une progression spiralaire
                        best_theme_recall = max(
                            (compute_stem_recall(stmt_stems, ts)[0] for ts in per_theme_stems),
                            default=0.0,
                        )
                        global_recall, missing_words = compute_stem_recall(stmt_stems, global_stems)
                        if best_theme_recall >= 0.40 or global_recall >= 0.55:
                            bo_covered += 1
                        else:
                            preview = raw_stmt[:135] + "…" if len(raw_stmt) > 135 else raw_stmt
                            issues.append(
                                CurriculumAuditIssue(
                                    severity="warning",
                                    code="BO_STATEMENT_LOW_COVERAGE",
                                    subject_key=subj_key,
                                    page=p_num,
                                    message=(
                                        f"Énoncé BO p.{p_num} faiblement couvert "
                                        f"(meilleur thème : {best_theme_recall * 100:.0f} %, "
                                        f"global : {global_recall * 100:.0f} %, termes absents : "
                                        f"{', '.join(missing_words[:6])}) : « {preview} »"
                                    ),
                                )
                            )

            probes: list[ThemeResourceProbe] = []
            if probe_resources:
                if sources is None:
                    raise OsaraiError(
                        "`SourcesPolicy` requis pour `--probe-resources`.",
                        ExitCode.VALIDATION_ERROR,
                    )
                for th in curr.themes:
                    if grade is not None and grade not in th.reperes_levels:
                        continue
                    t_dir = repo_root / "content" / cyc / subj / th.theme_slug
                    is_pub = t_dir.is_dir() and all(
                        (t_dir / fn).is_file() for fn in REQUIRED_THEME_FILENAMES
                    )
                    if missing_only and is_pub:
                        continue
                    probes.append(
                        _probe_single_theme_resources(
                            repo_root=repo_root,
                            cycle=cyc,
                            subject=subj,
                            theme=th,
                            sources=sources,
                            has_bo_issue=(th.theme_slug in flagged_theme_slugs),
                        )
                    )

            results.append(
                SubjectCurriculumAudit(
                    curriculum_path=curr_rel,
                    cycle=cyc,
                    subject=subj,
                    subject_label=curr.subject_label,
                    bo_texts_status=bo_status,
                    bo_statements_checked=bo_checked,
                    bo_statements_covered=bo_covered,
                    themes_count=len(curr.themes),
                    issues=issues,
                    resource_probes=probes,
                )
            )

    return results
