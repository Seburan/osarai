"""Validateur hors-ligne déterministe du dépôt Osarai et des blocs `osarai-feedback-v1`."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from osarai import ExitCode, OsaraiError
from osarai.id_manager import ValidationIssue, check_immutable_ids_against_git
from osarai.schemas import (
    CARD_ID_RE,
    CYCLE_CODE_MAP,
    CYCLE_GRADES,
    EXPECTED_SUBJECTS_BY_CYCLE,
    FENCED_CODE_RE,
    GRADE_ORDER,
    LATEST_THEME_SCHEMA_VERSION,
    QUIZ_ID_RE,
    SUBJECT_CODE_MAP,
    WHITESPACE_RE,
    AssetsFile,
    BoManifest,
    CurriculumFile,
    CurriculumTheme,
    FeedbackPayload,
    FlashcardsFile,
    OcclusionBox,
    QuizFile,
    ResourcesFile,
    SourcesPolicy,
    ThemeMeta,
    compute_curriculum_theme_sha256,
    extract_pedagogical_stems,
    normalize_hostname,
    normalize_search_text,
    parse_cloze_tokens,
    validate_latex_fragment,
    validate_no_raw_html,
)
from osarai.site_builder import create_markdown_renderer
from osarai.yaml_io import get_yaml_line, load_yaml_with_lines

ASSET_WARN_BYTES = 150 * 1024
ASSET_MAX_BYTES = 300 * 1024
MAX_FEEDBACK_BYTES = 256 * 1024

V1_MIN_CARDS = 20
V1_MAX_CARDS = 50
V1_MIN_QUIZ = 10
V1_MAX_QUIZ = 20

MIN_ITEMS_PER_CONCEPT = 3
TARGET_MAX_ITEMS_PER_CONCEPT = 5
HARD_MAX_ITEMS_PER_CONCEPT = 6

REQUIRED_SUMMARY_SECTIONS: tuple[str, ...] = (
    "## L'essentiel à retenir",
    "## Définitions clés",
    "## Schémas et repères",
    "## Pièges fréquents au contrôle",
)

RECOMMENDED_METHODS_SECTION = "## Méthodes et exercices-types résolus"

REQUIRED_THEME_FILENAMES: tuple[str, ...] = (
    "meta.yaml",
    "assets.yaml",
    "summary.md",
    "flashcards.yaml",
    "quiz.yaml",
    "resources.yaml",
)

MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FEEDBACK_BLOCK_RE = re.compile(r"```osarai-feedback-v1[ \t]*\r?\n([\s\S]*?)\r?\n```")
INIT_VERSION_RE = re.compile(r'^__version__\s*=\s*["\']([^"\']+)["\']\s*$', re.MULTILINE)
UV_LOCK_OSARAI_RE = re.compile(r'^name = "osarai"\r?\nversion = "([^"]+)"', re.MULTILINE)
STRUCTURED_CHANGELOG_BULLET_RE = re.compile(r"^- \*\*[^*\r\n]+\*\*\s*:\s*\S+", re.MULTILINE)


def extract_changelog_section(changelog_text: str, version: str) -> str | None:
    """Extrait le corps Markdown détaillé de la section `## [<version>] - YYYY-MM-DD`."""
    clean_ver = version.strip()
    if not clean_ver:
        return None
    header_re = re.compile(
        rf"^## \[{re.escape(clean_ver)}\]\s*-\s*\d{{4}}-\d{{2}}-\d{{2}}\s*$",
        re.MULTILINE,
    )
    match = header_re.search(changelog_text)
    if match is None:
        return None
    rest = changelog_text[match.end() :]
    next_header = re.search(r"^## \[", rest, re.MULTILINE)
    raw_body = rest[: next_header.start()] if next_header is not None else rest
    body = re.sub(r"(?:\r?\n)+\s*---\s*$", "", raw_body).strip()
    return body or None


def _validate_release_metadata(repo_root: Path) -> list[ValidationIssue]:
    """Vérifie la cohérence `pyproject.toml` / `__init__.py` / `uv.lock` / `CHANGELOG.md`."""
    pyproject_path = repo_root / "pyproject.toml"
    if not pyproject_path.is_file():
        return []

    issues: list[ValidationIssue] = []
    try:
        pyproject_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        issues.append(
            ValidationIssue(
                severity="error",
                code="INVALID_PYPROJECT_TOML",
                file="pyproject.toml",
                line=None,
                message=f"`pyproject.toml` illisible : {exc}",
            )
        )
        return issues

    proj_version = str(pyproject_data.get("project", {}).get("version") or "").strip()
    if not proj_version:
        issues.append(
            ValidationIssue(
                severity="error",
                code="VERSION_MISMATCH",
                file="pyproject.toml",
                line=None,
                message="Champ `[project].version` manquant ou vide dans `pyproject.toml`.",
            )
        )
        return issues

    init_path = repo_root / "src" / "osarai" / "__init__.py"
    if init_path.is_file():
        init_match = INIT_VERSION_RE.search(init_path.read_text(encoding="utf-8"))
        init_ver = init_match.group(1).strip() if init_match else ""
        if init_ver != proj_version:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="VERSION_MISMATCH",
                    file="src/osarai/__init__.py",
                    line=None,
                    message=(
                        f"`__version__` ({init_ver!r}) diffère de `pyproject.toml` "
                        f"({proj_version!r})."
                    ),
                )
            )

    uv_lock_path = repo_root / "uv.lock"
    if uv_lock_path.is_file():
        lock_match = UV_LOCK_OSARAI_RE.search(uv_lock_path.read_text(encoding="utf-8"))
        lock_ver = lock_match.group(1).strip() if lock_match else ""
        if lock_ver != proj_version:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="VERSION_MISMATCH",
                    file="uv.lock",
                    line=None,
                    message=(
                        f"L'entrée `osarai` de `uv.lock` ({lock_ver!r}) diffère de "
                        f"`pyproject.toml` ({proj_version!r})."
                    ),
                )
            )

    changelog_path = repo_root / "CHANGELOG.md"
    if not changelog_path.is_file():
        issues.append(
            ValidationIssue(
                severity="error",
                code="CHANGELOG_MISSING_VERSION",
                file="CHANGELOG.md",
                line=None,
                message=(
                    f"`CHANGELOG.md` introuvable : documentez la version `{proj_version}` "
                    f"sous `## [{proj_version}] - YYYY-MM-DD`."
                ),
            )
        )
        return issues

    changelog_text = changelog_path.read_text(encoding="utf-8")
    section = extract_changelog_section(changelog_text, proj_version)
    if section is None or not STRUCTURED_CHANGELOG_BULLET_RE.search(section):
        issues.append(
            ValidationIssue(
                severity="error",
                code="CHANGELOG_MISSING_VERSION",
                file="CHANGELOG.md",
                line=None,
                message=(
                    f"Section `## [{proj_version}] - YYYY-MM-DD` absente ou sans puce détaillée "
                    "`- **Titre** : description` dans `CHANGELOG.md`."
                ),
            )
        )

    return issues


ALLOWED_CLOZE_META_HINTS: frozenset[str] = frozenset(
    {
        "sigle",
        "acronyme",
        "nombre",
        "chiffre",
        "ordre de grandeur",
        "pourcentage",
        "date",
        "annee",
        "siecle",
        "unite",
        "formule",
        "symbole",
        "gaz",
        "continent",
        "pays",
        "etat",
        "ocean",
        "mer",
        "fleuve",
        "desert",
        "ville",
        "organe",
        "verbe",
    }
)


def _is_allowed_cloze_hint(hint: str) -> bool:
    cleaned = WHITESPACE_RE.sub(" ", hint).strip()
    if not cleaned:
        return True
    norm = normalize_search_text(cleaned)
    if norm in ALLOWED_CLOZE_META_HINTS:
        return True
    return len(cleaned) <= 30 and cleaned.endswith("?") and " ou " in norm


@dataclass
class ValidationReport:
    """Rapport structuré d'exécution de `validate_target`."""

    issues: list[ValidationIssue] = field(default_factory=list)
    checked_themes: int = 0

    @property
    def errors(self) -> list[ValidationIssue]:
        return [iss for iss in self.issues if iss.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [iss for iss in self.issues if iss.severity == "warning"]

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "checked_themes": self.checked_themes,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "issues": [iss.to_dict() for iss in self.issues],
        }


def _rel_str(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _occlusion_sig(box: OcclusionBox) -> tuple[Any, ...]:
    return (
        round(box.x, 3),
        round(box.y, 3),
        round(box.w, 3) if box.w is not None else None,
        round(box.h, 3) if box.h is not None else None,
        round(box.from_x, 3) if box.from_x is not None else None,
        round(box.from_y, 3) if box.from_y is not None else None,
        box.role,
        box.badge,
    )


def _resolve_loc_line(raw_node: Any, loc: tuple[int | str, ...]) -> int | None:
    curr = raw_node
    line = get_yaml_line(curr)
    for step in loc:
        step_line = get_yaml_line(curr, step)
        if step_line is not None:
            line = step_line
        if isinstance(curr, dict) and isinstance(step, str) and step in curr:
            curr = curr[step]
        elif isinstance(curr, list) and isinstance(step, int) and 0 <= step < len(curr):
            curr = curr[step]
        else:
            break
    return line


def _pydantic_issues(
    exc: ValidationError,
    raw_node: Any,
    rel_file: str,
    code: str = "SCHEMA_VALIDATION_ERROR",
) -> list[ValidationIssue]:
    out: list[ValidationIssue] = []
    for err in exc.errors():
        loc = tuple(err.get("loc", ()))
        loc_str = ".".join(str(p) for p in loc) or "<racine>"
        line = _resolve_loc_line(raw_node, loc)
        out.append(
            ValidationIssue(
                severity="error",
                code=code,
                file=rel_file,
                line=line,
                message=f"[{loc_str}] {err.get('msg', 'Valeur invalide')}",
            )
        )
    return out


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _count_md_math_tokens(tokens: list[Any]) -> tuple[int, int]:
    """Compte récursivement `(math_inline, math_block)` dans les jetons `markdown-it-py`."""
    inline_cnt = 0
    block_cnt = 0
    for tok in tokens:
        if tok.type == "math_inline":
            inline_cnt += 1
        elif tok.type in ("math_block", "math_block_eqno"):
            block_cnt += 1
        if tok.children:
            sub_inline, sub_block = _count_md_math_tokens(tok.children)
            inline_cnt += sub_inline
            block_cnt += sub_block
    return inline_cnt, block_cnt


def _check_inline_math_parity(md: Any, text: str) -> tuple[int, int] | None:
    """Retourne `(attendu, rendu)` si `md.parseInline` perd un délimiteur `\\(...\\)`."""
    expected_inline, _ = validate_latex_fragment(text, allow_block=False)
    if expected_inline == 0:
        return None
    rendered_inline, _ = _count_md_math_tokens(md.parseInline(text, {}))
    if rendered_inline != expected_inline:
        return expected_inline, rendered_inline
    return None


def _validate_summary_markdown(
    summary_path: Path,
    rel_file: str,
    meta: ThemeMeta,
    declared_asset_filenames: set[str],
    md: Any | None = None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not summary_path.is_file():
        issues.append(
            ValidationIssue(
                severity="error",
                code="MISSING_FILE",
                file=rel_file,
                line=None,
                message="Fichier `summary.md` manquant.",
            )
        )
        return issues

    text = summary_path.read_text(encoding="utf-8")
    if not text.strip():
        issues.append(
            ValidationIssue(
                severity="error",
                code="EMPTY_SUMMARY",
                file=rel_file,
                line=1,
                message="Le fichier `summary.md` ne peut pas être vide.",
            )
        )
        return issues

    stripped_fences = FENCED_CODE_RE.sub("", text)
    for idx, line_text in enumerate(stripped_fences.splitlines(), start=1):
        if line_text.startswith("# "):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="SUMMARY_H1_FORBIDDEN",
                    file=rel_file,
                    line=idx,
                    message=(
                        "Titre `# ` de niveau 1 interdit dans `summary.md` "
                        "(démarrez directement par `## L'essentiel à retenir`)."
                    ),
                )
            )
            break

    for section_heading in REQUIRED_SUMMARY_SECTIONS:
        if section_heading not in stripped_fences:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="SUMMARY_MISSING_SECTION",
                    file=rel_file,
                    line=None,
                    message=f"Section obligatoire absente de `summary.md` : `{section_heading}`.",
                )
            )

    if meta.schema_version >= 2 and RECOMMENDED_METHODS_SECTION not in stripped_fences:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="SUMMARY_MISSING_METHODS_WARNING",
                file=rel_file,
                line=None,
                message=(
                    f"Section recommandée absente de `summary.md` : "
                    f"`{RECOMMENDED_METHODS_SECTION}` (obligatoire pour tout nouveau thème ; "
                    "ajoutez 1 à 3 exercices-types résolus pas à pas du contrôle)."
                ),
            )
        )

    distinct_concept_levels = {c.reperes_level for c in meta.key_concepts}
    if len(distinct_concept_levels) > 1 and "### Approfondissement" not in stripped_fences:
        issues.append(
            ValidationIssue(
                severity="error",
                code="SUMMARY_MISSING_APPROFONDISSEMENT",
                file=rel_file,
                line=None,
                message=(
                    "Thème multi-niveaux avec notions étagées : ajoutez une sous-section "
                    "`### Approfondissement ...` dans `summary.md`."
                ),
            )
        )

    try:
        validate_no_raw_html(text, allow_fenced=True)
    except ValueError as exc:
        issues.append(
            ValidationIssue(
                severity="error",
                code="SUMMARY_RAW_HTML",
                file=rel_file,
                line=None,
                message=str(exc),
            )
        )

    try:
        expected_inline, expected_block = validate_latex_fragment(
            text, allow_block=True, allow_fenced=True
        )
    except ValueError as exc:
        issues.append(
            ValidationIssue(
                severity="error",
                code="SUMMARY_INVALID_LATEX",
                file=rel_file,
                line=None,
                message=str(exc),
            )
        )
    else:
        if expected_inline > 0 or expected_block > 0:
            renderer = md if md is not None else create_markdown_renderer()
            rendered_inline, rendered_block = _count_md_math_tokens(renderer.parse(text))
            if (rendered_inline, rendered_block) != (expected_inline, expected_block):
                block_line: int | None = None
                if rendered_block < expected_block:
                    for l_idx, l_txt in enumerate(text.splitlines(), start=1):
                        if "\\[" in l_txt:
                            block_line = l_idx
                            break
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="SUMMARY_MATH_NOT_RENDERED",
                        file=rel_file,
                        line=block_line,
                        message=(
                            "Formule mathématique altérée par Markdown dans `summary.md` "
                            f"(source : {expected_inline} en ligne, {expected_block} bloc ; "
                            f"rendu AST : {rendered_inline} en ligne, {rendered_block} bloc) : "
                            "encadrez chaque bloc `\\[...\\]` par une ligne vide avant et après "
                            "(et utilisez `\\(...\\)` dans les paragraphes ou tableaux)."
                        ),
                    )
                )

    for match in MD_IMAGE_RE.finditer(stripped_fences):
        alt_text, target = match.group(1).strip(), match.group(2).strip()
        if not alt_text:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="SUMMARY_EMPTY_ALT",
                    file=rel_file,
                    line=None,
                    message=f"Texte alternatif obligatoire sur l'illustration `{target}`.",
                )
            )
        if (
            target.startswith(("http://", "https://", "//", "/"))
            or ".." in target.split("/")
            or not target.startswith("assets/")
        ):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="SUMMARY_REMOTE_OR_INVALID_IMAGE",
                    file=rel_file,
                    line=None,
                    message=(
                        f"Illustration `{target}` invalide dans `summary.md` : "
                        "seuls les chemins locaux `assets/<filename>` sont autorisés."
                    ),
                )
            )
            continue
        fname = target[len("assets/") :]
        if "/" in fname or fname not in declared_asset_filenames:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="SUMMARY_UNDECLARED_ASSET",
                    file=rel_file,
                    line=None,
                    message=(
                        f"L'illustration `{target}` référencée dans `summary.md` "
                        "n'est pas déclarée dans `assets.yaml`."
                    ),
                )
            )

    return issues


def _validate_single_theme(
    repo_root: Path,
    theme_dir: Path,
    sources: SourcesPolicy,
    curriculum_theme: CurriculumTheme | None,
    allow_empty_resources: bool,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    meta_path = theme_dir / "meta.yaml"
    assets_path = theme_dir / "assets.yaml"
    summary_path = theme_dir / "summary.md"
    cards_path = theme_dir / "flashcards.yaml"
    quiz_path = theme_dir / "quiz.yaml"
    resources_path = theme_dir / "resources.yaml"

    for req_path in (meta_path, assets_path, summary_path, cards_path, quiz_path, resources_path):
        if not req_path.is_file():
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="MISSING_FILE",
                    file=_rel_str(req_path, repo_root),
                    line=None,
                    message=f"Fichier obligatoire manquant : `{req_path.name}`.",
                )
            )
    if not meta_path.is_file():
        return issues

    raw_meta = load_yaml_with_lines(meta_path)
    rel_meta = _rel_str(meta_path, repo_root)
    try:
        meta = ThemeMeta.model_validate(raw_meta)
    except ValidationError as exc:
        issues.extend(_pydantic_issues(exc, raw_meta, rel_meta))
        return issues

    # Vérifier la cohérence du chemin `content/<cycle>/<subject>/<theme_slug>`
    rel_parts = _rel_str(theme_dir, repo_root).split("/")
    if len(rel_parts) == 4 and rel_parts[0] == "content":
        _, dir_cycle, dir_subject, dir_slug = rel_parts
        if (meta.cycle, meta.subject, meta.theme_slug) != (dir_cycle, dir_subject, dir_slug):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="META_PATH_MISMATCH",
                    file=rel_meta,
                    line=1,
                    message=(
                        f"`meta.yaml` ({meta.cycle}/{meta.subject}/{meta.theme_slug}) "
                        f"ne correspond pas au dossier `{dir_cycle}/{dir_subject}/{dir_slug}`."
                    ),
                )
            )

    if meta.schema_version < LATEST_THEME_SCHEMA_VERSION:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="THEME_SCHEMA_OUTDATED",
                file=rel_meta,
                line=get_yaml_line(raw_meta, "schema_version") or 1,
                message=(
                    f"Ce thème suit `schema_version: {meta.schema_version}` "
                    f"(dernière version : `{LATEST_THEME_SCHEMA_VERSION}`) ; exécutez "
                    "`uv run osarai audit-themes` ou la compétence `update-theme` pour le "
                    "mettre à niveau (`3..5` cartes et QCM par concept)."
                ),
            )
        )

    if curriculum_theme is not None:
        if meta.title != curriculum_theme.title:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="CURRICULUM_TITLE_MISMATCH",
                    file=rel_meta,
                    line=get_yaml_line(raw_meta, "title"),
                    message=(
                        f"`meta.title` ({meta.title!r}) diffère du titre officiel "
                        f"dans `curriculum/` ({curriculum_theme.title!r})."
                    ),
                )
            )
        if set(meta.reperes_levels) != set(curriculum_theme.reperes_levels):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="CURRICULUM_LEVELS_MISMATCH",
                    file=rel_meta,
                    line=get_yaml_line(raw_meta, "reperes_levels"),
                    message=(
                        f"`meta.reperes_levels` ({meta.reperes_levels}) diffère de "
                        f"`curriculum/` ({curriculum_theme.reperes_levels})."
                    ),
                )
            )
        expected_curr_sha = compute_curriculum_theme_sha256(curriculum_theme)
        meta_exclusions_norm = {
            WHITESPACE_RE.sub(" ", item).strip() for item in meta.scope_exclusions
        }
        curr_exclusions_norm = {
            WHITESPACE_RE.sub(" ", item).strip() for item in curriculum_theme.scope_exclusions
        }
        missing_exclusions = curr_exclusions_norm - meta_exclusions_norm
        if meta.schema_version >= 2 and meta.curriculum_sha256 is None:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="MISSING_CURRICULUM_SHA256",
                    file=rel_meta,
                    line=1,
                    message=(
                        "En `schema_version: 2`, renseignez "
                        f'`curriculum_sha256: "{expected_curr_sha}"` dans `meta.yaml`.'
                    ),
                )
            )
        elif (
            meta.curriculum_sha256 is not None and meta.curriculum_sha256 != expected_curr_sha
        ) or missing_exclusions:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="CURRICULUM_DRIFT_WARNING",
                    file=rel_meta,
                    line=get_yaml_line(raw_meta, "curriculum_sha256") or 1,
                    message=(
                        f"Le programme officiel de `{meta.theme_slug}` dans `curriculum/` a "
                        f'évolué (attendu `curriculum_sha256: "{expected_curr_sha}"`) ; '
                        "mettez le thème à jour avec la compétence `update-theme`."
                    ),
                )
            )

        if meta.schema_version >= 2:
            total_attendus = len(curriculum_theme.attendus_bo)
            covered_attendus: set[int] = set()
            missing_att_concepts: list[str] = []
            for c_idx, concept in enumerate(meta.key_concepts):
                c_line = _resolve_loc_line(raw_meta, ("key_concepts", c_idx))
                if concept.attendus_indices is None:
                    missing_att_concepts.append(concept.concept_id)
                else:
                    for att_i in concept.attendus_indices:
                        if att_i < 1 or att_i > total_attendus:
                            issues.append(
                                ValidationIssue(
                                    severity="error",
                                    code="ATTENDU_INDEX_OUT_OF_RANGE",
                                    file=rel_meta,
                                    line=c_line,
                                    message=(
                                        f"`attendus_indices` sur `{concept.concept_id}` contient "
                                        f"`{att_i}`, hors de `1..{total_attendus}`."
                                    ),
                                )
                            )
                        else:
                            covered_attendus.add(att_i)
            if missing_att_concepts:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="MISSING_ATTENDUS_INDICES",
                        file=rel_meta,
                        line=get_yaml_line(raw_meta, "key_concepts") or 1,
                        message=(
                            "En `schema_version: 2`, renseignez `attendus_indices` (`1.."
                            f"{total_attendus}`) sur chaque `key_concept` de `meta.yaml` "
                            f"(manquant sur : {', '.join(missing_att_concepts)})."
                        ),
                    )
                )
            else:
                for att_i in range(1, total_attendus + 1):
                    if att_i not in covered_attendus:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="UNCOVERED_ATTENDU_BO",
                                file=rel_meta,
                                line=get_yaml_line(raw_meta, "key_concepts") or 1,
                                message=(
                                    f"L'attendu officiel #{att_i} de `curriculum/` n'est rattaché "
                                    "à aucun `key_concept` via `attendus_indices` dans `meta.yaml`."
                                ),
                            )
                        )

    # Contrôle hors-ligne de `meta.yaml -> sources_used` contre `sources.yaml`
    allowed_licenses = set(sources.allowed_licenses)
    for idx, src_credit in enumerate(meta.sources_used):
        src_line = _resolve_loc_line(raw_meta, ("sources_used", idx))
        if src_credit.license_spdx not in allowed_licenses:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="DISALLOWED_LICENSE",
                    file=rel_meta,
                    line=src_line,
                    message=(
                        f"Licence `{src_credit.license_spdx}` absente de "
                        "`sources.yaml -> allowed_licenses`."
                    ),
                )
            )
        rule = sources.find_domain_rule(src_credit.url)
        url_host = normalize_hostname(src_credit.url)
        if not (
            url_host == src_credit.source_domain
            or url_host.endswith(f".{src_credit.source_domain}")
        ):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="SOURCE_DOMAIN_MISMATCH",
                    file=rel_meta,
                    line=src_line,
                    message=(
                        f"`source_domain` ({src_credit.source_domain!r}) ne correspond pas "
                        f"à l'URL `{src_credit.url}`."
                    ),
                )
            )
        if rule is None or not rule.allow_grounding:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="DISALLOWED_GROUNDING_DOMAIN",
                    file=rel_meta,
                    line=src_line,
                    message=(
                        f"Le domaine `{url_host}` n'est pas autorisé comme source d'appui "
                        "(`allow_grounding: true`) dans `sources.yaml`."
                    ),
                )
            )

    # Validation de `assets.yaml` et des fichiers binaires `assets/`
    declared_assets: dict[str, str] = {}
    asset_has_labels: dict[str, bool] = {}
    if assets_path.is_file():
        raw_assets = load_yaml_with_lines(assets_path)
        rel_assets = _rel_str(assets_path, repo_root)
        try:
            assets_file = AssetsFile.model_validate(raw_assets)
        except ValidationError as exc:
            issues.extend(_pydantic_issues(exc, raw_assets, rel_assets))
            assets_file = None

        if assets_file is not None:
            expected_asset_prefix = f"{meta.id_prefix}--"
            for idx, asset in enumerate(assets_file.assets):
                declared_assets[asset.asset_id] = asset.filename
                asset_has_labels[asset.asset_id] = asset.has_labels
                asset_line = _resolve_loc_line(raw_assets, ("assets", idx))
                if not asset.filename.startswith(expected_asset_prefix):
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="ASSET_PREFIX_MISMATCH",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"`filename` ({asset.filename!r}) doit commencer par "
                                f"`{expected_asset_prefix}{asset.asset_id}.`."
                            ),
                        )
                    )
                if asset.license_spdx not in allowed_licenses:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DISALLOWED_LICENSE",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"Licence média `{asset.license_spdx}` non autorisée "
                                "par `sources.yaml`."
                            ),
                        )
                    )
                media_rule = sources.find_domain_rule(asset.source_url)
                if media_rule is None or not media_rule.allow_embed_media:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DISALLOWED_MEDIA_DOMAIN",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"Domaine média `{normalize_hostname(asset.source_url)}` "
                                "non marqué `allow_embed_media: true` dans `sources.yaml`."
                            ),
                        )
                    )
                if not asset.hitl_verified:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="ASSET_NOT_HITL_VERIFIED",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"L'illustration `{asset.asset_id}` a `hitl_verified: false` ; "
                                "vérifiez `preview-occlusions` puis passez `hitl_verified: true`."
                            ),
                        )
                    )

                img_path = theme_dir / "assets" / asset.filename
                if not img_path.is_file():
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="MISSING_ASSET_FILE",
                            file=rel_assets,
                            line=asset_line,
                            message=f"Fichier image introuvable : `assets/{asset.filename}`.",
                        )
                    )
                    continue

                size_bytes = img_path.stat().st_size
                if size_bytes > ASSET_MAX_BYTES:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="ASSET_TOO_LARGE",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"`assets/{asset.filename}` dépasse le plafond de 300 Ko "
                                f"({size_bytes / 1024:.1f} Ko)."
                            ),
                        )
                    )
                elif size_bytes > ASSET_WARN_BYTES:
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="ASSET_SIZE_WARNING",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"`assets/{asset.filename}` dépasse la cible de 150 Ko "
                                f"({size_bytes / 1024:.1f} Ko <= 300 Ko)."
                            ),
                        )
                    )

                actual_sha = _sha256_file(img_path)
                if actual_sha != asset.sha256:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="ASSET_SHA256_MISMATCH",
                            file=rel_assets,
                            line=asset_line,
                            message=(
                                f"`sha256` discordant pour `assets/{asset.filename}` "
                                f"(attendu {actual_sha}, déclaré {asset.sha256})."
                            ),
                        )
                    )

                try:
                    with Image.open(img_path) as img:
                        real_w, real_h = img.size
                except (UnidentifiedImageError, OSError) as exc:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="INVALID_IMAGE_BINARY",
                            file=rel_assets,
                            line=asset_line,
                            message=f"Image illisible `assets/{asset.filename}` : {exc}",
                        )
                    )
                else:
                    if (real_w, real_h) != (asset.width, asset.height):
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="ASSET_DIMENSIONS_MISMATCH",
                                file=rel_assets,
                                line=asset_line,
                                message=(
                                    f"Dimensions réelles ({real_w}x{real_h}) différentes de "
                                    f"`assets.yaml` ({asset.width}x{asset.height}) pour "
                                    f"`{asset.filename}`."
                                ),
                            )
                        )

            assets_dir = theme_dir / "assets"
            if assets_dir.is_dir():
                declared_filenames = set(declared_assets.values())
                for child in sorted(assets_dir.iterdir()):
                    if child.name.startswith("."):
                        continue
                    if child.name not in declared_filenames:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="ORPHAN_ASSET_FILE",
                                file=_rel_str(child, repo_root),
                                line=None,
                                message=(
                                    f"Fichier média orphelin `{child.name}` non déclaré "
                                    "dans `assets.yaml`."
                                ),
                            )
                        )

    md = create_markdown_renderer()

    # Validation de `summary.md`
    issues.extend(
        _validate_summary_markdown(
            summary_path,
            _rel_str(summary_path, repo_root),
            meta,
            set(declared_assets.values()),
            md=md,
        )
    )

    concept_levels = {c.concept_id: c.reperes_level for c in meta.key_concepts}
    covered_concepts: set[str] = set()
    retired_set = set(meta.retired_ids)
    prefix = meta.id_prefix
    cards_file: FlashcardsFile | None = None
    quiz_file: QuizFile | None = None

    # Validation de `flashcards.yaml`
    if cards_path.is_file():
        raw_cards = load_yaml_with_lines(cards_path)
        rel_cards = _rel_str(cards_path, repo_root)
        try:
            cards_file = FlashcardsFile.model_validate(raw_cards)
        except ValidationError as exc:
            issues.extend(_pydantic_issues(exc, raw_cards, rel_cards))
            cards_file = None

        if cards_file is not None:
            existing_card_seqs = [
                int(m.group(1))
                for c in cards_file.cards
                if c.id and c.id.startswith(f"{prefix}-c") and (m := CARD_ID_RE.match(c.id))
            ]
            running_seq = max([meta.last_card_seq, *existing_card_seqs])
            missing_assignments: list[tuple[int, str]] = []
            for idx, card in enumerate(cards_file.cards):
                if card.id is None:
                    running_seq += 1
                    while f"{prefix}-c{running_seq:04d}" in retired_set:
                        running_seq += 1
                    missing_assignments.append((idx, f"{prefix}-c{running_seq:04d}"))
            final_expected_card_seq = running_seq
            missing_map = dict(missing_assignments)

            seen_card_ids: set[str] = set()
            seen_card_prompts: set[tuple[Any, ...]] = set()
            cards_per_concept: Counter[str] = Counter()
            for idx, card in enumerate(cards_file.cards):
                card_line = _resolve_loc_line(raw_cards, ("cards", idx))
                occ_sig = tuple(_occlusion_sig(b) for b in card.occlusions)
                prompt_sig = (
                    card.type,
                    normalize_search_text(card.front),
                    card.asset_id,
                    occ_sig,
                )
                if prompt_sig in seen_card_prompts:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DUPLICATE_CARD_PROMPT",
                            file=rel_cards,
                            line=card_line,
                            message=(
                                f"Énoncé de carte mémoire en doublon sur "
                                f"`{card.id or f'carte #{idx + 1}'}`."
                            ),
                        )
                    )
                seen_card_prompts.add(prompt_sig)

                if card.concept_id not in concept_levels:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="UNKNOWN_CONCEPT_ID",
                            file=rel_cards,
                            line=card_line,
                            message=(
                                f"`concept_id` inconnu ({card.concept_id!r}) ; "
                                "déclarez-le dans `meta.yaml -> key_concepts`."
                            ),
                        )
                    )
                else:
                    covered_concepts.add(card.concept_id)
                    cards_per_concept[card.concept_id] += 1
                    expected_lvl = concept_levels[card.concept_id]
                    if card.reperes_level != expected_lvl:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CONCEPT_LEVEL_MISMATCH",
                                file=rel_cards,
                                line=card_line,
                                message=(
                                    f"`reperes_level` ({card.reperes_level!r}) diffère du niveau "
                                    f"du concept `{card.concept_id}` ({expected_lvl!r})."
                                ),
                            )
                        )

                if card.asset_id is not None and card.asset_id not in declared_assets:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="UNKNOWN_ASSET_ID",
                            file=rel_cards,
                            line=card_line,
                            message=(f"`asset_id` ({card.asset_id!r}) absent de `assets.yaml`."),
                        )
                    )
                elif (
                    card.asset_id is not None
                    and asset_has_labels.get(card.asset_id) is False
                    and any(b.role == "target" for b in card.occlusions)
                ):
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="UNLABELED_ASSET_MASK_WARNING",
                            file=rel_cards,
                            line=card_line,
                            message=(
                                f"L'illustration `{card.asset_id}` est muette "
                                f"(`has_labels: false`) sur `{card.id or f'carte #{idx + 1}'}` : "
                                "utilisez `role: 'pointer'` (flèche) au lieu de `role: 'target'`."
                            ),
                        )
                    )

                if card.id is None:
                    exp_id = missing_map[idx]
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="MISSING_CARD_ID",
                            file=rel_cards,
                            line=card_line,
                            message=(
                                f'Champ `id` manquant : renseignez `id: "{exp_id}"` et mettez '
                                f"à jour `last_card_seq: {final_expected_card_seq}` dans "
                                f"`meta.yaml` (ou exécutez `uv run osarai assign-ids --theme "
                                f"{_rel_str(theme_dir, repo_root)}`)."
                            ),
                            expected_id=exp_id,
                            expected_seq_field="last_card_seq",
                            expected_seq_value=final_expected_card_seq,
                        )
                    )
                else:
                    if not card.id.startswith(f"{prefix}-c"):
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CARD_ID_PREFIX_MISMATCH",
                                file=rel_cards,
                                line=card_line,
                                message=(f"`id` ({card.id!r}) ne commence pas par `{prefix}-c`."),
                            )
                        )
                    else:
                        seq = int(CARD_ID_RE.match(card.id).group(1))  # type: ignore[union-attr]
                        if seq < 1 or seq > meta.last_card_seq:
                            issues.append(
                                ValidationIssue(
                                    severity="error",
                                    code="CARD_SEQ_OUT_OF_RANGE",
                                    file=rel_cards,
                                    line=card_line,
                                    message=(
                                        f"`{card.id}` dépasse `meta.last_card_seq` "
                                        f"({meta.last_card_seq}) ; réglez `last_card_seq: "
                                        f"{max(existing_card_seqs)}` dans `meta.yaml`."
                                    ),
                                    expected_seq_field="last_card_seq",
                                    expected_seq_value=max(existing_card_seqs),
                                )
                            )
                    if card.id in seen_card_ids:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="DUPLICATE_CARD_ID",
                                file=rel_cards,
                                line=card_line,
                                message=f"Identifiant de carte dupliqué : `{card.id}`.",
                            )
                        )
                    seen_card_ids.add(card.id)
                    if card.id in retired_set:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="ACTIVE_ID_IN_RETIRED",
                                file=rel_cards,
                                line=card_line,
                                message=(
                                    f"Conflit `active_ids ∩ retired_ids` : `{card.id}` figure "
                                    "à la fois dans `flashcards.yaml` et `retired_ids`."
                                ),
                            )
                        )

                card_inline_segments: list[str] = []
                if card.type == "basic":
                    card_inline_segments.extend([card.front, card.back])
                else:
                    c_tokens = parse_cloze_tokens(card.front)
                    c_pos = 0
                    for c_tok in c_tokens:
                        card_inline_segments.append(card.front[c_pos : c_tok.start])
                        card_inline_segments.append(c_tok.answer)
                        if c_tok.hint is not None:
                            card_inline_segments.append(c_tok.hint)
                        c_pos = c_tok.end
                    card_inline_segments.append(card.front[c_pos:])
                if card.explanation is not None:
                    card_inline_segments.append(card.explanation)
                for seg in card_inline_segments:
                    parity_err = _check_inline_math_parity(md, seg)
                    if parity_err is not None:
                        exp_i, got_i = parity_err
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CARD_MATH_NOT_RENDERED",
                                file=rel_cards,
                                line=card_line,
                                message=(
                                    f"Formule `\\(...\\)` altérée par Markdown sur "
                                    f"`{card.id or f'carte #{idx + 1}'}` "
                                    f"(attendu : {exp_i}, rendu : {got_i})."
                                ),
                            )
                        )
                        break

                # Avertissements non bloquants (longueur > 250 et répétition Cloze dans `front`)
                if card.type == "basic" and len(card.back) > 250:
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="ANSWER_LENGTH_WARNING",
                            file=rel_cards,
                            line=card_line,
                            message=(
                                f"Réponse `back` longue ({len(card.back)} > 250 car.) sur "
                                f"`{card.id or f'carte #{idx + 1}'}`."
                            ),
                        )
                    )
                elif card.type == "cloze":
                    tokens = parse_cloze_tokens(card.front)
                    for tok in tokens:
                        if len(tok.answer) > 250:
                            issues.append(
                                ValidationIssue(
                                    severity="warning",
                                    code="ANSWER_LENGTH_WARNING",
                                    file=rel_cards,
                                    line=card_line,
                                    message=(
                                        f"Segment `c{tok.index}` long ({len(tok.answer)} > 250 "
                                        f"car.) sur `{card.id or f'carte #{idx + 1}'}`."
                                    ),
                                )
                            )
                        if tok.hint is not None and not _is_allowed_cloze_hint(tok.hint):
                            issues.append(
                                ValidationIssue(
                                    severity="warning",
                                    code="CLOZE_HINT_WARNING",
                                    file=rel_cards,
                                    line=card_line,
                                    message=(
                                        f"Indice Cloze `{tok.hint}` déconseillé sur "
                                        f"`c{tok.index}` (`{card.id or f'carte #{idx + 1}'}`) : "
                                        "omettez l'indice par défaut ou utilisez une "
                                        "méta-catégorie de format (`sigle`, `nombre`, "
                                        "`pourcentage`, `date`, `formule`, ou choix "
                                        "`X ou Y ?`), jamais un synonyme."
                                    ),
                                )
                            )
                    by_index: dict[int, list[str]] = {}
                    for tok in tokens:
                        by_index.setdefault(tok.index, []).append(tok.answer)
                    for c_idx, answers in sorted(by_index.items()):
                        visible_chunks: list[str] = []
                        pos = 0
                        for tok in tokens:
                            visible_chunks.append(card.front[pos : tok.start])
                            if tok.index != c_idx:
                                visible_chunks.append(tok.answer)
                            pos = tok.end
                        visible_chunks.append(card.front[pos:])
                        visible_norm = normalize_search_text(" ".join(visible_chunks))
                        for ans in answers:
                            ans_norm = normalize_search_text(ans)
                            if len(ans_norm) >= 3 and re.search(
                                rf"\b{re.escape(ans_norm)}\b", visible_norm
                            ):
                                issues.append(
                                    ValidationIssue(
                                        severity="warning",
                                        code="CLOZE_SELF_DISCLOSURE_WARNING",
                                        file=rel_cards,
                                        line=card_line,
                                        message=(
                                            f"Le segment caché `{ans}` (`c{c_idx}`) réapparaît "
                                            "en clair dans le reste du recto (vérification HITL)."
                                        ),
                                    )
                                )
                                break

            total_cards = len(cards_file.cards)
            if meta.schema_version == 1:
                if not (V1_MIN_CARDS <= total_cards <= V1_MAX_CARDS):
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="V1_CARDS_COUNT_OUT_OF_RANGE",
                            file=rel_cards,
                            line=1,
                            message=(
                                f"En `schema_version: 1`, `flashcards.yaml` doit compter entre "
                                f"{V1_MIN_CARDS} et {V1_MAX_CARDS} cartes (trouvé : {total_cards})."
                            ),
                        )
                    )
                for concept in meta.key_concepts:
                    if concept.concept_id not in covered_concepts:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="UNCOVERED_CONCEPT",
                                file=rel_cards,
                                line=None,
                                message=(
                                    f"Le concept clé `{concept.concept_id}` de `meta.yaml` n'est "
                                    "couvert par aucune carte dans `flashcards.yaml`."
                                ),
                            )
                        )
            else:
                for concept in meta.key_concepts:
                    c_cnt = cards_per_concept[concept.concept_id]
                    if c_cnt < MIN_ITEMS_PER_CONCEPT:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CONCEPT_TOO_FEW_CARDS",
                                file=rel_cards,
                                line=None,
                                message=(
                                    f"Le concept `{concept.concept_id}` ne possède que {c_cnt} "
                                    f"carte(s) dans `flashcards.yaml` (minimum requis : "
                                    f"{MIN_ITEMS_PER_CONCEPT}, cible : "
                                    f"{MIN_ITEMS_PER_CONCEPT}..{TARGET_MAX_ITEMS_PER_CONCEPT})."
                                ),
                            )
                        )
                    elif c_cnt > HARD_MAX_ITEMS_PER_CONCEPT:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CONCEPT_TOO_MANY_CARDS",
                                file=rel_cards,
                                line=None,
                                message=(
                                    f"Le concept `{concept.concept_id}` concentre {c_cnt} cartes "
                                    f"(`> {HARD_MAX_ITEMS_PER_CONCEPT}`) : scindez cette notion "
                                    "trop vaste en deux `key_concepts` distincts dans `meta.yaml`."
                                ),
                            )
                        )
                    elif c_cnt > TARGET_MAX_ITEMS_PER_CONCEPT:
                        issues.append(
                            ValidationIssue(
                                severity="warning",
                                code="CONCEPT_DENSITY_WARNING",
                                file=rel_cards,
                                line=None,
                                message=(
                                    f"Le concept `{concept.concept_id}` compte {c_cnt} cartes "
                                    f"(cible recommandée : "
                                    f"{MIN_ITEMS_PER_CONCEPT}..{TARGET_MAX_ITEMS_PER_CONCEPT}, "
                                    f"tolérance max : {HARD_MAX_ITEMS_PER_CONCEPT})."
                                ),
                            )
                        )

            if total_cards > 0:
                essentiel_count = sum(1 for c in cards_file.cards if c.priority == "essentiel")
                approf_count = total_cards - essentiel_count
                essentiel_ratio = essentiel_count / total_cards
                if approf_count == 0 or essentiel_ratio < 0.50 or essentiel_ratio > 0.90:
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="PRIORITY_BALANCE_WARNING",
                            file=rel_cards,
                            line=None,
                            message=(
                                f"Répartition des priorités déséquilibrée "
                                f"({essentiel_count}/{total_cards} `essentiel`, soit "
                                f"{essentiel_ratio * 100:.0f} % ; cible recommandée ~70 % "
                                "`essentiel` / ~30 % `approfondissement`)."
                            ),
                        )
                    )

    # Validation de `quiz.yaml`
    if quiz_path.is_file():
        raw_quiz = load_yaml_with_lines(quiz_path)
        rel_quiz = _rel_str(quiz_path, repo_root)
        try:
            quiz_file = QuizFile.model_validate(raw_quiz)
        except ValidationError as exc:
            issues.extend(_pydantic_issues(exc, raw_quiz, rel_quiz))
            quiz_file = None

        if quiz_file is not None:
            existing_quiz_seqs = [
                int(m.group(1))
                for q in quiz_file.questions
                if q.id and q.id.startswith(f"{prefix}-q") and (m := QUIZ_ID_RE.match(q.id))
            ]
            running_q_seq = max([meta.last_quiz_seq, *existing_quiz_seqs])
            missing_q_assignments: list[tuple[int, str]] = []
            for idx, question in enumerate(quiz_file.questions):
                if question.id is None:
                    running_q_seq += 1
                    while f"{prefix}-q{running_q_seq:04d}" in retired_set:
                        running_q_seq += 1
                    missing_q_assignments.append((idx, f"{prefix}-q{running_q_seq:04d}"))
            final_expected_quiz_seq = running_q_seq
            missing_q_map = dict(missing_q_assignments)

            seen_quiz_ids: set[str] = set()
            seen_quiz_prompts: set[tuple[Any, ...]] = set()
            quiz_covered_concepts: set[str] = set()
            quiz_per_concept: Counter[str] = Counter()
            for idx, question in enumerate(quiz_file.questions):
                q_line = _resolve_loc_line(raw_quiz, ("questions", idx))
                q_occ_sig = tuple(_occlusion_sig(b) for b in question.occlusions)
                q_prompt_sig = (
                    normalize_search_text(question.question),
                    question.asset_id,
                    q_occ_sig,
                )
                if q_prompt_sig in seen_quiz_prompts:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DUPLICATE_QUIZ_QUESTION",
                            file=rel_quiz,
                            line=q_line,
                            message=(
                                f"Énoncé de question QCM en doublon sur "
                                f"`{question.id or f'question #{idx + 1}'}`."
                            ),
                        )
                    )
                seen_quiz_prompts.add(q_prompt_sig)

                for q_seg in (question.question, *question.choices, question.explanation):
                    parity_err = _check_inline_math_parity(md, q_seg)
                    if parity_err is not None:
                        exp_i, got_i = parity_err
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="QUIZ_MATH_NOT_RENDERED",
                                file=rel_quiz,
                                line=q_line,
                                message=(
                                    f"Formule `\\(...\\)` altérée par Markdown sur "
                                    f"`{question.id or f'question #{idx + 1}'}` "
                                    f"(attendu : {exp_i}, rendu : {got_i})."
                                ),
                            )
                        )
                        break

                if question.concept_id not in concept_levels:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="UNKNOWN_CONCEPT_ID",
                            file=rel_quiz,
                            line=q_line,
                            message=(
                                f"`concept_id` inconnu ({question.concept_id!r}) ; "
                                "déclarez-le dans `meta.yaml -> key_concepts`."
                            ),
                        )
                    )
                else:
                    quiz_covered_concepts.add(question.concept_id)
                    quiz_per_concept[question.concept_id] += 1
                    expected_lvl = concept_levels[question.concept_id]
                    if question.reperes_level != expected_lvl:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CONCEPT_LEVEL_MISMATCH",
                                file=rel_quiz,
                                line=q_line,
                                message=(
                                    f"`reperes_level` ({question.reperes_level!r}) diffère du "
                                    f"niveau du concept `{question.concept_id}` ({expected_lvl!r})."
                                ),
                            )
                        )

                if question.asset_id is not None and question.asset_id not in declared_assets:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="UNKNOWN_ASSET_ID",
                            file=rel_quiz,
                            line=q_line,
                            message=(
                                f"`asset_id` ({question.asset_id!r}) absent de `assets.yaml`."
                            ),
                        )
                    )
                elif (
                    question.asset_id is not None
                    and asset_has_labels.get(question.asset_id) is False
                    and any(b.role == "target" for b in question.occlusions)
                ):
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="UNLABELED_ASSET_MASK_WARNING",
                            file=rel_quiz,
                            line=q_line,
                            message=(
                                f"L'illustration `{question.asset_id}` est muette "
                                f"(`has_labels: false`) sur "
                                f"`{question.id or f'question #{idx + 1}'}` : utilisez "
                                "`role: 'pointer'` (flèche) au lieu d'un masque `role: 'target'`."
                            ),
                        )
                    )

                if question.id is None:
                    exp_qid = missing_q_map[idx]
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="MISSING_QUIZ_ID",
                            file=rel_quiz,
                            line=q_line,
                            message=(
                                f'Champ `id` manquant : renseignez `id: "{exp_qid}"` et mettez '
                                f"à jour `last_quiz_seq: {final_expected_quiz_seq}` dans "
                                f"`meta.yaml` (ou exécutez `uv run osarai assign-ids --theme "
                                f"{_rel_str(theme_dir, repo_root)}`)."
                            ),
                            expected_id=exp_qid,
                            expected_seq_field="last_quiz_seq",
                            expected_seq_value=final_expected_quiz_seq,
                        )
                    )
                else:
                    if not question.id.startswith(f"{prefix}-q"):
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="QUIZ_ID_PREFIX_MISMATCH",
                                file=rel_quiz,
                                line=q_line,
                                message=(
                                    f"`id` ({question.id!r}) ne commence pas par `{prefix}-q`."
                                ),
                            )
                        )
                    else:
                        q_seq = int(QUIZ_ID_RE.match(question.id).group(1))  # type: ignore[union-attr]
                        if q_seq < 1 or q_seq > meta.last_quiz_seq:
                            issues.append(
                                ValidationIssue(
                                    severity="error",
                                    code="QUIZ_SEQ_OUT_OF_RANGE",
                                    file=rel_quiz,
                                    line=q_line,
                                    message=(
                                        f"`{question.id}` dépasse `meta.last_quiz_seq` "
                                        f"({meta.last_quiz_seq}) ; réglez `last_quiz_seq: "
                                        f"{max(existing_quiz_seqs)}` dans `meta.yaml`."
                                    ),
                                    expected_seq_field="last_quiz_seq",
                                    expected_seq_value=max(existing_quiz_seqs),
                                )
                            )
                    if question.id in seen_quiz_ids:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="DUPLICATE_QUIZ_ID",
                                file=rel_quiz,
                                line=q_line,
                                message=f"Identifiant de QCM dupliqué : `{question.id}`.",
                            )
                        )
                    seen_quiz_ids.add(question.id)
                    if question.id in retired_set:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="ACTIVE_ID_IN_RETIRED",
                                file=rel_quiz,
                                line=q_line,
                                message=(
                                    f"Conflit `active_ids ∩ retired_ids` : `{question.id}` figure "
                                    "à la fois dans `quiz.yaml` et `retired_ids`."
                                ),
                            )
                        )

            total_quiz = len(quiz_file.questions)
            if meta.schema_version == 1:
                if not (V1_MIN_QUIZ <= total_quiz <= V1_MAX_QUIZ):
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="V1_QUIZ_COUNT_OUT_OF_RANGE",
                            file=rel_quiz,
                            line=1,
                            message=(
                                f"En `schema_version: 1`, `quiz.yaml` doit compter entre "
                                f"{V1_MIN_QUIZ} et {V1_MAX_QUIZ} questions "
                                f"(trouvé : {total_quiz})."
                            ),
                        )
                    )
                for concept in meta.key_concepts:
                    if concept.concept_id not in quiz_covered_concepts:
                        issues.append(
                            ValidationIssue(
                                severity="warning",
                                code="UNCOVERED_CONCEPT_IN_QUIZ",
                                file=rel_quiz,
                                line=None,
                                message=(
                                    f"Le concept clé `{concept.concept_id}` de `meta.yaml` n'est "
                                    "couvert par aucune question dans `quiz.yaml`."
                                ),
                            )
                        )
            else:
                for concept in meta.key_concepts:
                    q_cnt = quiz_per_concept[concept.concept_id]
                    if q_cnt < MIN_ITEMS_PER_CONCEPT:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CONCEPT_TOO_FEW_QUIZ",
                                file=rel_quiz,
                                line=None,
                                message=(
                                    f"Le concept `{concept.concept_id}` ne possède que {q_cnt} "
                                    f"question(s) dans `quiz.yaml` (minimum requis : "
                                    f"{MIN_ITEMS_PER_CONCEPT}, cible : "
                                    f"{MIN_ITEMS_PER_CONCEPT}..{TARGET_MAX_ITEMS_PER_CONCEPT})."
                                ),
                            )
                        )
                    elif q_cnt > HARD_MAX_ITEMS_PER_CONCEPT:
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code="CONCEPT_TOO_MANY_QUIZ",
                                file=rel_quiz,
                                line=None,
                                message=(
                                    f"Le concept `{concept.concept_id}` concentre {q_cnt} "
                                    f"questions QCM (`> {HARD_MAX_ITEMS_PER_CONCEPT}`) : scindez "
                                    "cette notion trop vaste en deux `key_concepts` dans "
                                    "`meta.yaml`."
                                ),
                            )
                        )
                    elif q_cnt > TARGET_MAX_ITEMS_PER_CONCEPT:
                        issues.append(
                            ValidationIssue(
                                severity="warning",
                                code="CONCEPT_DENSITY_WARNING",
                                file=rel_quiz,
                                line=None,
                                message=(
                                    f"Le concept `{concept.concept_id}` compte {q_cnt} questions "
                                    f"QCM (cible recommandée : "
                                    f"{MIN_ITEMS_PER_CONCEPT}..{TARGET_MAX_ITEMS_PER_CONCEPT}, "
                                    f"tolérance max : {HARD_MAX_ITEMS_PER_CONCEPT})."
                                ),
                            )
                        )

            if total_quiz >= 2:
                distinct_difficulties = {q.difficulty for q in quiz_file.questions}
                if len(distinct_difficulties) < 2:
                    issues.append(
                        ValidationIssue(
                            severity="warning",
                            code="QUIZ_DIFFICULTY_WARNING",
                            file=rel_quiz,
                            line=None,
                            message=(
                                "Toutes les questions du QCM ont le même niveau de difficulté ; "
                                "panachez `facile`, `moyen` et `difficile`."
                            ),
                        )
                    )

    # Validation de `resources.yaml` contre `sources.yaml`
    if resources_path.is_file():
        raw_res = load_yaml_with_lines(resources_path)
        rel_res = _rel_str(resources_path, repo_root)
        try:
            res_file = ResourcesFile.model_validate(
                raw_res,
                context={"allow_empty_resources": allow_empty_resources},
            )
        except ValidationError as exc:
            issues.extend(_pydantic_issues(exc, raw_res, rel_res))
            res_file = None

        if res_file is not None:
            for idx, entry in enumerate(res_file.resources):
                r_line = _resolve_loc_line(raw_res, ("resources", idx))
                if not sources.is_allowed_resource_domain(entry.url):
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DISALLOWED_RESOURCE_DOMAIN",
                            file=rel_res,
                            line=r_line,
                            message=(
                                f"Le domaine `{normalize_hostname(entry.url)}` n'est pas autorisé "
                                "dans `resources.yaml` selon `sources.yaml`."
                            ),
                        )
                    )
                if entry.channel_url and not sources.is_allowed_youtube_channel(entry.channel_url):
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DISALLOWED_YOUTUBE_CHANNEL",
                            file=rel_res,
                            line=r_line,
                            message=(
                                f"Chaîne YouTube `{entry.channel_url}` absente de "
                                "`sources.yaml -> allowed_youtube_channel_urls`."
                            ),
                        )
                    )

    if curriculum_theme is not None and meta.schema_version >= 2:
        issues.extend(
            _validate_attendus_lexical_coverage(
                meta=meta,
                curriculum_theme=curriculum_theme,
                summary_path=summary_path,
                cards_file=cards_file,
                quiz_file=quiz_file,
                rel_meta=rel_meta,
            )
        )

    return issues


def _validate_attendus_lexical_coverage(
    *,
    meta: ThemeMeta,
    curriculum_theme: CurriculumTheme,
    summary_path: Path,
    cards_file: FlashcardsFile | None,
    quiz_file: QuizFile | None,
    rel_meta: str,
) -> list[ValidationIssue]:
    """Vérifie hors-ligne le recouvrement lexical des `attendus_bo` et l'équilibre du `title`."""
    issues: list[ValidationIssue] = []
    summary_text = summary_path.read_text(encoding="utf-8") if summary_path.is_file() else ""
    summary_stems = extract_pedagogical_stems(summary_text)

    cards_by_concept: dict[str, list[str]] = {}
    all_exercise_stems: list[set[str]] = []
    if cards_file is not None:
        for card in cards_file.cards:
            c_txt = f"{card.front} {card.back} {card.explanation or ''}"
            cards_by_concept.setdefault(card.concept_id, []).append(c_txt)
            all_exercise_stems.append(extract_pedagogical_stems(c_txt))

    quiz_by_concept: dict[str, list[str]] = {}
    if quiz_file is not None:
        for question in quiz_file.questions:
            q_txt = f"{question.question} {' '.join(question.choices)} {question.explanation}"
            quiz_by_concept.setdefault(question.concept_id, []).append(q_txt)
            all_exercise_stems.append(extract_pedagogical_stems(q_txt))

    total_att = len(curriculum_theme.attendus_bo)
    for att_idx, att_text in enumerate(curriculum_theme.attendus_bo, start=1):
        att_stems = extract_pedagogical_stems(att_text)
        if len(att_stems) < 4:
            continue
        linked_concepts = [
            c.concept_id
            for c in meta.key_concepts
            if c.attendus_indices is not None and att_i_in(att_idx, c.attendus_indices, total_att)
        ]
        if not linked_concepts:
            continue
        linked_texts = [summary_text]
        for cid in linked_concepts:
            linked_texts.extend(cards_by_concept.get(cid, ()))
            linked_texts.extend(quiz_by_concept.get(cid, ()))
        corpus_stems = summary_stems | extract_pedagogical_stems(" ".join(linked_texts))
        matched = att_stems & corpus_stems
        recall = len(matched) / len(att_stems)
        if recall < 0.25:
            missing_sample = ", ".join(sorted(att_stems - corpus_stems)[:6])
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="ATTENDU_LEXICAL_GAP_WARNING",
                    file=rel_meta,
                    line=1,
                    message=(
                        f"Recouvrement lexical faible ({recall * 100:.0f} %) sur l'attendu "
                        f"officiel #{att_idx} (radicaux absents du cours et des exercices liés : "
                        f"{missing_sample})."
                    ),
                )
            )

    # Contrôle d'équilibre des pôles coordonnés d'un titre `X et Y`
    if " et " in meta.title and len(all_exercise_stems) >= 12:
        left_part, right_part = meta.title.split(" et ", 1)
        left_pole = left_part.strip()
        right_pole = right_part.strip()
        if re.match(r"^(?:de|du|des|d['’]|à|au|aux)\b", right_pole, flags=re.IGNORECASE):
            m_left = re.match(
                r"^.+?\b(?:de|du|des|d['’]|à|au|aux)\s+(.+)$",
                left_pole,
                flags=re.IGNORECASE,
            )
            if m_left:
                left_pole = m_left.group(1).strip()
        left_stems = extract_pedagogical_stems(left_pole)
        right_stems = extract_pedagogical_stems(right_pole)
        only_left = left_stems - right_stems
        only_right = right_stems - left_stems
        if only_left and only_right:
            total_ex = len(all_exercise_stems)
            left_hits = sum(1 for ex_s in all_exercise_stems if ex_s & only_left)
            right_hits = sum(1 for ex_s in all_exercise_stems if ex_s & only_right)
            left_ratio = left_hits / total_ex
            right_ratio = right_hits / total_ex
            low_ratio = min(left_ratio, right_ratio)
            high_ratio = max(left_ratio, right_ratio)
            if low_ratio < 0.12 and high_ratio >= max(0.35, 4.0 * max(low_ratio, 0.01)):
                weak_pole = left_pole if left_ratio <= right_ratio else right_pole
                issues.append(
                    ValidationIssue(
                        severity="warning",
                        code="TITLE_POLE_IMBALANCE_WARNING",
                        file=rel_meta,
                        line=1,
                        message=(
                            f"Déséquilibre marqué entre les deux volets du titre `{meta.title}` : "
                            f"le volet `{weak_pole}` n'apparaît que dans "
                            f"{min(left_hits, right_hits)}/{total_ex} exercices contre "
                            f"{max(left_hits, right_hits)}/{total_ex} pour l'autre volet."
                        ),
                    )
                )

    return issues


def att_i_in(att_idx: int, indices: list[int], total_att: int) -> bool:
    return 1 <= att_idx <= total_att and att_idx in indices


def validate_target(
    repo_root: Path,
    theme_dir: Path | None = None,
    against_ref: str | None = None,
    allow_empty_resources: bool = False,
) -> ValidationReport:
    """Valide hors-ligne `sources.yaml`, `curriculum/` et un thème ou l'ensemble de `content/`."""
    report = ValidationReport()

    sources_path = repo_root / "sources.yaml"
    if not sources_path.is_file():
        report.issues.append(
            ValidationIssue(
                severity="error",
                code="MISSING_SOURCES_POLICY",
                file="sources.yaml",
                line=None,
                message="Fichier `sources.yaml` introuvable à la racine du dépôt.",
            )
        )
        return report

    raw_sources = load_yaml_with_lines(sources_path)
    try:
        sources = SourcesPolicy.model_validate(raw_sources)
    except ValidationError as exc:
        report.issues.extend(_pydantic_issues(exc, raw_sources, "sources.yaml"))
        return report

    if theme_dir is None:
        report.issues.extend(_validate_release_metadata(repo_root))

    # Validation optionnelle de `curriculum/sources/bo_manifest.yaml`
    bo_manifest_path = repo_root / "curriculum" / "sources" / "bo_manifest.yaml"
    if bo_manifest_path.is_file():
        raw_manifest = load_yaml_with_lines(bo_manifest_path)
        rel_manifest = _rel_str(bo_manifest_path, repo_root)
        try:
            manifest = BoManifest.model_validate(raw_manifest)
        except ValidationError as exc:
            report.issues.extend(_pydantic_issues(exc, raw_manifest, rel_manifest))
        else:
            for s_idx, subj in enumerate(manifest.subjects):
                for d_idx, doc in enumerate(subj.documents):
                    doc_line = _resolve_loc_line(
                        raw_manifest, ("subjects", s_idx, "documents", d_idx)
                    )
                    if not doc.sha256:
                        report.issues.append(
                            ValidationIssue(
                                severity="error",
                                code="BO_SHA256_MISSING",
                                file=rel_manifest,
                                line=doc_line,
                                message=(
                                    f"`sha256` manquant pour `{doc.title}` ; exécutez "
                                    f"`uv run osarai sync-bo --cycle {subj.cycle} "
                                    f"--subject {subj.subject}`."
                                ),
                            )
                        )
                    rule = sources.find_domain_rule(doc.url)
                    if rule is None or rule.adapter != "eduscol_bo":
                        report.issues.append(
                            ValidationIssue(
                                severity="error",
                                code="DISALLOWED_BO_DOMAIN",
                                file=rel_manifest,
                                line=doc_line,
                                message=(
                                    f"L'URL BO `{doc.url}` ne relève pas d'un domaine "
                                    "`eduscol_bo` dans `sources.yaml`."
                                ),
                            )
                        )

    # Chargement et validation de `curriculum/<cycle>/<matiere>.yaml`
    curriculum_index: dict[tuple[str, str, str], CurriculumTheme] = {}
    curriculum_root = repo_root / "curriculum"
    if curriculum_root.is_dir():
        for curr_file_path in sorted(curriculum_root.glob("cycle-*/*.yaml")):
            raw_curr = load_yaml_with_lines(curr_file_path)
            rel_curr = _rel_str(curr_file_path, repo_root)
            try:
                curr = CurriculumFile.model_validate(raw_curr)
            except ValidationError as exc:
                report.issues.extend(_pydantic_issues(exc, raw_curr, rel_curr))
                continue

            expected_cycle = curr_file_path.parent.name
            expected_subject = curr_file_path.stem
            if (curr.cycle, curr.subject) != (expected_cycle, expected_subject):
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="CURRICULUM_PATH_MISMATCH",
                        file=rel_curr,
                        line=1,
                        message=(
                            f"`{rel_curr}` déclare `{curr.cycle}/{curr.subject}` au lieu de "
                            f"`{expected_cycle}/{expected_subject}`."
                        ),
                    )
                )
            for b_idx, bo_src in enumerate(curr.bo_sources):
                b_rule = sources.find_domain_rule(bo_src.url)
                if b_rule is None or b_rule.adapter != "eduscol_bo":
                    report.issues.append(
                        ValidationIssue(
                            severity="error",
                            code="DISALLOWED_BO_DOMAIN",
                            file=rel_curr,
                            line=_resolve_loc_line(raw_curr, ("bo_sources", b_idx)),
                            message=(
                                f"`bo_sources[{b_idx}].url` (`{bo_src.url}`) hors domaines "
                                "`eduscol_bo` de `sources.yaml`."
                            ),
                        )
                    )
            for th in curr.themes:
                curriculum_index[(curr.cycle, curr.subject, th.theme_slug)] = th

    # Découverte des dossiers de thèmes à valider
    theme_dirs: list[Path] = []
    if theme_dir is not None:
        resolved_theme = theme_dir if theme_dir.is_absolute() else (repo_root / theme_dir)
        if not resolved_theme.is_dir():
            report.issues.append(
                ValidationIssue(
                    severity="error",
                    code="THEME_DIR_NOT_FOUND",
                    file=_rel_str(resolved_theme, repo_root),
                    line=None,
                    message=f"Dossier de thème introuvable : `{resolved_theme}`.",
                )
            )
            return report
        theme_dirs.append(resolved_theme)
    else:
        content_root = repo_root / "content"
        if content_root.is_dir():
            for cycle_dir in sorted(content_root.iterdir()):
                if not cycle_dir.is_dir() or cycle_dir.name.startswith("."):
                    continue
                for subject_dir in sorted(cycle_dir.iterdir()):
                    if not subject_dir.is_dir() or subject_dir.name.startswith("."):
                        continue
                    for candidate_theme in sorted(subject_dir.iterdir()):
                        if candidate_theme.is_dir() and not candidate_theme.name.startswith("."):
                            theme_dirs.append(candidate_theme)

    for t_dir in theme_dirs:
        report.checked_themes += 1
        rel_parts = _rel_str(t_dir, repo_root).split("/")
        curr_theme: CurriculumTheme | None = None
        if len(rel_parts) == 4 and rel_parts[0] == "content":
            key = (rel_parts[1], rel_parts[2], rel_parts[3])
            curr_theme = curriculum_index.get(key)
            if curr_theme is None:
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="UNREGISTERED_THEME",
                        file=_rel_str(t_dir / "meta.yaml", repo_root),
                        line=None,
                        message=(
                            f"Le thème `{'/'.join(rel_parts[1:])}` n'est pas déclaré dans "
                            f"`curriculum/{rel_parts[1]}/{rel_parts[2]}.yaml`."
                        ),
                    )
                )
        report.issues.extend(
            _validate_single_theme(
                repo_root=repo_root,
                theme_dir=t_dir,
                sources=sources,
                curriculum_theme=curr_theme,
                allow_empty_resources=allow_empty_resources,
            )
        )

    if against_ref is not None:
        report.issues.extend(check_immutable_ids_against_git(repo_root, against_ref))

    return report


def validate_feedback_file(feedback_path: Path) -> FeedbackPayload:
    """Valide un fichier JSON brut ou un texte contenant un bloc ```` ```osarai-feedback-v1 ````."""
    if not feedback_path.is_file():
        raise OsaraiError(
            f"Fichier de signalement introuvable : {feedback_path}",
            ExitCode.VALIDATION_ERROR,
            details={"file": str(feedback_path)},
        )
    size = feedback_path.stat().st_size
    if size > MAX_FEEDBACK_BYTES:
        raise OsaraiError(
            f"Fichier de signalement trop volumineux ({size} octets > 256 Ko).",
            ExitCode.VALIDATION_ERROR,
            details={"file": str(feedback_path)},
        )

    raw_text = feedback_path.read_text(encoding="utf-8").strip()
    if not raw_text:
        raise OsaraiError(
            f"Fichier de signalement vide : {feedback_path}",
            ExitCode.VALIDATION_ERROR,
            details={"file": str(feedback_path)},
        )

    if raw_text.startswith("{"):
        json_text = raw_text
    else:
        matches = FEEDBACK_BLOCK_RE.findall(raw_text)
        if len(matches) != 1:
            raise OsaraiError(
                "Attendu soit un objet JSON brut, soit exactement un bloc "
                "```` ```osarai-feedback-v1 ... ``` ````.",
                ExitCode.VALIDATION_ERROR,
                details={"file": str(feedback_path), "found_blocks": len(matches)},
            )
        json_text = matches[0].strip()

    try:
        parsed = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise OsaraiError(
            f"JSON invalide dans le bloc `osarai-feedback-v1` : {exc}",
            ExitCode.VALIDATION_ERROR,
            details={"file": str(feedback_path)},
        ) from exc

    try:
        return FeedbackPayload.model_validate(parsed)
    except ValidationError as exc:
        raise OsaraiError(
            f"Schéma `osarai-feedback-v1` invalide : {exc}",
            ExitCode.VALIDATION_ERROR,
            details={
                "file": str(feedback_path),
                "errors": [
                    {
                        "loc": ".".join(str(p) for p in err.get("loc", ())),
                        "msg": err.get("msg", ""),
                    }
                    for err in exc.errors()
                ],
            },
        ) from exc


@dataclass(slots=True)
class ThemeAuditEntry:
    """État de conformité d'un thème (`schema_version`, quotas par concept et dérive BO)."""

    theme_path: str
    schema_version: int
    latest_schema_version: int
    concepts_count: int
    cards_total: int
    cards_per_concept_min: int
    cards_per_concept_max: int
    quiz_total: int
    quiz_per_concept_min: int
    quiz_per_concept_max: int
    curriculum_status: Literal["synced", "drift", "missing_hash", "unregistered"]
    expected_curriculum_sha256: str | None
    needs_update: bool
    reasons: list[str] = field(default_factory=list)

    @property
    def cards_per_concept_min_max(self) -> str:
        return f"{self.cards_per_concept_min}..{self.cards_per_concept_max}"

    @property
    def quiz_per_concept_min_max(self) -> str:
        return f"{self.quiz_per_concept_min}..{self.quiz_per_concept_max}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "theme_path": self.theme_path,
            "schema_version": self.schema_version,
            "latest_schema_version": self.latest_schema_version,
            "concepts_count": self.concepts_count,
            "cards_total": self.cards_total,
            "cards_per_concept_min": self.cards_per_concept_min,
            "cards_per_concept_max": self.cards_per_concept_max,
            "cards_per_concept_min_max": self.cards_per_concept_min_max,
            "quiz_total": self.quiz_total,
            "quiz_per_concept_min": self.quiz_per_concept_min,
            "quiz_per_concept_max": self.quiz_per_concept_max,
            "quiz_per_concept_min_max": self.quiz_per_concept_min_max,
            "curriculum_status": self.curriculum_status,
            "expected_curriculum_sha256": self.expected_curriculum_sha256,
            "needs_update": self.needs_update,
            "reasons": list(self.reasons),
        }


def audit_themes(
    repo_root: Path,
    theme_dir: Path | None = None,
    outdated_only: bool = False,
) -> list[ThemeAuditEntry]:
    """Dresse l'inventaire des thèmes de `content/` (`schema_version`, quotas et dérive BO)."""
    curriculum_index: dict[tuple[str, str, str], CurriculumTheme] = {}
    curriculum_root = repo_root / "curriculum"
    if curriculum_root.is_dir():
        for curr_file_path in sorted(curriculum_root.glob("cycle-*/*.yaml")):
            raw_curr = load_yaml_with_lines(curr_file_path)
            try:
                curr = CurriculumFile.model_validate(raw_curr)
            except ValidationError as exc:
                raise OsaraiError(
                    f"Fichier curriculum invalide ({curr_file_path}) : {exc}",
                    ExitCode.VALIDATION_ERROR,
                    details={"file": _rel_str(curr_file_path, repo_root)},
                ) from exc
            for th in curr.themes:
                curriculum_index[(curr.cycle, curr.subject, th.theme_slug)] = th

    theme_dirs: list[Path] = []
    if theme_dir is not None:
        resolved_theme = theme_dir if theme_dir.is_absolute() else (repo_root / theme_dir)
        if not resolved_theme.is_dir():
            raise OsaraiError(
                f"Dossier de thème introuvable : {resolved_theme}",
                ExitCode.VALIDATION_ERROR,
                details={"theme": str(theme_dir)},
            )
        theme_dirs.append(resolved_theme)
    else:
        content_root = repo_root / "content"
        if content_root.is_dir():
            for cycle_dir in sorted(content_root.iterdir()):
                if not cycle_dir.is_dir() or cycle_dir.name.startswith("."):
                    continue
                for subject_dir in sorted(cycle_dir.iterdir()):
                    if not subject_dir.is_dir() or subject_dir.name.startswith("."):
                        continue
                    for candidate_theme in sorted(subject_dir.iterdir()):
                        if candidate_theme.is_dir() and not candidate_theme.name.startswith("."):
                            theme_dirs.append(candidate_theme)

    entries: list[ThemeAuditEntry] = []
    for t_dir in theme_dirs:
        rel_theme = _rel_str(t_dir, repo_root)
        meta_path = t_dir / "meta.yaml"
        raw_meta = load_yaml_with_lines(meta_path)
        try:
            meta = ThemeMeta.model_validate(raw_meta)
        except ValidationError as exc:
            raise OsaraiError(
                f"`meta.yaml` invalide dans `{rel_theme}` : {exc}",
                ExitCode.VALIDATION_ERROR,
                details={"file": _rel_str(meta_path, repo_root)},
            ) from exc

        cards_per_concept: Counter[str] = Counter()
        cards_total = 0
        cards_path = t_dir / "flashcards.yaml"
        if cards_path.is_file():
            raw_cards = load_yaml_with_lines(cards_path)
            try:
                cards_file = FlashcardsFile.model_validate(raw_cards)
            except ValidationError as exc:
                raise OsaraiError(
                    f"`flashcards.yaml` invalide dans `{rel_theme}` : {exc}",
                    ExitCode.VALIDATION_ERROR,
                    details={"file": _rel_str(cards_path, repo_root)},
                ) from exc
            cards_total = len(cards_file.cards)
            for card in cards_file.cards:
                cards_per_concept[card.concept_id] += 1

        quiz_per_concept: Counter[str] = Counter()
        quiz_total = 0
        quiz_path = t_dir / "quiz.yaml"
        if quiz_path.is_file():
            raw_quiz = load_yaml_with_lines(quiz_path)
            try:
                quiz_file = QuizFile.model_validate(raw_quiz)
            except ValidationError as exc:
                raise OsaraiError(
                    f"`quiz.yaml` invalide dans `{rel_theme}` : {exc}",
                    ExitCode.VALIDATION_ERROR,
                    details={"file": _rel_str(quiz_path, repo_root)},
                ) from exc
            quiz_total = len(quiz_file.questions)
            for question in quiz_file.questions:
                quiz_per_concept[question.concept_id] += 1

        c_counts = [cards_per_concept[c.concept_id] for c in meta.key_concepts]
        q_counts = [quiz_per_concept[c.concept_id] for c in meta.key_concepts]
        c_min = min(c_counts, default=0)
        c_max = max(c_counts, default=0)
        q_min = min(q_counts, default=0)
        q_max = max(q_counts, default=0)

        curr_theme = curriculum_index.get((meta.cycle, meta.subject, meta.theme_slug))
        expected_sha: str | None = None
        curriculum_status: Literal["synced", "drift", "missing_hash", "unregistered"]
        if curr_theme is None:
            curriculum_status = "unregistered"
        else:
            expected_sha = compute_curriculum_theme_sha256(curr_theme)
            meta_excl = {WHITESPACE_RE.sub(" ", item).strip() for item in meta.scope_exclusions}
            curr_excl = {
                WHITESPACE_RE.sub(" ", item).strip() for item in curr_theme.scope_exclusions
            }
            structural_drift = (
                meta.title != curr_theme.title
                or set(meta.reperes_levels) != set(curr_theme.reperes_levels)
                or bool(curr_excl - meta_excl)
            )
            if meta.curriculum_sha256 is None:
                curriculum_status = "drift" if structural_drift else "missing_hash"
            elif meta.curriculum_sha256 != expected_sha or structural_drift:
                curriculum_status = "drift"
            else:
                curriculum_status = "synced"

        reasons: list[str] = []
        if meta.schema_version < LATEST_THEME_SCHEMA_VERSION:
            reasons.append(f"schema_version {meta.schema_version} < {LATEST_THEME_SCHEMA_VERSION}")
        if len(meta.key_concepts) < 3:
            reasons.append(f"{len(meta.key_concepts)} concept(s) clé(s) (< 3 requis en v2)")

        low_cards = sum(1 for n in c_counts if n < MIN_ITEMS_PER_CONCEPT)
        if low_cards > 0:
            reasons.append(
                f"{low_cards} concept(s) ont < {MIN_ITEMS_PER_CONCEPT} cartes (min={c_min})"
            )
        high_cards = sum(1 for n in c_counts if n > HARD_MAX_ITEMS_PER_CONCEPT)
        if high_cards > 0:
            reasons.append(
                f"{high_cards} concept(s) dépassent {HARD_MAX_ITEMS_PER_CONCEPT} cartes "
                f"(max={c_max})"
            )

        low_quiz = sum(1 for n in q_counts if n < MIN_ITEMS_PER_CONCEPT)
        if low_quiz > 0:
            reasons.append(f"{low_quiz} concept(s) ont < {MIN_ITEMS_PER_CONCEPT} QCM (min={q_min})")
        high_quiz = sum(1 for n in q_counts if n > HARD_MAX_ITEMS_PER_CONCEPT)
        if high_quiz > 0:
            reasons.append(
                f"{high_quiz} concept(s) dépassent {HARD_MAX_ITEMS_PER_CONCEPT} QCM (max={q_max})"
            )

        if curriculum_status == "drift":
            reasons.append("dérive détectée vis-à-vis de curriculum/")
        elif curriculum_status == "missing_hash" and meta.schema_version >= 2:
            reasons.append("curriculum_sha256 manquant en schema_version >= 2")
        elif curriculum_status == "unregistered":
            reasons.append("thème absent de curriculum/")

        if meta.schema_version >= 2 and curr_theme is not None:
            tot_att = len(curr_theme.attendus_bo)
            if any(c.attendus_indices is None for c in meta.key_concepts):
                reasons.append("attendus_indices manquant sur au moins un key_concept")
            else:
                cov_att = {
                    idx
                    for c in meta.key_concepts
                    for idx in (c.attendus_indices or [])
                    if 1 <= idx <= tot_att
                }
                uncovered_cnt = tot_att - len(cov_att)
                if uncovered_cnt > 0:
                    reasons.append(f"{uncovered_cnt} attendu(s) BO non couvert(s) dans meta.yaml")

        entry = ThemeAuditEntry(
            theme_path=rel_theme,
            schema_version=meta.schema_version,
            latest_schema_version=LATEST_THEME_SCHEMA_VERSION,
            concepts_count=len(meta.key_concepts),
            cards_total=cards_total,
            cards_per_concept_min=c_min,
            cards_per_concept_max=c_max,
            quiz_total=quiz_total,
            quiz_per_concept_min=q_min,
            quiz_per_concept_max=q_max,
            curriculum_status=curriculum_status,
            expected_curriculum_sha256=expected_sha,
            needs_update=bool(reasons),
            reasons=reasons,
        )
        if not outdated_only or entry.needs_update:
            entries.append(entry)

    return entries


@dataclass(slots=True)
class ThemeCoverageEntry:
    """État de publication d'un thème officiel issu de `curriculum/`."""

    theme_path: str
    cycle: str
    subject: str
    theme_slug: str
    title: str
    macro_theme_bo: str
    reperes_levels: list[str]
    status: Literal["published", "incomplete", "missing"]
    missing_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "theme_path": self.theme_path,
            "cycle": self.cycle,
            "subject": self.subject,
            "theme_slug": self.theme_slug,
            "title": self.title,
            "macro_theme_bo": self.macro_theme_bo,
            "reperes_levels": list(self.reperes_levels),
            "status": self.status,
            "missing_files": list(self.missing_files),
        }


@dataclass(slots=True)
class SubjectCoverageEntry:
    """Couverture d'un couple `(cycle, subject)` dans `curriculum/` et `content/`."""

    curriculum_path: str
    cycle: str
    subject: str
    subject_code: str
    curriculum_initialized: bool
    bo_manifest_declared: bool
    subject_label: str | None
    themes_total: int
    themes_published: int
    themes_incomplete: int
    themes_missing: int
    themes: list[ThemeCoverageEntry] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "curriculum_path": self.curriculum_path,
            "cycle": self.cycle,
            "subject": self.subject,
            "subject_code": self.subject_code,
            "curriculum_initialized": self.curriculum_initialized,
            "bo_manifest_declared": self.bo_manifest_declared,
            "subject_label": self.subject_label,
            "themes_total": self.themes_total,
            "themes_published": self.themes_published,
            "themes_incomplete": self.themes_incomplete,
            "themes_missing": self.themes_missing,
            "themes": [t.to_dict() for t in self.themes],
        }


@dataclass(slots=True)
class CoverageReport:
    """Rapport global d'avancement des programmes (`curriculum/`) et des thèmes (`content/`)."""

    cycle_filter: str | None
    subject_filter: str | None
    grade_filter: str | None
    missing_only: bool
    curricula_expected: int
    curricula_initialized: int
    curricula_missing: int
    themes_expected: int
    themes_published: int
    themes_incomplete: int
    themes_missing: int
    subjects: list[SubjectCoverageEntry] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": True,
            "filters": {
                "cycle": self.cycle_filter,
                "subject": self.subject_filter,
                "grade": self.grade_filter,
                "missing_only": self.missing_only,
            },
            "curricula_expected": self.curricula_expected,
            "curricula_initialized": self.curricula_initialized,
            "curricula_missing": self.curricula_missing,
            "themes_expected": self.themes_expected,
            "themes_published": self.themes_published,
            "themes_incomplete": self.themes_incomplete,
            "themes_missing": self.themes_missing,
            "subjects": [s.to_dict() for s in self.subjects],
        }


def audit_coverage(
    repo_root: Path,
    *,
    cycle: str | None = None,
    subject: str | None = None,
    grade: str | None = None,
    missing_only: bool = False,
) -> CoverageReport:
    """Inventorie les programmes (`curriculum/`) et thèmes (`content/`) publiés ou manquants."""
    if cycle is not None and cycle not in CYCLE_CODE_MAP:
        allowed_c = ", ".join(CYCLE_CODE_MAP)
        raise OsaraiError(
            f"`--cycle` invalide ({cycle!r}) ; valeurs attendues : {allowed_c}.",
            ExitCode.VALIDATION_ERROR,
            details={"cycle": cycle},
        )
    if subject is not None and subject not in SUBJECT_CODE_MAP:
        allowed_s = ", ".join(SUBJECT_CODE_MAP)
        raise OsaraiError(
            f"`--subject` invalide ({subject!r}) ; valeurs attendues : {allowed_s}.",
            ExitCode.VALIDATION_ERROR,
            details={"subject": subject},
        )
    if grade is not None and grade not in GRADE_ORDER:
        allowed_g = ", ".join(GRADE_ORDER)
        raise OsaraiError(
            f"`--grade` invalide ({grade!r}) ; valeurs attendues : {allowed_g}.",
            ExitCode.VALIDATION_ERROR,
            details={"grade": grade},
        )

    if grade is not None:
        grade_cycle = next(c for c, gs in CYCLE_GRADES.items() if grade in gs)
        if cycle is not None and cycle != grade_cycle:
            raise OsaraiError(
                f"Le niveau `{grade}` relève de `{grade_cycle}` "
                f"(incompatible avec `--cycle {cycle}`).",
                ExitCode.VALIDATION_ERROR,
                details={"cycle": cycle, "grade": grade},
            )
        target_cycles = [grade_cycle]
    elif cycle is not None:
        target_cycles = [cycle]
    else:
        target_cycles = list(CYCLE_CODE_MAP)

    if (
        subject is not None
        and len(target_cycles) == 1
        and subject not in EXPECTED_SUBJECTS_BY_CYCLE[target_cycles[0]]  # type: ignore[index]
    ):
        raise OsaraiError(
            f"La matière `{subject}` n'est pas une discipline autonome de `{target_cycles[0]}`.",
            ExitCode.VALIDATION_ERROR,
            details={"cycle": target_cycles[0], "subject": subject},
        )

    bo_declared_pairs: set[tuple[str, str]] = set()
    bo_manifest_path = repo_root / "curriculum" / "sources" / "bo_manifest.yaml"
    if bo_manifest_path.is_file():
        raw_manifest = load_yaml_with_lines(bo_manifest_path)
        try:
            manifest = BoManifest.model_validate(raw_manifest)
        except ValidationError as exc:
            raise OsaraiError(
                f"`bo_manifest.yaml` invalide ({bo_manifest_path}) : {exc}",
                ExitCode.VALIDATION_ERROR,
                details={"file": _rel_str(bo_manifest_path, repo_root)},
            ) from exc
        for b_subj in manifest.subjects:
            bo_declared_pairs.add((b_subj.cycle, b_subj.subject))

    curricula_expected = 0
    curricula_initialized = 0
    curricula_missing = 0
    themes_expected = 0
    themes_published = 0
    themes_incomplete = 0
    themes_missing = 0
    subjects_out: list[SubjectCoverageEntry] = []

    for cyc in target_cycles:
        expected_subjects = EXPECTED_SUBJECTS_BY_CYCLE[cyc]  # type: ignore[index]
        for subj in expected_subjects:
            if subject is not None and subj != subject:
                continue

            curricula_expected += 1
            curr_rel = f"curriculum/{cyc}/{subj}.yaml"
            curr_path = repo_root / "curriculum" / cyc / f"{subj}.yaml"
            bo_declared = (cyc, subj) in bo_declared_pairs

            if not curr_path.is_file():
                curricula_missing += 1
                subjects_out.append(
                    SubjectCoverageEntry(
                        curriculum_path=curr_rel,
                        cycle=cyc,
                        subject=subj,
                        subject_code=SUBJECT_CODE_MAP[subj],
                        curriculum_initialized=False,
                        bo_manifest_declared=bo_declared,
                        subject_label=None,
                        themes_total=0,
                        themes_published=0,
                        themes_incomplete=0,
                        themes_missing=0,
                        themes=[],
                    )
                )
                continue

            curricula_initialized += 1
            raw_curr = load_yaml_with_lines(curr_path)
            try:
                curr = CurriculumFile.model_validate(raw_curr)
            except ValidationError as exc:
                raise OsaraiError(
                    f"Fichier curriculum invalide ({curr_path}) : {exc}",
                    ExitCode.VALIDATION_ERROR,
                    details={"file": curr_rel},
                ) from exc

            scoped_themes = [
                th for th in curr.themes if grade is None or grade in th.reperes_levels
            ]
            s_pub = 0
            s_inc = 0
            s_mis = 0
            theme_entries: list[ThemeCoverageEntry] = []

            for th in scoped_themes:
                t_rel = f"content/{cyc}/{subj}/{th.theme_slug}"
                t_dir = repo_root / "content" / cyc / subj / th.theme_slug
                missing_files: list[str] = []
                status: Literal["published", "incomplete", "missing"]
                if not t_dir.is_dir():
                    status = "missing"
                    s_mis += 1
                else:
                    missing_files = [
                        fn for fn in REQUIRED_THEME_FILENAMES if not (t_dir / fn).is_file()
                    ]
                    if missing_files:
                        status = "incomplete"
                        s_inc += 1
                    else:
                        status = "published"
                        s_pub += 1

                if not missing_only or status != "published":
                    theme_entries.append(
                        ThemeCoverageEntry(
                            theme_path=t_rel,
                            cycle=cyc,
                            subject=subj,
                            theme_slug=th.theme_slug,
                            title=th.title,
                            macro_theme_bo=th.macro_theme_bo,
                            reperes_levels=list(th.reperes_levels),
                            status=status,
                            missing_files=missing_files,
                        )
                    )

            s_tot = len(scoped_themes)
            themes_expected += s_tot
            themes_published += s_pub
            themes_incomplete += s_inc
            themes_missing += s_mis

            if not missing_only or (s_inc + s_mis) > 0:
                subjects_out.append(
                    SubjectCoverageEntry(
                        curriculum_path=curr_rel,
                        cycle=cyc,
                        subject=subj,
                        subject_code=SUBJECT_CODE_MAP[subj],
                        curriculum_initialized=True,
                        bo_manifest_declared=bo_declared,
                        subject_label=curr.subject_label,
                        themes_total=s_tot,
                        themes_published=s_pub,
                        themes_incomplete=s_inc,
                        themes_missing=s_mis,
                        themes=theme_entries,
                    )
                )

    return CoverageReport(
        cycle_filter=cycle,
        subject_filter=subject,
        grade_filter=grade,
        missing_only=missing_only,
        curricula_expected=curricula_expected,
        curricula_initialized=curricula_initialized,
        curricula_missing=curricula_missing,
        themes_expected=themes_expected,
        themes_published=themes_published,
        themes_incomplete=themes_incomplete,
        themes_missing=themes_missing,
        subjects=subjects_out,
    )
