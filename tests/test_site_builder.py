"""Tests unitaires et d'intégration du générateur de portail statique (`site_builder.py`)."""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

from osarai import __version__
from osarai.schemas import SourcesPolicy, normalize_search_text
from osarai.site_builder import (
    _extract_summary_description,
    _latex_to_plain_text,
    build_site,
    create_markdown_renderer,
    normalize_base_url,
)
from osarai.yaml_io import dump_yaml_roundtrip, load_yaml

EXPECTED_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "font-src 'self'; img-src 'self'; connect-src 'self'; manifest-src 'self'; "
    "base-uri 'self'; form-action 'none'"
)

SUBRESOURCE_URL_RE = re.compile(r'<(?:script|link|img)\b[^>]*\b(?:src|href)="([^"]+)"')


def test_normalize_base_url_variants() -> None:
    assert normalize_base_url("") == ""
    assert normalize_base_url("/") == ""
    assert normalize_base_url("/osarai") == "/osarai"
    assert normalize_base_url("osarai/") == "/osarai"
    assert normalize_base_url("/college/osarai/") == "/college/osarai"


def test_markdown_renderer_preserves_latex_without_eq_tags_and_escapes_html() -> None:
    md = create_markdown_renderer()
    rendered = md.render(
        "Formule en ligne \\(\\text{CO}_2 < 5\\) et <script>x</script>\n\n"
        "\\[\n\\frac{a}{b}\n\\]\n\n"
        "\\[\nx = 1\n\\] (1)\n"
    )
    assert "<eq>" not in rendered
    assert "<eqn>" not in rendered
    assert r"\(\text{CO}_2 &lt; 5\)" in rendered
    assert r"\[" in rendered and r"\]" in rendered
    assert "<script>" not in rendered
    assert "(1)" in rendered


def test_build_site_empty_repo_and_root_slash_base_url(sample_repo: Path, tmp_path: Path) -> None:
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    shutil.copy2(sample_repo / "sources.yaml", empty_repo / "sources.yaml")

    dist_dir = tmp_path / "dist_empty"
    summary = build_site(empty_repo, dist_dir, base_url="/")

    assert summary.base_url == ""
    assert summary.themes_count == 0
    assert (dist_dir / "index.html").is_file()
    assert (dist_dir / "assets" / "vendor" / "katex" / "LICENSE").is_file()
    assert len(list((dist_dir / "assets" / "vendor" / "katex" / "fonts").glob("*.woff2"))) == 20

    index_html = (dist_dir / "index.html").read_text(encoding="utf-8")
    assert "//manifest.webmanifest" not in index_html
    assert 'href="/manifest.webmanifest"' in index_html
    assert json.loads((dist_dir / "search-index.json").read_text(encoding="utf-8")) == []


def test_build_site_full_theme_csp_cloze_tasl_and_search(sample_repo: Path, tmp_path: Path) -> None:
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"

    # Enrichir summary.md (ligatures + tableau Markdown) et meta.yaml (retired_id)
    summary_path = theme_dir / "summary.md"
    summary_path.write_text(
        summary_path.read_text(encoding="utf-8")
        + "\nLe **cœur** propulse le sang tandis que l'**œsophage** appartient au tube digestif.\n"
        + "\n| Gaz | Air inspiré |\n| :--- | :--- |\n| Dioxygène | 21 % |\n",
        encoding="utf-8",
    )
    # Ajouter une carte Cloze sans indice (`[...]`) pour vérifier les deux variantes UI-A
    dump_yaml_roundtrip(
        theme_dir / "flashcards.yaml",
        lambda d: d["cards"][3].update(
            {
                "type": "cloze",
                "front": "Les alvéoles ont une paroi très {{c1::fine}}.",
                "back": "",
            }
        ),
    )
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda d: (
            d.__setitem__("last_card_seq", 21),
            d.__setitem__("retired_ids", ["c4-svt-la-respiration-c0021"]),
        ),
    )

    dist_dir = tmp_path / "dist_osarai"
    summary = build_site(
        sample_repo,
        dist_dir,
        base_url="/osarai",
        repo_url="https://github.com/Seburan/osarai",
    )
    assert summary.themes_count == 1
    assert summary.subjects_count == 1
    assert summary.base_url == "/osarai"

    # 1) Manifeste Web App préfixé par `/osarai/`
    manifest = json.loads((dist_dir / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["start_url"] == "/osarai/"
    assert manifest["scope"] == "/osarai/"
    assert manifest["lang"] == "fr"
    assert manifest["display"] == "standalone"

    # 2) Index de recherche sans double préfixe `/osarai` et recherche ligatures/accents
    search_index = json.loads((dist_dir / "search-index.json").read_text(encoding="utf-8"))
    assert len(search_index) == 1
    hit = search_index[0]
    assert hit["url"] == "/cycle-4/svt/la-respiration/"
    assert not hit["url"].startswith("/osarai")
    for query in ("coeur", "oesophage", "alveole"):
        q_norm = normalize_search_text(query)
        assert q_norm in hit["concepts_text_normalized"], f"{q_norm!r} absent de l'index"

    # 3) Page thème : CSP exacte, KaTeX local, zéro ressource externe, LaTeX, Cloze, TASL
    theme_html_path = dist_dir / "cycle-4" / "svt" / "la-respiration" / "index.html"
    assert theme_html_path.is_file()
    assert (
        dist_dir
        / "cycle-4"
        / "svt"
        / "la-respiration"
        / "assets"
        / "c4-svt-la-respiration--alveoles.webp"
    ).is_file()

    html_text = theme_html_path.read_text(encoding="utf-8")
    assert 'data-base-url="/osarai"' in html_text
    assert EXPECTED_CSP in html_text
    assert "/osarai/assets/vendor/katex/katex.min.js" in html_text
    assert "/osarai/assets/vendor/katex/contrib/auto-render.min.js" in html_text
    assert html_text.index("auto-render.min.js") < html_text.index("/osarai/assets/js/app.js")

    # Aucune sous-ressource (<script>, <link>, <img>) ne charge une URL http(s):// externe
    for sub_url in SUBRESOURCE_URL_RE.findall(html_text):
        assert not sub_url.startswith(("http://", "https://", "//")), sub_url

    # Préservation de \(...\) et \[...\] sans <eq>/<eqn> dans la Fiche de Synthèse
    assert "<eq>" not in html_text
    assert "<eqn>" not in html_text
    assert r"\(\text{O}_2\)" in html_text
    assert r"\frac{1}{2}" in html_text

    # 4ème onglet Ressources externes pré-rendu + pied de page TASL complet
    assert "https://www.lumni.fr/video/la-respiration-humaine" in html_text
    assert 'target="_blank" rel="noopener noreferrer"' in html_text
    assert "Respiration — Vikidia" in html_text
    assert "CC-BY-SA-3.0" in html_text
    assert "Wikimedia Contributor" in html_text

    # 4) Inspection de `#theme-data` : assets, retired_ids et dépliage Cloze 2 indices (#c1, #c2)
    match = re.search(
        r'<script type="application/json" id="theme-data">([\s\S]*?)</script>',
        html_text,
    )
    assert match is not None
    theme_data = json.loads(match.group(1))
    assert theme_data["retired_ids"] == ["c4-svt-la-respiration-c0021"]
    assert "alveoles" in theme_data["assets"]
    assert theme_data["assets"]["alveoles"]["width"] == 640

    cloze_items = [
        c for c in theme_data["flashcards"] if c["parent_id"] == "c4-svt-la-respiration-c0002"
    ]
    assert [c["item_id"] for c in cloze_items] == [
        "c4-svt-la-respiration-c0002#c1",
        "c4-svt-la-respiration-c0002#c2",
    ]
    assert cloze_items[0]["content_hash"] != cloze_items[1]["content_hash"]

    # Non-échappement de <span class="cloze-blank"> et <strong class="cloze-answer"> (Option UI-A)
    c1_front = cloze_items[0]["front_html"]
    c1_back = cloze_items[0]["back_html"]
    assert '<span class="cloze-blank">… <span class="cloze-hint">(gaz)</span></span>' in c1_front
    assert "&lt;span" not in c1_front
    assert r"\(\text{CO}_2\)" in c1_front  # Le trou c2 non actif affiche sa réponse au recto de c1
    assert '<strong class="cloze-answer">du dioxygène</strong>' in c1_back

    c2_front = cloze_items[1]["front_html"]
    c2_back = cloze_items[1]["back_html"]
    assert "du dioxygène" in c2_front
    assert (
        '<span class="cloze-blank">… <span class="cloze-hint">(formule)</span></span>' in c2_front
    )
    assert r'<strong class="cloze-answer">\(\text{CO}_2\)</strong>' in c2_back

    plain_cloze = next(
        c for c in theme_data["flashcards"] if c["parent_id"] == "c4-svt-la-respiration-c0004"
    )
    assert '<span class="cloze-blank">[…]</span>' in plain_cloze["front_html"]

    # 5) Bascule de thème clair/sombre, en-tête Outils, icône SVG et conformité Modern Web Guidance
    assert '<meta name="color-scheme" content="light dark">' in html_text
    assert '<meta name="text-scale" content="scale">' in html_text
    assert "/osarai/assets/js/theme-init.js" in html_text
    assert (dist_dir / "assets" / "js" / "theme-init.js").is_file()
    assert (dist_dir / "assets" / "icon.svg").is_file()
    assert 'href="/osarai/assets/icon.svg"' in html_text
    assert manifest["icons"][0]["src"] == "/osarai/assets/icon.svg"
    assert '<search class="search-wrapper">' in html_text
    assert "aria-expanded=" not in html_text
    assert 'popovertarget="header-tools-popover"' in html_text
    assert 'id="btn-theme-toggle"' in html_text
    assert "Passer au thème sombre" in html_text
    assert "Passer au thème clair" in html_text
    assert 'closedby="any"' in html_text
    assert 'hidden="until-found"' in html_text
    assert '<div class="table-wrapper" tabindex="0" role="region"' in html_text
    assert '<th scope="col"' in html_text
    assert 'data-card-filter="due" aria-pressed="true"' in html_text
    assert 'data-card-filter="a_revoir"' not in html_text
    assert 'id="btn-shuffle-cards"' not in html_text
    assert 'id="btn-shuffle-quiz"' not in html_text
    assert 'id="btn-retry-saved-missed"' not in html_text
    assert 'data-card-order="concept"' in html_text
    assert 'data-card-order="random"' in html_text
    assert 'data-quiz-mode="due" aria-pressed="true"' in html_text
    assert 'data-quiz-mode="all"' in html_text
    assert 'id="quiz-due-count"' in html_text
    assert 'id="quiz-mode-banner"' in html_text
    assert 'data-quiz-order="concept"' in html_text
    assert 'data-quiz-order="random"' in html_text
    assert 'data-quiz-difficulty="facile"' in html_text
    assert 'data-quiz-difficulty="moyen"' in html_text
    assert 'data-quiz-difficulty="difficile"' in html_text
    assert "<kbd>Espace</kbd>" in html_text
    assert "<kbd>S</kbd>" in html_text
    assert 'id="app-version"' in html_text
    assert f"v{__version__}" in html_text
    assert summary.build_sha in html_text
    assert 'href="https://github.com/Seburan/osarai/releases"' in html_text
    assert "Notes de version" in html_text
    assert (
        'id="image-zoom-body" class="zoom-body" tabindex="0" '
        'role="region" aria-labelledby="image-zoom-title"'
    ) in html_text
    assert 'class="zoom-pan-hint"' in html_text


def test_build_site_search_index_does_not_truncate_keywords_on_long_themes(
    sample_repo: Path, tmp_path: Path
) -> None:
    """Vérifie que `œsophage` et `cæcum` restent indexés sur un thème riche en termes."""
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    summary_path = theme_dir / "summary.md"
    padding = " ".join(
        f"**notion-{idx:02d}-anatomie-physiologie-cellulaire**" for idx in range(1, 25)
    )
    summary_path.write_text(
        summary_path.read_text(encoding="utf-8")
        + f"\n{padding}\n"
        + "Trajet : bouche, **œsophage**, estomac, intestin grêle, **cæcum** et côlon.\n",
        encoding="utf-8",
    )

    dist_dir = tmp_path / "dist_long_search"
    build_site(sample_repo, dist_dir, base_url="")

    search_index = json.loads((dist_dir / "search-index.json").read_text(encoding="utf-8"))
    hay = search_index[0]["concepts_text_normalized"]
    for query in ("œsophage", "oesophage", "cæcum", "caecum", "alvéole", "alveole"):
        assert normalize_search_text(query) in hay


def test_build_site_renders_unpublished_curriculum_themes_across_grades(
    sample_repo: Path, tmp_path: Path
) -> None:
    """Vérifie l'affichage grisé sans lien mort des thèmes à venir sur 6ème, 5ème et 4ème."""
    long_attendu = (
        "Expliquer comment la mise en mouvement du sang à sens unique par le cœur cloisonné "
        "dans un circuit fermé d'artères, capillaires et veines assure l'approvisionnement "
        "permanent de tous les organes en dioxygène et en nutriments solubles."
    )
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "cycle-4" / "svt.yaml",
        lambda d: (
            d["themes"].insert(
                0,
                {
                    "theme_slug": "terre-systeme-solaire",
                    "title": "La Terre dans le Système solaire",
                    "macro_theme_bo": "La planète Terre, l'environnement et l'action humaine",
                    "reperes_levels": ["5eme"],
                    "attendus_bo": ["Situer la Terre parmi les planètes telluriques et gazeuses."],
                    "scope_exclusions": ["Lois de Kepler (Lycée)."],
                },
            ),
            d["themes"].append(
                {
                    "theme_slug": "circulation-sanguine",
                    "title": "La circulation sanguine et l'effort",
                    "macro_theme_bo": "Le corps humain et la santé",
                    "reperes_levels": ["5eme"],
                    "attendus_bo": [long_attendu],
                    "scope_exclusions": ["Électrocardiogramme (Seconde)."],
                }
            ),
            d["themes"].append(
                {
                    "theme_slug": "tectonique-des-plaques",
                    "title": "Séismes, volcanisme et tectonique des plaques",
                    "macro_theme_bo": "La planète Terre, l'environnement et l'action humaine",
                    "reperes_levels": ["5eme", "4eme"],
                    "attendus_bo": ["Relier séismes et volcans à la mobilité des plaques."],
                    "scope_exclusions": ["Tomographie sismique (Lycée)."],
                }
            ),
            d["themes"][1].update({"related_themes": ["circulation-sanguine"]}),
        ),
    )

    c3_dir = sample_repo / "curriculum" / "cycle-3"
    c3_dir.mkdir(parents=True, exist_ok=True)
    (c3_dir / "physique-chimie.yaml").write_text(
        """schema_version: 1
cycle: "cycle-3"
subject: "physique-chimie"
subject_code: "pc"
subject_label: "Physique-Chimie"
bo_sources:
  - title: "BO Sciences Cycle 3"
    producer: "MEN"
    publication_date: 2023-06-22
    url: "https://eduscol.education.gouv.fr/document/777/download"
    license_spdx: "Etalab-2.0"
    license_url: "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"
    sha256: "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
themes:
  - theme_slug: "masse-et-volume"
    title: "Masse et volume de la matière"
    macro_theme_bo: "Matière, mouvement, énergie et information"
    reperes_levels: ["6eme"]
    attendus_bo:
      - "Mesurer la masse et le volume d'un solide ou d'un liquide."
    scope_exclusions:
      - "Masse volumique (Cycle 4)."
""",
        encoding="utf-8",
    )

    dist_dir = tmp_path / "dist_unpublished"
    summary = build_site(sample_repo, dist_dir, base_url="/osarai")

    assert summary.subjects_count == 2
    assert summary.themes_count == 1
    assert summary.curriculum_themes_count == 5
    assert summary.search_entries_count == 1

    # 1) Zéro dossier généré sous `dist/` et zéro entrée dans `search-index.json` pour les manquants
    assert (dist_dir / "cycle-4" / "svt" / "la-respiration" / "index.html").is_file()
    assert not (dist_dir / "cycle-4" / "svt" / "terre-systeme-solaire").exists()
    assert not (dist_dir / "cycle-4" / "svt" / "circulation-sanguine").exists()
    assert not (dist_dir / "cycle-4" / "svt" / "tectonique-des-plaques").exists()
    assert not (dist_dir / "cycle-3" / "physique-chimie" / "masse-et-volume").exists()

    search_index = json.loads((dist_dir / "search-index.json").read_text(encoding="utf-8"))
    assert [e["url"] for e in search_index] == ["/cycle-4/svt/la-respiration/"]

    # 2) Ordre officiel du BO (O-1) et cartes grisées sans balise <a> sur `/cycle-4/svt/`
    svt_html = (dist_dir / "cycle-4" / "svt" / "index.html").read_text(encoding="utf-8")
    svt_unescaped = html.unescape(svt_html)
    idx_terre = svt_unescaped.index("La Terre dans le Système solaire")
    idx_resp = svt_unescaped.index("La respiration et les échanges gazeux")
    idx_circ = svt_unescaped.index("La circulation sanguine et l'effort")
    idx_tecto = svt_unescaped.index("Séismes, volcanisme et tectonique des plaques")
    assert idx_terre < idx_resp < idx_circ < idx_tecto

    unpublished_blocks = re.findall(
        r'<article\s+class="theme-card theme-card--unpublished"[\s\S]*?</article>',
        svt_html,
    )
    assert len(unpublished_blocks) == 3
    for block in unpublished_blocks:
        assert "<a " not in block and "<a>" not in block

    assert svt_html.count("theme-card--unpublished") == 3
    assert svt_html.count('data-published="false"') == 3
    assert svt_html.count('data-published="true"') == 1
    assert svt_html.count("status-badge--upcoming") == 3
    assert "/osarai/cycle-4/svt/la-respiration/" in svt_html
    assert "terre-systeme-solaire" not in svt_html
    assert "circulation-sanguine" not in svt_html
    assert "tectonique-des-plaques" not in svt_html
    assert "…" in svt_html  # troncature propre de `long_attendu` > 175 car.

    # 3) Page matière Cycle 3 (`6ème`) 100 % à venir + sélecteur unifié `Niveau` (<optgroup>)
    c3_html = (dist_dir / "cycle-3" / "physique-chimie" / "index.html").read_text(encoding="utf-8")
    assert "Masse et volume de la matière" in c3_html
    assert "0 / 1 thème disponible" in c3_html
    assert "niveaux couverts :" in c3_html and "<strong>6ème</strong>" in c3_html
    assert 'data-switch-scope="6eme"' in c3_html
    assert 'data-switch-scope="cycle-4"' in svt_html
    assert "btn-show-all-grades" not in c3_html
    assert "btn-show-all-grades" not in svt_html
    assert '<optgroup label="Cycle 3">' in c3_html
    assert '<optgroup label="Cycle 4">' in c3_html
    assert '<optgroup label="Vue globale">' in c3_html
    assert ">6ème</option>" in c3_html
    assert ">4ème</option>" in c3_html
    assert ">3ème (bientôt)</option>" in c3_html
    assert '<option value="cycle-4" data-has-content="true">Cycle 4 (5e–3e)</option>' in c3_html
    assert '<option value="all" data-has-content="true">Tout le collège</option>' in c3_html

    # 4) Page d'accueil : niveaux complets `5eme,4eme` + compteurs JSON sans double comptage
    home_html = (dist_dir / "index.html").read_text(encoding="utf-8")
    home_unescaped = html.unescape(home_html)
    assert "btn-show-all-grades" not in home_html
    assert 'data-switch-scope="all"' in home_html
    assert 'data-cycle="cycle-4"' in home_html
    assert 'data-reperes-levels="5eme,4eme"' in home_html
    assert 'data-reperes-levels="6eme"' in home_html
    assert (
        '{"all":[1,4],"cycle-3":[0,0],"cycle-4":[1,4],"6eme":[0,0],"5eme":[1,4],"4eme":[0,1],"3eme":[0,0]}'
        in home_unescaped
    )
    assert "(à venir)" in home_html


def test_build_site_renders_related_themes_bar_and_default_checked_toggles(
    sample_repo: Path, tmp_path: Path
) -> None:
    """Vérifie le bandeau `related_themes` (publié + à venir) et les cases cochées par défaut."""
    import shutil

    from osarai.yaml_io import dump_yaml_roundtrip

    svt_curr = sample_repo / "curriculum" / "cycle-4" / "svt.yaml"
    resp_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    circ_dir = sample_repo / "content" / "cycle-4" / "svt" / "circulation-sanguine"
    shutil.copytree(resp_dir, circ_dir)
    for fname in ("meta.yaml", "flashcards.yaml", "quiz.yaml", "assets.yaml", "summary.md"):
        p = circ_dir / fname
        p.write_text(
            p.read_text(encoding="utf-8").replace("la-respiration", "circulation-sanguine"),
            encoding="utf-8",
        )
    shutil.move(
        circ_dir / "assets" / "c4-svt-la-respiration--alveoles.webp",
        circ_dir / "assets" / "c4-svt-circulation-sanguine--alveoles.webp",
    )
    dump_yaml_roundtrip(
        circ_dir / "meta.yaml",
        lambda d: d.__setitem__("title", "La circulation sanguine et l'effort"),
    )
    dump_yaml_roundtrip(
        svt_curr,
        lambda d: (
            d["themes"][0].__setitem__(
                "related_themes", ["circulation-sanguine", "effort-et-systeme-nerveux"]
            ),
            d["themes"].extend(
                [
                    {
                        "theme_slug": "circulation-sanguine",
                        "title": "La circulation sanguine et l'effort",
                        "macro_theme_bo": "Le corps humain et la santé",
                        "reperes_levels": ["5eme"],
                        "attendus_bo": ["Expliquer la circulation sanguine."],
                        "scope_exclusions": ["Électrocardiogramme (Lycée)."],
                        "related_themes": ["la-respiration"],
                    },
                    {
                        "theme_slug": "effort-et-systeme-nerveux",
                        "title": "Effort musculaire et commande nerveuse",
                        "macro_theme_bo": "Le corps humain et la santé",
                        "reperes_levels": ["5eme", "4eme"],
                        "attendus_bo": ["Relier message nerveux et mouvement."],
                        "scope_exclusions": ["Potentiel d'action (Lycée)."],
                    },
                ]
            ),
        ),
    )

    dist_dir = tmp_path / "dist_related"
    build_site(sample_repo, dist_dir, base_url="/osarai")

    resp_html = (dist_dir / "cycle-4" / "svt" / "la-respiration" / "index.html").read_text(
        encoding="utf-8"
    )
    assert 'class="related-themes-bar related-themes-bar--summary"' in resp_html
    header_start = resp_html.index('<header class="theme-header">')
    header_end = resp_html.index("</header>", header_start)
    assert "related-themes-bar" not in resp_html[header_start:header_end]
    summary_start = resp_html.index('id="panel-summary"')
    summary_end = resp_html.index("</section>", summary_start)
    assert "related-themes-bar--summary" in resp_html[summary_start:summary_end]
    assert (
        'class="related-theme-link" href="/osarai/cycle-4/svt/circulation-sanguine/"' in resp_html
    )
    assert 'class="related-theme-upcoming"' in resp_html
    assert (
        'Effort musculaire et commande nerveuse <span class="preview-upcoming-tag">(à venir)</span>'
        in resp_html
    )
    assert "Pour aller plus loin — Chapitres liés :" in html.unescape(resp_html)
    assert 'id="cards-all-levels-toggle" checked' in resp_html
    assert 'id="quiz-all-levels-toggle" checked' in resp_html

    circ_html = (dist_dir / "cycle-4" / "svt" / "circulation-sanguine" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "Pour aller plus loin — Chapitre lié :" in html.unescape(circ_html)
    assert 'class="related-theme-link" href="/osarai/cycle-4/svt/la-respiration/"' in circ_html


def test_extract_summary_description_converts_latex_and_skips_display_blocks() -> None:
    assert _latex_to_plain_text(r"\frac{a}{b} = 0{,}5 \times 1\,000") == "a/b = 0,5 × 1 000"
    assert _latex_to_plain_text(r"0^\circ \le \widehat{ABC} \le 180^\circ") == "0° ≤ ABC ≤ 180°"
    assert (
        _latex_to_plain_text(r"a^2 + b^3 \text{ et } \text{CO}_2 \approx \pi")
        == "a² + b³ et CO₂ ≈ π"
    )

    summary_md = (
        "## L'essentiel à retenir\n\n"
        "Le **carré** \\(a^2\\) et la fraction \\(\\frac{a}{b}\\) "
        "valent \\(1\\,000\\) ou \\(0^\\circ\\).\n\n"
        "\\[\n"
        "a^2 = a \\times a \\qquad \\text{(ex. } 5^2 = 25\\text{)}\n"
        "\\]\n\n"
        "Deuxième paragraphe avec \\(\\text{CO}_2\\) et \\(0 \\le P(E) \\le 1\\).\n"
    )
    excerpt = _extract_summary_description(summary_md, "Fallback")
    assert "\\" not in excerpt
    assert "{" not in excerpt and "}" not in excerpt
    assert "a²" in excerpt
    assert "a/b" in excerpt
    assert "1 000" in excerpt
    assert "0°" in excerpt
    assert "CO₂" in excerpt
    assert "0 ≤ P(E) ≤ 1" in excerpt
    assert "5^2" not in excerpt


def test_sources_yaml_allows_yvan_monka_ymonka_handle() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    policy = SourcesPolicy.model_validate(load_yaml(repo_root / "sources.yaml"))
    assert policy.is_allowed_youtube_channel("https://www.youtube.com/@YMONKA")
    assert policy.is_allowed_youtube_channel("https://www.youtube.com/@YvanMonka")


def test_build_site_compiles_user_guide_pages(sample_repo: Path, tmp_path: Path) -> None:
    """Vérifie la compilation des guides utilisateurs `/guide/` (liens, tableaux, CSP et a11y)."""
    # 1) Sans `docs/guide/`, aucun lien mort `/guide/` n'est généré
    dist_no_guide = tmp_path / "dist_no_guide"
    summary_empty = build_site(sample_repo, dist_no_guide, base_url="/osarai")
    assert summary_empty.guide_pages_count == 0
    assert not (dist_no_guide / "guide").exists()
    assert "/osarai/guide/" not in (dist_no_guide / "index.html").read_text(encoding="utf-8")

    # 2) Avec `docs/guide/*.md`, compilation des 4 parcours et réécriture des liens `.md`
    guide_dir = sample_repo / "docs" / "guide"
    guide_dir.mkdir(parents=True, exist_ok=True)
    (guide_dir / "index.md").write_text(
        "# Guide d'utilisation d'Osarai\n\n"
        "Découvrez [Parcours Élève](eleve.md) et [Parcours Parent](parent.md).\n",
        encoding="utf-8",
    )
    (guide_dir / "eleve.md").write_text(
        "# Guide Élève\n\n"
        "## Raccourcis\n\n"
        "| Touche | Action |\n"
        "| :---: | :--- |\n"
        "| `Espace` | Retourner |\n\n"
        "<script>alert(1)</script>\n",
        encoding="utf-8",
    )
    (guide_dir / "parent.md").write_text(
        "## Vie privée\n\nZéro compte et sauvegarde locale.\n",
        encoding="utf-8",
    )
    (guide_dir / "enseignant.md").write_text(
        "# Guide Enseignant\n\n"
        "Licence [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.fr).\n",
        encoding="utf-8",
    )

    dist_with_guide = tmp_path / "dist_with_guide"
    summary = build_site(sample_repo, dist_with_guide, base_url="/osarai")
    assert summary.guide_pages_count == 4
    assert summary.to_dict()["guide_pages_count"] == 4

    home_html = (dist_with_guide / "index.html").read_text(encoding="utf-8")
    assert 'href="/osarai/guide/"' in home_html
    assert "Guide d&#39;utilisation" in home_html or "Guide d'utilisation" in home_html

    idx_html = (dist_with_guide / "guide" / "index.html").read_text(encoding="utf-8")
    assert idx_html.count("<h1") == 1
    assert 'href="/osarai/guide/eleve/"' in idx_html
    assert 'href="/osarai/guide/parent/"' in idx_html
    assert "guide-cards-grid" in idx_html
    assert 'href="/osarai/guide/"' in idx_html and 'aria-current="page"' in idx_html

    eleve_html = (dist_with_guide / "guide" / "eleve" / "index.html").read_text(encoding="utf-8")
    assert eleve_html.count("<h1") == 1
    assert '<h2 id="raccourcis">Raccourcis</h2>' in eleve_html
    assert 'class="table-wrapper"' in eleve_html
    assert 'aria-label="Tableau récapitulatif du guide"' in eleve_html
    assert 'scope="col"' in eleve_html
    assert "<script>alert(1)</script>" not in eleve_html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in eleve_html

    parent_html = (dist_with_guide / "guide" / "parent" / "index.html").read_text(encoding="utf-8")
    assert "Guide Parent" in parent_html  # fallback sur `default_title` sans `# H1`

    ens_html = (dist_with_guide / "guide" / "enseignant" / "index.html").read_text(encoding="utf-8")
    assert (
        'href="https://creativecommons.org/licenses/by-sa/4.0/deed.fr" '
        'target="_blank" rel="noopener noreferrer"' in ens_html
    )


def test_build_site_emits_catalog_json_progression_page_and_srs_controls(
    sample_repo: Path, tmp_path: Path
) -> None:
    """Vérifie `catalog.json`, `/progression/`, les modules SRS/v2 et les liens d'en-tête."""
    dist_dir = tmp_path / "dist_v100"
    summary = build_site(sample_repo, dist_dir, base_url="/osarai")
    assert summary.themes_count == 1

    # 1) Modules JS purs copiés dans `dist/assets/js/`
    for js_name in (
        "srs.js",
        "gamification.js",
        "storage.js",
        "progression.js",
        "flashcards.js",
        "quiz.js",
        "app.js",
    ):
        assert (dist_dir / "assets" / "js" / js_name).is_file()

    # 2) Catalogue léger `catalog.json`
    catalog_path = dist_dir / "catalog.json"
    assert catalog_path.is_file()
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    assert catalog["schema"] == "osarai-catalog-v1"
    assert catalog["build_sha"] == summary.build_sha
    assert len(catalog["subjects"]) == 1
    assert catalog["subjects"][0]["url"] == "/cycle-4/svt/"
    assert len(catalog["themes"]) == 1
    th = catalog["themes"][0]
    assert th["key"] == "cycle-4:svt:la-respiration"
    assert th["url"] == "/cycle-4/svt/la-respiration/"
    assert len(th["concepts"]) >= 1
    assert len(th["card_items"]) >= 20
    assert len(th["quiz_items"]) >= 10
    assert all("content_hash" in c and "concept_id" in c for c in th["card_items"])
    assert all("content_hash" in q and "concept_id" in q for q in th["quiz_items"])

    # 3) Page `/progression/` : CSP stricte, radios accessibles et `<form method="dialog">`
    prog_path = dist_dir / "progression" / "index.html"
    assert prog_path.is_file()
    prog_html = prog_path.read_text(encoding="utf-8")
    assert EXPECTED_CSP in prog_html
    assert prog_html.count("<h1") == 1
    assert 'id="progression-root"' in prog_html
    assert 'id="due-queue-heading" tabindex="-1"' in prog_html
    assert 'id="progression-due-list"' in prog_html
    assert 'id="progression-gamification-section"' in prog_html
    assert 'id="gamification-heading" tabindex="-1"' in prog_html
    assert 'id="gamification-unlock-banner"' in prog_html
    assert 'id="weekly-goal-select"' in prog_html
    assert 'aria-describedby="weekly-goal-hint"' in prog_html
    assert 'id="weekly-days-strip"' in prog_html
    assert 'id="badges-collection-details"' in prog_html
    assert "0 / 57 paliers" in prog_html
    assert 'class="srs-legend-bar"' in prog_html
    assert "Cartes mémoire (niveau)" in prog_html
    assert "Quiz QCM (niveau)" in prog_html
    assert 'id="chart-activity-wrap"' in prog_html
    assert 'id="chart-quiz-wrap"' in prog_html
    assert 'id="btn-export-backup-v2"' in prog_html
    assert 'id="btn-import-backup-v2"' in prog_html
    assert 'id="import-backup-dialog"' in prog_html
    assert 'id="reset-confirm-dialog"' in prog_html
    assert '<form method="dialog"' in prog_html
    assert 'name="reset-scope"' in prog_html
    assert 'name="import-mode"' in prog_html
    assert 'aria-current="page"' in prog_html
    for sub_url in SUBRESOURCE_URL_RE.findall(prog_html):
        assert not sub_url.startswith(("http://", "https://", "//")), sub_url

    # 4) En-tête allégé (Progression + Signalements dans Outils), accueil et SRS thème
    home_html = (dist_dir / "index.html").read_text(encoding="utf-8")
    assert 'href="/osarai/progression/"' in home_html
    assert 'id="header-due-badge"' in home_html
    assert 'id="home-srs-banner"' in home_html
    assert 'href="/osarai/progression/#donnees-locales"' in home_html
    assert 'id="btn-export-backup"' not in home_html
    assert 'id="tools-flags-badge"' in home_html
    popover_start = home_html.index('id="header-tools-popover"')
    popover_end = home_html.index("</div>\n        </div>", popover_start)
    assert 'id="btn-open-feedback-drawer"' in home_html[popover_start:popover_end]

    theme_html = (dist_dir / "cycle-4" / "svt" / "la-respiration" / "index.html").read_text(
        encoding="utf-8"
    )
    assert 'data-card-filter="due" aria-pressed="true"' in theme_html
    assert 'data-card-filter="a_revoir"' not in theme_html
    assert 'id="due-only-count"' in theme_html
    assert 'data-quiz-mode="due" aria-pressed="true"' in theme_html
    assert 'id="quiz-due-count"' in theme_html
    assert 'data-card-order="concept"' in theme_html
    assert 'data-quiz-order="concept"' in theme_html
    assert "<kbd>3</kbd>" in theme_html and "<kbd>4</kbd>" in theme_html

    # 5) Page matière : attributs `data-theme-key` et `data-total-items` pour pastilles synchrones
    svt_html = (dist_dir / "cycle-4" / "svt" / "index.html").read_text(encoding="utf-8")
    assert 'data-theme-key="cycle-4:svt:la-respiration"' in svt_html
    assert f'data-total-items="{len(th["card_items"]) + len(th["quiz_items"])}"' in svt_html
