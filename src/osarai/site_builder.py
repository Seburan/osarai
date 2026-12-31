"""Compilateur du portail web statique Osarai (`Jinja2` + `markdown-it-py` + KaTeX local)."""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from mdit_py_plugins.texmath import texmath_plugin

from osarai import ExitCode, OsaraiError, __version__
from osarai.schemas import (
    CYCLE_GRADES,
    GRADE_ORDER,
    WHITESPACE_RE,
    AssetsFile,
    CurriculumFile,
    CurriculumTheme,
    Flashcard,
    FlashcardsFile,
    QuizFile,
    ResourcesFile,
    SourcesPolicy,
    ThemeMeta,
    normalize_search_text,
    parse_cloze_tokens,
)
from osarai.yaml_io import (
    card_canonical_fields,
    compute_content_hash,
    load_yaml,
    quiz_canonical_fields,
)

PACKAGE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = PACKAGE_DIR / "templates"
WEB_ASSETS_DIR = PACKAGE_DIR / "web_assets"
DEFAULT_REPO_URL = "https://github.com/Seburan/osarai"

REQUIRED_THEME_FILENAMES: tuple[str, ...] = (
    "meta.yaml",
    "assets.yaml",
    "summary.md",
    "flashcards.yaml",
    "quiz.yaml",
    "resources.yaml",
)

GRADE_LABELS: dict[str, str] = {
    "6eme": "6ème",
    "5eme": "5ème",
    "4eme": "4ème",
    "3eme": "3ème",
}

CYCLE_LABELS: dict[str, str] = {
    "cycle-3": "Cycle 3 (6ème)",
    "cycle-4": "Cycle 4 (5ème, 4ème, 3ème)",
}

GUIDE_PAGES_SPEC: tuple[dict[str, str], ...] = (
    {
        "slug": "index",
        "filename": "index.md",
        "nav_label": "Présentation",
        "url": "/guide/",
        "eyebrow": "Documentation utilisateur",
        "default_title": "Guide d'utilisation d'Osarai",
        "description": (
            "Découvrir Osarai et choisir votre parcours de prise en main : "
            "Élève, Parent ou Enseignant."
        ),
    },
    {
        "slug": "eleve",
        "filename": "eleve.md",
        "nav_label": "Parcours Élève",
        "url": "/guide/eleve/",
        "eyebrow": "Parcours Élève",
        "card_tag": "Collégien · 6ème à 3ème",
        "default_title": "Guide Élève — Réviser efficacement ses contrôles",
        "description": (
            "Choisir sa classe, utiliser les fiches de cours, les cartes mémoire, "
            "les QCM corrigés, les raccourcis clavier et la Web App mobile."
        ),
    },
    {
        "slug": "parent",
        "filename": "parent.md",
        "nav_label": "Parcours Parent",
        "url": "/guide/parent/",
        "eyebrow": "Parcours Parent",
        "card_tag": "Famille · Vie privée & sauvegarde",
        "default_title": "Guide Parent — Vie privée, sauvegarde et suivi des révisions",
        "description": (
            "Comprendre le fonctionnement sans compte ni cookie, sauvegarder la progression "
            "(notamment sur iPad/Safari) et transmettre un signalement d'erreur."
        ),
    },
    {
        "slug": "enseignant",
        "filename": "enseignant.md",
        "nav_label": "Parcours Enseignant",
        "url": "/guide/enseignant/",
        "eyebrow": "Parcours Enseignant",
        "card_tag": "Classe · BO & licence libre",
        "default_title": "Guide Enseignant — Programmes officiels, partage et réutilisation libre",
        "description": (
            "Alignement Bulletin Officiel, partage de liens directs sur ENT/Pronote "
            "et droits de réutilisation libre sous licence CC BY-SA 4.0."
        ),
    },
)

GUIDE_LEADING_H1_RE = re.compile(r"^\s*#\s+(.+?)\s*(?:\r?\n|$)")
EXTERNAL_LINK_RE = re.compile(r'<a\s+href="(https?://[^"]+)">')

SUMMARY_BOLD_TERM_RE = re.compile(r"\*\*([^*]{2,80})\*\*")
SUMMARY_SUBHEADING_RE = re.compile(r"^#{3,4}\s+(.+)$", re.MULTILINE)
SUMMARY_IMAGE_ALT_RE = re.compile(r"!\[([^\]]+)\]\(assets/")
MARKDOWN_ASSET_URL_RE = re.compile(r"\(assets/[^)]+\)")
LATEX_COMMAND_RE = re.compile(r"\\[a-zA-Z]+")
SEARCH_WORD_RE = re.compile(r"[a-z0-9]{2,}")
SEARCH_MAX_CHARS = 2400

FRENCH_SEARCH_STOPWORDS: frozenset[str] = frozenset(
    {
        "au",
        "aussi",
        "autre",
        "autres",
        "aux",
        "avec",
        "avoir",
        "bien",
        "car",
        "ce",
        "ces",
        "cet",
        "cette",
        "chez",
        "comme",
        "dans",
        "de",
        "des",
        "donc",
        "dont",
        "du",
        "elle",
        "elles",
        "en",
        "entre",
        "est",
        "et",
        "ete",
        "etre",
        "fait",
        "font",
        "il",
        "ils",
        "la",
        "le",
        "les",
        "leur",
        "leurs",
        "lors",
        "mais",
        "meme",
        "memes",
        "moins",
        "ne",
        "ni",
        "non",
        "nous",
        "on",
        "ont",
        "ou",
        "oui",
        "par",
        "pas",
        "peut",
        "peuvent",
        "plus",
        "pour",
        "puis",
        "que",
        "qui",
        "quoi",
        "sa",
        "sans",
        "se",
        "ses",
        "son",
        "sont",
        "sous",
        "sur",
        "tous",
        "tout",
        "toute",
        "toutes",
        "tres",
        "un",
        "une",
        "vers",
        "vous",
    }
)


@dataclass(frozen=True)
class BuildSummary:
    """Bilan d'exécution de `build_site`."""

    output_dir: str
    base_url: str
    repo_url: str
    build_sha: str
    subjects_count: int
    themes_count: int
    search_entries_count: int
    curriculum_themes_count: int = 0
    guide_pages_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_dir": self.output_dir,
            "base_url": self.base_url,
            "repo_url": self.repo_url,
            "build_sha": self.build_sha,
            "subjects_count": self.subjects_count,
            "themes_count": self.themes_count,
            "curriculum_themes_count": self.curriculum_themes_count,
            "search_entries_count": self.search_entries_count,
            "guide_pages_count": self.guide_pages_count,
        }


def normalize_base_url(base_url: str) -> str:
    """Normalise `--base-url` (`""` pour `""` ou `"/"`, sinon `"/<chemin>"` sans `/` final)."""
    stripped = base_url.strip()
    if not stripped or stripped == "/":
        return ""
    return "/" + stripped.strip("/")


def resolve_repo_url(repo_root: Path, explicit_repo_url: str | None) -> str:
    """Résout l'URL du dépôt GitHub depuis `--repo-url` ou `pyproject.toml`."""
    if explicit_repo_url and explicit_repo_url.strip():
        return explicit_repo_url.strip().rstrip("/")

    pyproject_path = repo_root / "pyproject.toml"
    if pyproject_path.is_file():
        try:
            with pyproject_path.open("rb") as handle:
                data = tomllib.load(handle)
            repo = data.get("project", {}).get("urls", {}).get("Repository")
            if isinstance(repo, str) and repo.strip():
                return repo.strip().rstrip("/")
        except (OSError, tomllib.TOMLDecodeError):
            pass
    return DEFAULT_REPO_URL


def resolve_build_sha(repo_root: Path) -> str:
    """Retourne le SHA court Git (`8` hex) de `HEAD` ou `'dev'` hors dépôt Git."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--short=8", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    sha = proc.stdout.strip()
    if proc.returncode == 0 and sha:
        return sha
    return "dev"


def create_markdown_renderer() -> MarkdownIt:
    """Configure `markdown-it-py` (`html=False`) et `texmath` pour `\\(...\\)` / `\\[...\\]`."""
    md = (
        MarkdownIt("commonmark", {"html": False, "typographer": False})
        .enable("table")
        .use(texmath_plugin, delimiters="brackets")
    )

    def _render_math_inline(
        _self: Any, tokens: list[Any], idx: int, _options: Any, _env: Any
    ) -> str:
        escaped = html.escape(tokens[idx].content, quote=True)
        return f"\\({escaped}\\)"

    def _render_math_block(
        _self: Any, tokens: list[Any], idx: int, _options: Any, _env: Any
    ) -> str:
        escaped = html.escape(tokens[idx].content, quote=True)
        return f'<div class="math-block">\\[{escaped}\\]</div>\n'

    def _render_math_block_eqno(
        _self: Any, tokens: list[Any], idx: int, _options: Any, _env: Any
    ) -> str:
        escaped = html.escape(tokens[idx].content, quote=True)
        info = html.escape(tokens[idx].info or "", quote=True)
        return (
            f'<div class="math-block">\\[{escaped}\\] '
            f'<span class="math-eqno">({info})</span></div>\n'
        )

    md.add_render_rule("math_inline", _render_math_inline)
    md.add_render_rule("math_block", _render_math_block)
    md.add_render_rule("math_block_eqno", _render_math_block_eqno)
    return md


def expand_flashcard_for_web(
    card: Flashcard,
    md: MarkdownIt,
) -> list[dict[str, Any]]:
    """Déplie une carte (`basic` -> 1 item, `cloze` à `K` indices -> `#c1..#cK`)."""
    if not card.id:
        raise OsaraiError(
            "Toutes les cartes mémoire doivent posséder un `id` avant `build-site` "
            "(exécutez `uv run osarai assign-ids`).",
            ExitCode.VALIDATION_ERROR,
        )

    card_json = card.model_dump(mode="json")
    explanation_html = md.renderInline(card.explanation) if card.explanation else None

    if card.type == "basic":
        c_hash = compute_content_hash(card_canonical_fields(card_json, active_cloze_index=None))
        return [
            {
                "item_id": card.id,
                "parent_id": card.id,
                "concept_id": card.concept_id,
                "reperes_level": card.reperes_level,
                "priority": card.priority,
                "type": "basic",
                "content_hash": c_hash,
                "front_html": md.renderInline(card.front),
                "back_html": md.renderInline(card.back),
                "explanation_html": explanation_html,
                "asset_id": card.asset_id,
                "asset_role": card.asset_role,
                "occlusions": card_json["occlusions"],
            }
        ]

    tokens = parse_cloze_tokens(card.front)
    distinct_indices = sorted({tok.index for tok in tokens})
    expanded: list[dict[str, Any]] = []

    for active_k in distinct_indices:
        front_parts: list[str] = []
        back_parts: list[str] = []
        cursor = 0

        for tok in tokens:
            outside_raw = card.front[cursor : tok.start]
            if outside_raw:
                outside_rendered = md.renderInline(outside_raw)
                front_parts.append(outside_rendered)
                back_parts.append(outside_rendered)

            answer_rendered = md.renderInline(tok.answer.strip())
            if tok.index == active_k:
                if tok.hint is not None and tok.hint.strip():
                    hint_rendered = md.renderInline(tok.hint.strip())
                    front_parts.append(
                        f'<span class="cloze-blank">… '
                        f'<span class="cloze-hint">({hint_rendered})</span></span>'
                    )
                else:
                    front_parts.append('<span class="cloze-blank">[…]</span>')
                back_parts.append(f'<strong class="cloze-answer">{answer_rendered}</strong>')
            else:
                front_parts.append(answer_rendered)
                back_parts.append(answer_rendered)

            cursor = tok.end

        tail_raw = card.front[cursor:]
        if tail_raw:
            tail_rendered = md.renderInline(tail_raw)
            front_parts.append(tail_rendered)
            back_parts.append(tail_rendered)

        c_hash = compute_content_hash(card_canonical_fields(card_json, active_cloze_index=active_k))
        expanded.append(
            {
                "item_id": f"{card.id}#c{active_k}",
                "parent_id": card.id,
                "concept_id": card.concept_id,
                "reperes_level": card.reperes_level,
                "priority": card.priority,
                "type": "cloze",
                "active_cloze_index": active_k,
                "content_hash": c_hash,
                "front_html": "".join(front_parts),
                "back_html": "".join(back_parts),
                "explanation_html": explanation_html,
                "asset_id": card.asset_id,
                "asset_role": card.asset_role,
                "occlusions": card_json["occlusions"],
            }
        )

    return expanded


def _enhance_summary_images(
    summary_html: str, assets_by_filename: dict[str, dict[str, Any]]
) -> str:
    """Encapsule les images locales de `summary.md` dans `.asset-container` avec crédit TASL."""
    img_tag_re = re.compile(r'<img\s+src="assets/([^"]+)"\s+alt="([^"]*)"\s*/?>')

    def _replace(match: re.Match[str]) -> str:
        fname = html.unescape(match.group(1))
        alt_escaped = match.group(2)
        asset = assets_by_filename.get(fname)
        if asset is None:
            return match.group(0)
        w = int(asset["width"])
        h = int(asset["height"])
        title_esc = html.escape(str(asset["title"]))
        author_esc = html.escape(str(asset["author"]))
        src_url_esc = html.escape(str(asset["source_url"]))
        lic_spdx_esc = html.escape(str(asset["license_spdx"]))
        lic_url_esc = html.escape(str(asset["license_url"]))
        mod_esc = html.escape(str(asset["modifications_note"]))
        fname_esc = html.escape(fname)
        return (
            f'<figure class="summary-figure">'
            f'<div class="asset-stage">'
            f'<div class="asset-container" style="--asset-w: {w}; --asset-h: {h};">'
            f'<img src="assets/{fname_esc}" alt="{alt_escaped}" '
            f'width="{w}" height="{h}" loading="lazy">'
            f"</div>"
            f'<button type="button" class="btn-zoom-asset" '
            f'aria-label="Agrandir le schéma : {title_esc}">Agrandir le schéma</button>'
            f"</div>"
            f'<figcaption class="asset-caption">'
            f"<strong>{title_esc}</strong> — Auteur : {author_esc} · "
            f'<a href="{src_url_esc}" target="_blank" rel="noopener noreferrer">'
            f"Source Wikimedia</a> · "
            f'Licence <a href="{lic_url_esc}" target="_blank" rel="noopener noreferrer">'
            f"{lic_spdx_esc}</a> ({mod_esc})"
            f"</figcaption>"
            f"</figure>"
        )

    return img_tag_re.sub(_replace, summary_html)


def _enhance_summary_tables(
    summary_html: str,
    *,
    region_label: str = "Tableau récapitulatif du cours",
) -> str:
    """Ajoute `scope="col"` aux en-têtes et encapsule les tableaux pour le scroll mobile."""
    thead_re = re.compile(r"<thead>[\s\S]*?</thead>")
    th_re = re.compile(r"<th(?![^>]*\bscope=)(\s+[^>]*?)?>")
    table_re = re.compile(r"<table>[\s\S]*?</table>")
    safe_label = html.escape(region_label, quote=True)

    def _scope_thead(match: re.Match[str]) -> str:
        return th_re.sub(lambda m: f'<th scope="col"{m.group(1) or ""}>', match.group(0))

    with_scopes = thead_re.sub(_scope_thead, summary_html)
    return table_re.sub(
        lambda m: (
            f'<div class="table-wrapper" tabindex="0" role="region" '
            f'aria-label="{safe_label}">{m.group(0)}</div>'
        ),
        with_scopes,
    )


_SUPERSCRIPT_MAP = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ")
_SUBSCRIPT_MAP = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")

_LATEX_SYMBOL_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    (r"\Longleftrightarrow", "⇔"),
    (r"\Longrightarrow", "⇒"),
    (r"\longrightarrow", "→"),
    (r"\rightarrow", "→"),
    (r"\leqslant", "≤"),
    (r"\geqslant", "≥"),
    (r"\approx", "≈"),
    (r"\equiv", "≡"),
    (r"\times", "×"),
    (r"\cdot", "·"),
    (r"\qquad", " "),
    (r"\quad", " "),
    (r"\left", ""),
    (r"\right", ""),
    (r"\notin", "∉"),
    (r"\parallel", "∥"),
    (r"\perp", "⊥"),
    (r"\infty", "∞"),
    (r"\ldots", "…"),
    (r"\dots", "…"),
    (r"\alpha", "α"),
    (r"\beta", "β"),
    (r"\gamma", "γ"),
    (r"\Delta", "Δ"),
    (r"\Omega", "Ω"),
    (r"\degree", "°"),
    (r"\iff", "⇔"),
    (r"\div", "÷"),
    (r"\neq", "≠"),
    (r"\ne", "≠"),
    (r"\le", "≤"),
    (r"\ge", "≥"),
    (r"\pm", "±"),
    (r"\to", "→"),
    (r"\in", "∈"),
    (r"\pi", "π"),
    (r"\mu", "μ"),
)


def _replace_frac(expr: str) -> str:
    """Convertit les commandes `\\frac{num}{den}` (y compris imbriquées) en `num/den`."""
    while r"\frac{" in expr:
        idx = expr.find(r"\frac{")
        pos = idx + len(r"\frac")
        args: list[str] = []
        valid = True
        for _ in range(2):
            if pos >= len(expr) or expr[pos] != "{":
                valid = False
                break
            depth = 0
            start = pos + 1
            while pos < len(expr):
                ch = expr[pos]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        args.append(expr[start:pos])
                        pos += 1
                        break
                pos += 1
            else:
                valid = False
                break
        if not valid or len(args) != 2:
            break
        expr = f"{expr[:idx]}{args[0]}/{args[1]}{expr[pos:]}"
    return expr


def _latex_to_plain_text(expr: str) -> str:
    """Convertit une formule LaTeX en texte Unicode lisible pour les aperçus et métadonnées."""
    out = expr
    out = out.replace("{,}", ",")
    out = _replace_frac(out)
    # Déplier les wrappers textuels et d'accentuation (`\text`, `\widehat`, `\mathcal`...)
    wrapper_re = re.compile(
        r"\\(?:text|mathrm|mathbf|mathit|mathcal|operatorname|widehat|hat|overline|vec)\{([^{}]*)\}"
    )
    for _ in range(4):
        updated = wrapper_re.sub(r"\1", out)
        if updated == out:
            break
        out = updated
    out = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", out)
    # Degrés (`^\circ` / `^{\circ}`) et espaces fines / échappements
    out = re.sub(r"\^\{\\circ\}|\^\\circ\b", "°", out)
    out = out.replace(r"\%", "%").replace(r"\_", "_")
    out = re.sub(r"\\[,;:! ]", " ", out)
    for token, replacement in _LATEX_SYMBOL_REPLACEMENTS:
        out = re.sub(rf"{re.escape(token)}(?![A-Za-z])", replacement, out)
    # Exposants et indices simples en Unicode (`a^2` -> `a²`, `CO_2` -> `CO₂`)
    out = re.sub(
        r"\^(?:\{([0-9+\-n]+)\}|([0-9n]))",
        lambda m: (m.group(1) or m.group(2)).translate(_SUPERSCRIPT_MAP),
        out,
    )
    out = re.sub(
        r"_(?:\{([0-9+\-]+)\}|([0-9]))",
        lambda m: (m.group(1) or m.group(2)).translate(_SUBSCRIPT_MAP),
        out,
    )
    # Retirer toute commande LaTeX résiduelle ou accolade de regroupement
    out = re.sub(r"\\[A-Za-z]+", "", out)
    out = out.replace("{", "").replace("}", "")
    return WHITESPACE_RE.sub(" ", out).strip()


def _extract_summary_description(summary_md: str, fallback_title: str) -> str:
    # Retirer les blocs mathématiques d'affichage multi-lignes `\[ ... \]` avant extraction
    without_display_math = re.sub(r"\\\[[\s\S]*?\\\]", "", summary_md)
    lines: list[str] = []
    for raw_line in without_display_math.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(("#", "![", "|", "-", "---", ">")):
            continue
        # Convertir les formules en ligne `\(...\)` en texte Unicode lisible
        cleaned = re.sub(
            r"\\\(([\s\S]*?)\\\)",
            lambda m: _latex_to_plain_text(m.group(1)),
            stripped,
        )
        cleaned = re.sub(r"\*\*|\*|`|\\\(|\\\)|\\\[|\\\]", "", cleaned)
        cleaned = WHITESPACE_RE.sub(" ", cleaned).strip()
        if not cleaned:
            continue
        lines.append(cleaned)
        if len(" ".join(lines)) >= 175:
            break
    joined = WHITESPACE_RE.sub(" ", " ".join(lines)).strip()
    if not joined:
        return f"Fiche de synthèse, cartes mémoire et QCM corrigés : {fallback_title}."
    if len(joined) <= 180:
        return joined
    cut = joined[:180].rsplit(" ", 1)[0].rstrip(" ,;:")
    return f"{cut}…"


def _extract_curriculum_preview(curr_theme: CurriculumTheme) -> str:
    """Extrait un aperçu concis du premier attendu officiel pour un thème non encore rédigé."""
    if not curr_theme.attendus_bo:
        return f"Programme officiel à venir : {curr_theme.title}."
    first = WHITESPACE_RE.sub(" ", curr_theme.attendus_bo[0]).strip()
    if len(first) <= 175:
        return first
    cut = first[:175].rsplit(" ", 1)[0].rstrip(" ,;:")
    return f"{cut}…"


def _extract_markdown_section(summary_md: str, heading: str) -> str:
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s+|\Z)",
        summary_md,
        re.MULTILINE,
    )
    return match.group(1) if match else ""


def _build_search_terms(
    meta: ThemeMeta,
    subject_label: str,
    summary_md: str,
    cards_file: FlashcardsFile | None = None,
) -> str:
    cloze_answers = (
        [
            tok.answer
            for card in cards_file.cards
            if card.type == "cloze"
            for tok in parse_cloze_tokens(card.front)
        ]
        if cards_file is not None
        else []
    )
    defs_section = _extract_markdown_section(summary_md, "Définitions clés")
    essentiel_section = _extract_markdown_section(summary_md, "L'essentiel à retenir")
    cleaned_summary = MARKDOWN_ASSET_URL_RE.sub(" ", summary_md)

    parts: list[str] = [
        meta.title,
        meta.theme_slug.replace("-", " "),
        subject_label,
        meta.subject_code,
        *meta.reperes_levels,
        *(c.label for c in meta.key_concepts),
        *(c.concept_id.replace("-", " ") for c in meta.key_concepts),
        *(m.group(1) for m in SUMMARY_SUBHEADING_RE.finditer(summary_md)),
        *(m.group(1) for m in SUMMARY_BOLD_TERM_RE.finditer(summary_md)),
        *cloze_answers,
        defs_section,
        essentiel_section,
        *(m.group(1) for m in SUMMARY_IMAGE_ALT_RE.finditer(summary_md)),
        cleaned_summary,
    ]
    raw_joined = LATEX_COMMAND_RE.sub(" ", " ".join(parts))
    normalized = normalize_search_text(raw_joined)

    unique_tokens: list[str] = []
    seen: set[str] = set()
    total_len = 0
    for tok in SEARCH_WORD_RE.findall(normalized):
        if tok in FRENCH_SEARCH_STOPWORDS or tok in seen:
            continue
        added_len = len(tok) if not unique_tokens else len(tok) + 1
        if total_len + added_len > SEARCH_MAX_CHARS:
            break
        seen.add(tok)
        unique_tokens.append(tok)
        total_len += added_len

    return " ".join(unique_tokens)


def _create_jinja_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals["GRADE_LABELS"] = GRADE_LABELS
    env.globals["CYCLE_LABELS"] = CYCLE_LABELS
    env.globals["APP_VERSION"] = __version__
    return env


def _copy_static_web_assets(output_dir: Path) -> None:
    if not WEB_ASSETS_DIR.is_dir():
        raise OsaraiError(
            f"Dossier `web_assets` introuvable : {WEB_ASSETS_DIR}",
            ExitCode.VALIDATION_ERROR,
        )
    dest_assets = output_dir / "assets"
    if dest_assets.exists():
        shutil.rmtree(dest_assets)
    shutil.copytree(WEB_ASSETS_DIR, dest_assets)


def _write_manifest(output_dir: Path, norm_base_url: str) -> None:
    scoped_root = f"{norm_base_url}/"
    manifest = {
        "name": "Osarai — Révisions libres du Collège",
        "short_name": "Osarai",
        "lang": "fr",
        "display": "standalone",
        "start_url": scoped_root,
        "scope": scoped_root,
        "background_color": "#f8fafc",
        "theme_color": "#1d4ed8",
        "icons": [
            {
                "src": f"{norm_base_url}/assets/icon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any",
            }
        ],
    }
    (output_dir / "manifest.webmanifest").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


GUIDE_HEADING_RE = re.compile(r"<(h[23])>(.*?)</\1>", re.DOTALL)
HTML_TAG_STRIP_RE = re.compile(r"<[^>]+>")


def _add_guide_heading_ids(html_text: str) -> str:
    """Ajoute des identifiants d'ancre déterministes sur les titres `h2`/`h3` des guides."""
    seen: dict[str, int] = {}

    def _replace(match: re.Match[str]) -> str:
        tag = match.group(1)
        inner = match.group(2)
        plain = HTML_TAG_STRIP_RE.sub("", html.unescape(inner))
        slug = re.sub(r"[^a-z0-9]+", "-", normalize_search_text(plain)).strip("-") or "section"
        count = seen.get(slug, 0) + 1
        seen[slug] = count
        anchor = slug if count == 1 else f"{slug}-{count}"
        return f'<{tag} id="{anchor}">{inner}</{tag}>'

    return GUIDE_HEADING_RE.sub(_replace, html_text)


def _build_guide_pages(
    repo_root: Path,
    output_dir: Path,
    *,
    norm_base: str,
    resolved_repo_url: str,
    build_sha: str,
    available_grades: list[str],
    md: MarkdownIt,
    jinja_env: Environment,
) -> int:
    """Compile les guides utilisateurs `docs/guide/*.md` vers `dist/guide/`."""
    guide_root = repo_root / "docs" / "guide"
    if not guide_root.is_dir():
        return 0

    existing_specs = [
        spec for spec in GUIDE_PAGES_SPEC if (guide_root / spec["filename"]).is_file()
    ]
    if not existing_specs:
        return 0

    link_targets = {spec["filename"]: f"{norm_base}{spec['url']}" for spec in existing_specs}
    guide_nav = [
        {"slug": spec["slug"], "nav_label": spec["nav_label"], "url": spec["url"]}
        for spec in existing_specs
    ]
    profile_cards = [spec for spec in existing_specs if spec["slug"] != "index"]
    template = jinja_env.get_template("guide.html")

    for spec in existing_specs:
        raw_md = (guide_root / spec["filename"]).read_text(encoding="utf-8")
        h1_match = GUIDE_LEADING_H1_RE.match(raw_md)
        if h1_match:
            page_title = h1_match.group(1).strip()
            body_md = raw_md[h1_match.end() :].lstrip("\r\n")
        else:
            page_title = spec["default_title"]
            body_md = raw_md

        body_html = _add_guide_heading_ids(
            _enhance_summary_tables(
                md.render(body_md), region_label="Tableau récapitulatif du guide"
            )
        )
        for md_name, target_href in link_targets.items():
            body_html = body_html.replace(f'href="{md_name}"', f'href="{target_href}"')
        body_html = EXTERNAL_LINK_RE.sub(
            r'<a href="\1" target="_blank" rel="noopener noreferrer">', body_html
        )

        page_ctx = {
            **spec,
            "title": page_title,
            "body_html": body_html,
        }
        rendered = template.render(
            base_url=norm_base,
            repo_url=resolved_repo_url,
            build_sha=build_sha,
            available_grades=available_grades,
            page=page_ctx,
            guide_nav=guide_nav,
            profile_cards=profile_cards,
        )
        dest_dir = (
            output_dir / "guide" if spec["slug"] == "index" else output_dir / "guide" / spec["slug"]
        )
        dest_dir.mkdir(parents=True, exist_ok=True)
        (dest_dir / "index.html").write_text(rendered, encoding="utf-8")

    return len(existing_specs)


def build_site(
    repo_root: Path,
    output_dir: Path,
    base_url: str = "",
    repo_url: str | None = None,
) -> BuildSummary:
    """Compile l'intégralité du portail statique HTML/CSS/JS dans `output_dir` sans réseau."""
    sources_path = repo_root / "sources.yaml"
    if sources_path.is_file():
        SourcesPolicy.model_validate(load_yaml(sources_path))

    norm_base = normalize_base_url(base_url)
    resolved_repo_url = resolve_repo_url(repo_root, repo_url)
    build_sha = resolve_build_sha(repo_root)

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    _copy_static_web_assets(output_dir)
    _write_manifest(output_dir, norm_base)

    md = create_markdown_renderer()
    jinja_env = _create_jinja_env()
    guide_root = repo_root / "docs" / "guide"
    jinja_env.globals["has_guide"] = guide_root.is_dir() and any(
        (guide_root / spec["filename"]).is_file() for spec in GUIDE_PAGES_SPEC
    )

    subjects_view: list[dict[str, Any]] = []
    catalog_subjects: list[dict[str, Any]] = []
    catalog_themes: list[dict[str, Any]] = []
    search_entries: list[dict[str, Any]] = []
    total_themes = 0
    total_curriculum_themes = 0

    curriculum_root = repo_root / "curriculum"
    content_root = repo_root / "content"

    loaded_curricula: list[CurriculumFile] = []
    if curriculum_root.is_dir():
        for curr_path in sorted(curriculum_root.glob("cycle-*/*.yaml")):
            loaded_curricula.append(CurriculumFile.model_validate(load_yaml(curr_path)))

    curriculum_grades: set[str] = {
        lvl for curr in loaded_curricula for th in curr.themes for lvl in th.reperes_levels
    }
    portal_available_grades = sorted(
        curriculum_grades | {"5eme"},
        key=lambda g: GRADE_ORDER.get(g, 99),
    )

    for curr in loaded_curricula:
        subject_themes: list[dict[str, Any]] = []
        curr_themes_by_slug = {th.theme_slug: th for th in curr.themes}
        published_slugs = {
            th.theme_slug
            for th in curr.themes
            if (content_root / curr.cycle / curr.subject / th.theme_slug).is_dir()
            and all(
                (content_root / curr.cycle / curr.subject / th.theme_slug / fn).is_file()
                for fn in REQUIRED_THEME_FILENAMES
            )
        }

        for curr_theme in curr.themes:
            total_curriculum_themes += 1
            theme_dir = content_root / curr.cycle / curr.subject / curr_theme.theme_slug
            is_published = theme_dir.is_dir() and all(
                (theme_dir / fn).is_file() for fn in REQUIRED_THEME_FILENAMES
            )
            if not is_published:
                subject_themes.append(
                    {
                        "theme_slug": curr_theme.theme_slug,
                        "title": curr_theme.title,
                        "macro_theme_bo": curr_theme.macro_theme_bo,
                        "reperes_levels": list(curr_theme.reperes_levels),
                        "is_published": False,
                        "description": _extract_curriculum_preview(curr_theme),
                        "url": None,
                        "attendus_count": len(curr_theme.attendus_bo),
                        "cards_count": 0,
                        "quiz_count": 0,
                        "concepts_count": 0,
                    }
                )
                continue

            meta = ThemeMeta.model_validate(load_yaml(theme_dir / "meta.yaml"))
            assets_file = AssetsFile.model_validate(load_yaml(theme_dir / "assets.yaml"))
            cards_file = FlashcardsFile.model_validate(load_yaml(theme_dir / "flashcards.yaml"))
            quiz_file = QuizFile.model_validate(load_yaml(theme_dir / "quiz.yaml"))
            resources_file = ResourcesFile.model_validate(
                load_yaml(theme_dir / "resources.yaml"),
                context={"allow_empty_resources": True},
            )
            summary_md = (theme_dir / "summary.md").read_text(encoding="utf-8")

            assets_by_id: dict[str, dict[str, Any]] = {}
            assets_by_filename: dict[str, dict[str, Any]] = {}
            dest_theme_dir = output_dir / curr.cycle / curr.subject / meta.theme_slug
            dest_theme_assets = dest_theme_dir / "assets"

            for asset in assets_file.assets:
                asset_dump = asset.model_dump(mode="json")
                assets_by_id[asset.asset_id] = asset_dump
                assets_by_filename[asset.filename] = asset_dump
                src_img = theme_dir / "assets" / asset.filename
                if not src_img.is_file():
                    raise OsaraiError(
                        f"Illustration manquante lors du build : {src_img}",
                        ExitCode.VALIDATION_ERROR,
                    )
                dest_theme_assets.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_img, dest_theme_assets / asset.filename)

            raw_summary_html = md.render(summary_md)
            summary_html = _enhance_summary_tables(
                _enhance_summary_images(raw_summary_html, assets_by_filename)
            )

            expanded_cards: list[dict[str, Any]] = []
            for card in cards_file.cards:
                expanded_cards.extend(expand_flashcard_for_web(card, md))

            serialized_quiz: list[dict[str, Any]] = []
            for question in quiz_file.questions:
                if not question.id:
                    raise OsaraiError(
                        "Toutes les questions QCM doivent posséder un `id` avant `build-site`.",
                        ExitCode.VALIDATION_ERROR,
                    )
                q_json = question.model_dump(mode="json")
                q_hash = compute_content_hash(quiz_canonical_fields(q_json))
                serialized_quiz.append(
                    {
                        "item_id": question.id,
                        "parent_id": question.id,
                        "concept_id": question.concept_id,
                        "reperes_level": question.reperes_level,
                        "difficulty": question.difficulty,
                        "content_hash": q_hash,
                        "question_html": md.renderInline(question.question),
                        "choices_html": [md.renderInline(ch) for ch in question.choices],
                        "answer_index": question.answer_index,
                        "explanation_html": md.renderInline(question.explanation),
                        "asset_id": question.asset_id,
                        "asset_role": question.asset_role,
                        "occlusions": q_json["occlusions"],
                    }
                )

            theme_concepts = [
                {
                    "concept_id": c.concept_id,
                    "label": c.label,
                    "reperes_level": c.reperes_level,
                }
                for c in meta.key_concepts
            ]

            theme_data_payload = {
                "cycle": meta.cycle,
                "subject": meta.subject,
                "subject_code": meta.subject_code,
                "theme_slug": meta.theme_slug,
                "title": meta.title,
                "build_sha": build_sha,
                "repo_url": resolved_repo_url,
                "retired_ids": list(meta.retired_ids),
                "concepts": theme_concepts,
                "assets": assets_by_id,
                "flashcards": expanded_cards,
                "quiz": serialized_quiz,
            }

            theme_rel_url = f"/{curr.cycle}/{curr.subject}/{meta.theme_slug}/"
            description = _extract_summary_description(summary_md, meta.title)
            related_themes_view: list[dict[str, Any]] = []
            for rel_slug in curr_theme.related_themes:
                rel_curr = curr_themes_by_slug.get(rel_slug)
                if rel_curr is None:
                    continue
                rel_pub = rel_slug in published_slugs
                related_themes_view.append(
                    {
                        "theme_slug": rel_curr.theme_slug,
                        "title": rel_curr.title,
                        "is_published": rel_pub,
                        "url": f"/{curr.cycle}/{curr.subject}/{rel_curr.theme_slug}/"
                        if rel_pub
                        else None,
                    }
                )

            dest_theme_dir.mkdir(parents=True, exist_ok=True)
            theme_html = jinja_env.get_template("theme.html").render(
                base_url=norm_base,
                repo_url=resolved_repo_url,
                build_sha=build_sha,
                available_grades=portal_available_grades,
                curriculum=curr,
                curriculum_theme=curr_theme,
                meta=meta,
                description=description,
                summary_html=summary_html,
                resources=[r.model_dump(mode="json") for r in resources_file.resources],
                assets_list=list(assets_by_id.values()),
                cards_count=len(expanded_cards),
                quiz_count=len(serialized_quiz),
                theme_data=theme_data_payload,
                theme_url=theme_rel_url,
                related_themes=related_themes_view,
            )
            (dest_theme_dir / "index.html").write_text(theme_html, encoding="utf-8")

            subject_themes.append(
                {
                    "theme_slug": meta.theme_slug,
                    "title": meta.title,
                    "macro_theme_bo": curr_theme.macro_theme_bo,
                    "reperes_levels": list(meta.reperes_levels),
                    "is_published": True,
                    "description": description,
                    "url": theme_rel_url,
                    "attendus_count": len(curr_theme.attendus_bo),
                    "cards_count": len(expanded_cards),
                    "quiz_count": len(serialized_quiz),
                    "concepts_count": len(meta.key_concepts),
                }
            )
            search_entries.append(
                {
                    "url": theme_rel_url,
                    "cycle": meta.cycle,
                    "subject": meta.subject,
                    "subject_label": curr.subject_label,
                    "title": meta.title,
                    "reperes_levels": list(meta.reperes_levels),
                    "concepts_text_normalized": _build_search_terms(
                        meta, curr.subject_label, summary_md, cards_file
                    ),
                }
            )
            catalog_themes.append(
                {
                    "key": f"{meta.cycle}:{meta.subject}:{meta.theme_slug}",
                    "url": theme_rel_url,
                    "cycle": meta.cycle,
                    "subject": meta.subject,
                    "subject_code": meta.subject_code,
                    "subject_label": curr.subject_label,
                    "theme_slug": meta.theme_slug,
                    "title": meta.title,
                    "reperes_levels": list(meta.reperes_levels),
                    "retired_ids": list(meta.retired_ids),
                    "concepts": theme_concepts,
                    "card_items": [
                        {
                            "item_id": c["item_id"],
                            "concept_id": c["concept_id"],
                            "reperes_level": c["reperes_level"],
                            "priority": c["priority"],
                            "content_hash": c["content_hash"],
                        }
                        for c in expanded_cards
                    ],
                    "quiz_items": [
                        {
                            "item_id": q["item_id"],
                            "concept_id": q["concept_id"],
                            "reperes_level": q["reperes_level"],
                            "difficulty": q["difficulty"],
                            "content_hash": q["content_hash"],
                        }
                        for q in serialized_quiz
                    ],
                }
            )
            total_themes += 1

        # Générer la page matière si elle est déclarée dans curriculum/
        subj_url = f"/{curr.cycle}/{curr.subject}/"
        sorted_subj_grades = sorted(
            {lvl for th in subject_themes for lvl in th["reperes_levels"]},
            key=lambda g: GRADE_ORDER.get(g, 99),
        )
        pub_all = sum(1 for th in subject_themes if th["is_published"])
        tot_all = len(subject_themes)
        grade_counts: dict[str, list[int]] = {"all": [pub_all, tot_all]}
        for c_name, c_grades in CYCLE_GRADES.items():
            c_set = set(c_grades)
            c_themes = [th for th in subject_themes if c_set.intersection(th["reperes_levels"])]
            grade_counts[c_name] = [
                sum(1 for th in c_themes if th["is_published"]),
                len(c_themes),
            ]
        for g_code in GRADE_ORDER:
            g_themes = [th for th in subject_themes if g_code in th["reperes_levels"]]
            grade_counts[g_code] = [
                sum(1 for th in g_themes if th["is_published"]),
                len(g_themes),
            ]

        default_grade = "5eme"
        has_default_grade = default_grade in sorted_subj_grades
        default_pair = grade_counts[default_grade] if has_default_grade else grade_counts["all"]
        preview_shown = 0
        for th in subject_themes:
            matches_preview = default_grade in th["reperes_levels"] if has_default_grade else True
            if matches_preview and preview_shown < 3:
                th["default_preview_visible"] = True
                preview_shown += 1
            else:
                th["default_preview_visible"] = False

        subject_record = {
            "cycle": curr.cycle,
            "subject": curr.subject,
            "subject_code": curr.subject_code,
            "subject_label": curr.subject_label,
            "url": subj_url,
            "reperes_levels": sorted_subj_grades,
            "themes": subject_themes,
            "published_themes_count": pub_all,
            "total_themes_count": tot_all,
            "default_published_count": default_pair[0],
            "default_total_count": default_pair[1],
            "grade_counts": grade_counts,
            "grade_counts_json": json.dumps(grade_counts, separators=(",", ":")),
            "bo_sources": [b.model_dump(mode="json") for b in curr.bo_sources],
        }
        subjects_view.append(subject_record)
        catalog_subjects.append(
            {
                "cycle": curr.cycle,
                "subject": curr.subject,
                "subject_code": curr.subject_code,
                "subject_label": curr.subject_label,
                "url": subj_url,
                "reperes_levels": sorted_subj_grades,
                "published_themes_count": pub_all,
                "total_themes_count": tot_all,
                "grade_counts": grade_counts,
            }
        )

        dest_subj_dir = output_dir / curr.cycle / curr.subject
        dest_subj_dir.mkdir(parents=True, exist_ok=True)
        subj_html = jinja_env.get_template("subject.html").render(
            base_url=norm_base,
            repo_url=resolved_repo_url,
            build_sha=build_sha,
            available_grades=portal_available_grades,
            subject=subject_record,
        )
        (dest_subj_dir / "index.html").write_text(subj_html, encoding="utf-8")

    guide_pages_count = _build_guide_pages(
        repo_root,
        output_dir,
        norm_base=norm_base,
        resolved_repo_url=resolved_repo_url,
        build_sha=build_sha,
        available_grades=portal_available_grades,
        md=md,
        jinja_env=jinja_env,
    )

    prog_dir = output_dir / "progression"
    prog_dir.mkdir(parents=True, exist_ok=True)
    prog_html = jinja_env.get_template("progression.html").render(
        base_url=norm_base,
        repo_url=resolved_repo_url,
        build_sha=build_sha,
        available_grades=portal_available_grades,
        is_progression_page=True,
    )
    (prog_dir / "index.html").write_text(prog_html, encoding="utf-8")

    home_html = jinja_env.get_template("home.html").render(
        base_url=norm_base,
        repo_url=resolved_repo_url,
        build_sha=build_sha,
        available_grades=portal_available_grades,
        subjects=subjects_view,
        total_themes=total_themes,
        total_curriculum_themes=total_curriculum_themes,
    )
    (output_dir / "index.html").write_text(home_html, encoding="utf-8")

    (output_dir / "search-index.json").write_text(
        json.dumps(search_entries, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

    catalog_payload = {
        "schema": "osarai-catalog-v1",
        "build_sha": build_sha,
        "subjects": catalog_subjects,
        "themes": catalog_themes,
    }
    (output_dir / "catalog.json").write_text(
        json.dumps(catalog_payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

    return BuildSummary(
        output_dir=str(output_dir),
        base_url=norm_base,
        repo_url=resolved_repo_url,
        build_sha=build_sha,
        subjects_count=len(subjects_view),
        themes_count=total_themes,
        curriculum_themes_count=total_curriculum_themes,
        search_entries_count=len(search_entries),
        guide_pages_count=guide_pages_count,
    )
