"""Tests unitaires et d'intégration du Jalon 1 (`yaml_io`, `schemas`, `id_manager`, `validator`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest
import respx
from PIL import Image
from pydantic import ValidationError

from osarai import ExitCode, OsaraiError, __version__
from osarai.curriculum_auditor import audit_curricula
from osarai.id_manager import assign_missing_ids
from osarai.schemas import (
    BackupPayload,
    ConceptEntry,
    CurriculumFile,
    FeedbackPayload,
    Flashcard,
    OcclusionBox,
    QuizQuestion,
    ResourceEntry,
    SourcesPolicy,
    ThemeMeta,
    compute_curriculum_theme_sha256,
    normalize_search_text,
    validate_latex_fragment,
)
from osarai.validator import (
    audit_coverage,
    audit_themes,
    extract_changelog_section,
    validate_feedback_file,
    validate_target,
)
from osarai.yaml_io import (
    card_canonical_fields,
    compute_content_hash,
    dump_yaml_roundtrip,
    load_yaml,
    quiz_canonical_fields,
)


def test_yaml_1_2_preserves_scientific_tokens_and_roundtrip_quotes(tmp_path: Path) -> None:
    """Vérifie que YAML 1.2 ne convertit pas `NO`, `ON` ni `1:20` en booléen/sexagésimal."""
    sample = tmp_path / "chem.yaml"
    sample.write_text(
        '# Commentaire conservé\nmonoxyde: NO\nactif: ON\nrapport: 1:20\ncite: "valeur"\n',
        encoding="utf-8",
    )
    loaded = load_yaml(sample)
    assert loaded["monoxyde"] == "NO"
    assert loaded["actif"] == "ON"
    assert loaded["rapport"] == "1:20"

    dump_yaml_roundtrip(sample, lambda doc: doc.__setitem__("ajout", 42))
    updated_text = sample.read_text(encoding="utf-8")
    assert "# Commentaire conservé" in updated_text
    assert '"valeur"' in updated_text
    assert load_yaml(sample)["ajout"] == 42


def test_normalize_search_text_folds_ligatures_and_accents() -> None:
    assert normalize_search_text("L’Œsophage du Cœur et l'Écœurement d'Ægir") == (
        "l'oesophage du coeur et l'ecoeurement d'aegir"
    )


def test_compute_content_hash_is_canonical_across_int_and_float_occlusions() -> None:
    card_int = Flashcard(
        id="c4-svt-la-respiration-c0001",
        concept_id="c1",
        reperes_level="5eme",
        priority="essentiel",
        type="basic",
        front="Question ?",
        back="Réponse",
        asset_id="alveoles",
        asset_role="front_occluded",
        occlusions=[OcclusionBox(id="b1", x=10, y=20, w=30, h=15, role="target", badge="?")],
    )
    card_float = Flashcard(
        id="c4-svt-la-respiration-c0099",
        concept_id="autre",
        reperes_level="4eme",
        priority="approfondissement",
        type="basic",
        front="Question ?",
        back="Réponse",
        asset_id="alveoles",
        asset_role="front_occluded",
        occlusions=[
            OcclusionBox(id="b1", x=10.0, y=20.0, w=30.0, h=15.0, role="target", badge="?")
        ],
    )
    h1 = compute_content_hash(card_canonical_fields(card_int.model_dump(mode="json")))
    h2 = compute_content_hash(card_canonical_fields(card_float.model_dump(mode="json")))
    assert len(h1) == 8
    assert h1 == h2

    q = QuizQuestion(
        concept_id="c1",
        reperes_level="5eme",
        difficulty="facile",
        question="Q ?",
        choices=["A", "B", "C", "D"],
        answer_index=0,
        explanation="Explication",
    )
    qh = compute_content_hash(quiz_canonical_fields(q.model_dump(mode="json")))
    assert len(qh) == 8


def test_flashcard_rejects_cloze_with_front_occluded_and_invalid_latex() -> None:
    # Interdiction `type: cloze` + `asset_role: front_occluded`
    with pytest.raises(ValidationError, match="front_occluded"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="cloze",
            front="Le gaz est {{c1::le dioxygène}}.",
            back="",
            asset_id="alveoles",
            asset_role="front_occluded",
            occlusions=[OcclusionBox(id="b1", x=10, y=10, w=20, h=20, role="target", badge="?")],
        )

    # Interdiction de `\ce{...}`
    with pytest.raises(ValidationError, match=r"\\ce"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="basic",
            front="Formule du dioxyde de carbone ?",
            back=r"\(\ce{CO2}\)",
        )

    # Interdiction de couper `\(...\)` par `{{c1::...}}`
    with pytest.raises(ValidationError, match="Délimiteur"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="cloze",
            front=r"La fraction vaut \({{c1::\frac{1}{2} }}\).",
            back="",
        )

    # Espace obligatoire avant `}}` lorsque la réponse se termine par `}`
    with pytest.raises(ValidationError, match="espace avant"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="cloze",
            front=r"La fraction vaut {{c1::\(\frac{1}{2}\)}} ou {{c2::\text{O}}}.",
            back="",
        )

    # Indices Cloze non contigus (`c1` et `c3` sans `c2`)
    with pytest.raises(ValidationError, match="contigus"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="cloze",
            front="Test {{c1::alpha}} et {{c3::gamma}}.",
            back="",
        )


def test_badge_anti_disclosure_direction() -> None:
    """Badge `'1'` autorisé si réponse `'12 organes'`, mais réponse dans badge rejetée."""
    valid_card = Flashcard(
        concept_id="c1",
        reperes_level="5eme",
        priority="essentiel",
        type="basic",
        front="Combien d'éléments en 1 ?",
        back="12 organes",
        asset_id="alveoles",
        asset_role="front_occluded",
        occlusions=[OcclusionBox(id="b1", x=10, y=10, w=20, h=20, role="target", badge="1")],
    )
    assert valid_card.occlusions[0].badge == "1"

    with pytest.raises(ValidationError, match="Anti-divulgation"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="basic",
            front="Quel gaz ?",
            back="O2",
            asset_id="alveoles",
            asset_role="front_occluded",
            occlusions=[OcclusionBox(id="b1", x=10, y=10, w=20, h=20, role="target", badge="O2")],
        )


def test_resource_entry_rejects_trackers_and_non_canonical_youtube() -> None:
    with pytest.raises(ValidationError, match="pistage"):
        ResourceEntry(
            title="Lien pisté",
            url="https://www.lumni.fr/video/test?fbclid=123",
            source_domain="lumni.fr",
            type="video",
            last_verified_at="2026-11-15",
        )

    with pytest.raises(ValidationError, match="canonique"):
        ResourceEntry(
            title="YouTube court",
            url="https://youtu.be/dQw4w9WgXcQ",
            source_domain="youtu.be",
            type="video",
            channel_url="https://www.youtube.com/@Lumni",
            last_verified_at="2026-11-15",
        )


def test_validate_happy_path_and_empty_repo_tolerance(sample_repo: Path, tmp_path: Path) -> None:
    report = validate_target(sample_repo)
    assert report.ok, [i.to_dict() for i in report.issues]
    assert report.checked_themes == 1
    assert [w.code for w in report.warnings] == ["THEME_SCHEMA_OUTDATED"]

    # Jalon 1–3 : tolérance à l'absence de `curriculum/` et `content/`
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    shutil.copy2(sample_repo / "sources.yaml", empty_repo / "sources.yaml")
    empty_report = validate_target(empty_repo)
    assert empty_report.ok
    assert empty_report.checked_themes == 0


def test_assign_ids_monotonic_after_retiring_last_card(sample_repo: Path) -> None:
    """Si `c0030` est dans `retired_ids` (`last_card_seq: 30`), la suivante reçoit `c0031`."""
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda doc: (
            doc.__setitem__("last_card_seq", 30),
            doc.__setitem__("last_quiz_seq", 11),
            doc.__setitem__(
                "retired_ids",
                ["c4-svt-la-respiration-c0030", "c4-svt-la-respiration-q0011"],
            ),
        ),
    )

    def _append_unnumbered(doc: dict) -> None:
        doc["cards"].append(
            {
                "concept_id": "besoins-organes",
                "reperes_level": "5eme",
                "priority": "approfondissement",
                "type": "basic",
                "front": "Nouvelle carte ajoutée sans identifiant ?",
                "back": "Elle reçoit c0031.",
            }
        )

    def _append_unnumbered_quiz(doc: dict) -> None:
        doc["questions"].append(
            {
                "concept_id": "besoins-organes",
                "reperes_level": "5eme",
                "difficulty": "moyen",
                "question": "Nouveau QCM sans identifiant ?",
                "choices": ["Choix 1", "Choix 2", "Choix 3", "Choix 4"],
                "answer_index": 0,
                "explanation": "Il reçoit q0012 car q0011 est retiré.",
            }
        )

    dump_yaml_roundtrip(theme_dir / "flashcards.yaml", _append_unnumbered)
    dump_yaml_roundtrip(theme_dir / "quiz.yaml", _append_unnumbered_quiz)

    # Avant `assign-ids`, `validate` signale l'ID exact attendu (`c0031` / `q0012`)
    pre_report = validate_target(sample_repo)
    assert not pre_report.ok
    missing_err = next(e for e in pre_report.errors if e.code == "MISSING_CARD_ID")
    assert missing_err.expected_id == "c4-svt-la-respiration-c0031"
    assert missing_err.expected_seq_value == 31
    assert missing_err.line is not None
    missing_q = next(e for e in pre_report.errors if e.code == "MISSING_QUIZ_ID")
    assert missing_q.expected_id == "c4-svt-la-respiration-q0012"
    assert missing_q.expected_seq_value == 12

    # Exécuter `assign-ids` puis revalider
    res = assign_missing_ids(theme_dir)
    assert res.assigned_card_ids == ["c4-svt-la-respiration-c0031"]
    assert res.assigned_quiz_ids == ["c4-svt-la-respiration-q0012"]
    assert res.last_card_seq == 31
    assert res.last_quiz_seq == 12
    assert validate_target(sample_repo).ok


def test_allow_empty_resources_flag(sample_repo: Path) -> None:
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    (theme_dir / "resources.yaml").write_text(
        "schema_version: 1\nresources: []\n", encoding="utf-8"
    )

    assert not validate_target(sample_repo, allow_empty_resources=False).ok
    assert validate_target(sample_repo, allow_empty_resources=True).ok


def test_asset_size_warning_vs_ceiling_and_summary_checks(sample_repo: Path) -> None:
    import hashlib

    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    asset_path = theme_dir / "assets" / "c4-svt-la-respiration--alveoles.webp"

    base_bytes = asset_path.read_bytes()
    noisy_big = Image.effect_noise((900, 700), 120.0).convert("RGB")
    noisy_big.save(asset_path, format="WEBP", lossless=True)
    sha_big = hashlib.sha256(asset_path.read_bytes()).hexdigest()
    assert asset_path.stat().st_size > 300 * 1024
    dump_yaml_roundtrip(
        theme_dir / "assets.yaml",
        lambda d: (
            d["assets"][0].__setitem__("width", 900),
            d["assets"][0].__setitem__("height", 700),
            d["assets"][0].__setitem__("sha256", sha_big),
        ),
    )
    over_report = validate_target(sample_repo)
    assert any(e.code == "ASSET_TOO_LARGE" for e in over_report.errors)

    # Générer une image exactement entre 150 Ko et 300 Ko
    med_img = Image.effect_noise((520, 420), 100.0).convert("RGB")
    med_img.save(asset_path, format="WEBP", lossless=True)
    med_sha = hashlib.sha256(asset_path.read_bytes()).hexdigest()
    assert 150 * 1024 < asset_path.stat().st_size <= 300 * 1024
    dump_yaml_roundtrip(
        theme_dir / "assets.yaml",
        lambda d: (
            d["assets"][0].__setitem__("width", 520),
            d["assets"][0].__setitem__("height", 420),
            d["assets"][0].__setitem__("sha256", med_sha),
        ),
    )
    warn_report = validate_target(sample_repo)
    assert warn_report.ok
    assert warn_report.errors == []
    assert any(w_iss.code == "ASSET_SIZE_WARNING" for w_iss in warn_report.warnings)

    # Restaurer l'image et vérifier les erreurs summary.md + fichier orphelin
    asset_path.write_bytes(base_bytes)
    orig_sha = hashlib.sha256(base_bytes).hexdigest()
    (theme_dir / "assets" / "orphelin.webp").write_bytes(base_bytes)
    dump_yaml_roundtrip(
        theme_dir / "assets.yaml",
        lambda d: (
            d["assets"][0].__setitem__("width", 640),
            d["assets"][0].__setitem__("height", 480),
            d["assets"][0].__setitem__("sha256", orig_sha),
        ),
    )
    (theme_dir / "summary.md").write_text(
        "# Titre H1 interdit\n\n## L'essentiel à retenir\n"
        "![ext](https://example.org/x.png)\n![](assets/inconnu.webp)\n"
        "<div>html</div> \\(\\ce{CO2}\\)\n",
        encoding="utf-8",
    )
    bad_sum_report = validate_target(sample_repo)
    codes = {e.code for e in bad_sum_report.errors}
    assert "ORPHAN_ASSET_FILE" in codes
    assert "SUMMARY_H1_FORBIDDEN" in codes
    assert "SUMMARY_REMOTE_OR_INVALID_IMAGE" in codes
    assert "SUMMARY_EMPTY_ALT" in codes
    assert "SUMMARY_UNDECLARED_ASSET" in codes
    assert "SUMMARY_RAW_HTML" in codes
    assert "SUMMARY_INVALID_LATEX" in codes
    assert "SUMMARY_MISSING_SECTION" in codes


def test_git_immutability_merge_base_checks(git_sample_repo: Path) -> None:
    """Vérifie `--against-ref origin/main` via `merge-base` (retraits, compteurs, suppression)."""
    theme_dir = git_sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"

    # Enregistrer un ID retiré dans l'état initial de `main` pour tester RETIRED_ID_REMOVED/REUSED
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda d: (
            d.__setitem__("last_card_seq", 21),
            d.__setitem__("last_quiz_seq", 11),
            d.__setitem__(
                "retired_ids",
                ["c4-svt-la-respiration-c0021", "c4-svt-la-respiration-q0011"],
            ),
        ),
    )
    subprocess.run(["git", "-C", str(git_sample_repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "commit", "-m", "record retired ids"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "update-ref", "refs/remotes/origin/main", "HEAD"],
        check=True,
    )

    # Avancer `origin/main` d'un commit indépendant pour exercer `git merge-base`
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "checkout", "-b", "feature-pr"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "checkout", "main"],
        check=True,
        capture_output=True,
    )
    (git_sample_repo / "NOTE.txt").write_text("commit sur main parallèle\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(git_sample_repo), "add", "NOTE.txt"], check=True)
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "commit", "-m", "parallel main advance"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "update-ref", "refs/remotes/origin/main", "HEAD"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "checkout", "feature-pr"],
        check=True,
        capture_output=True,
    )

    # 1) Retirer c0020/q0010 sans retired_ids, réactiver c0021/q0011, muter c0002 et baisser seq
    def _mutate_cards(doc: dict) -> None:
        doc["cards"].pop()
        doc["cards"].append(
            {
                "id": "c4-svt-la-respiration-c0021",
                "concept_id": "besoins-organes",
                "reperes_level": "5eme",
                "priority": "essentiel",
                "type": "basic",
                "front": "Réactivation interdite ?",
                "back": "Oui.",
            }
        )
        doc["cards"][1]["type"] = "basic"
        doc["cards"][1]["front"] = "Ancienne carte cloze convertie en basic ?"
        doc["cards"][1]["back"] = "Interdit sur le même ID."

    def _mutate_quiz(doc: dict) -> None:
        doc["questions"].pop()
        doc["questions"].append(
            {
                "id": "c4-svt-la-respiration-q0011",
                "concept_id": "besoins-organes",
                "reperes_level": "5eme",
                "difficulty": "facile",
                "question": "QCM réactivé ?",
                "choices": ["A", "B", "C", "D"],
                "answer_index": 0,
                "explanation": "Explication.",
            }
        )

    dump_yaml_roundtrip(theme_dir / "flashcards.yaml", _mutate_cards)
    dump_yaml_roundtrip(theme_dir / "quiz.yaml", _mutate_quiz)
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda d: (
            d.__setitem__("last_card_seq", 20),
            d.__setitem__("last_quiz_seq", 10),
            d.__setitem__("retired_ids", []),
        ),
    )

    rep = validate_target(git_sample_repo, against_ref="origin/main")
    err_codes = {e.code for e in rep.errors}
    assert "ID_DELETED_WITHOUT_RETIRING" in err_codes
    assert "CARD_TYPE_CHANGED" in err_codes
    assert "COUNTER_DECREASED" in err_codes
    assert "RETIRED_ID_REMOVED" in err_codes
    assert "RETIRED_ID_REUSED" in err_codes

    # 2) Supprimer tout le dossier du thème -> `THEME_DELETED`
    shutil.rmtree(theme_dir)
    del_rep = validate_target(git_sample_repo, against_ref="origin/main")
    assert any(e.code == "THEME_DELETED" for e in del_rep.errors)

    # 3) Référence Git inconnue -> `OsaraiError`
    with pytest.raises(OsaraiError):
        validate_target(git_sample_repo, against_ref="refs/heads/inexistant")


def test_validate_feedback_raw_json_markdown_fence_and_security(tmp_path: Path) -> None:
    payload_obj = {
        "schema": "osarai-feedback-v1",
        "exported_at": "2026-11-20T10:00:00Z",
        "items": [
            {
                "cycle": "cycle-4",
                "subject": "svt",
                "theme_slug": "la-respiration",
                "item_id": "c4-svt-la-respiration-c0002#c1",
                "item_type": "flashcard",
                "content_hash": "0123abcd",
                "build_sha": "deadbeef",
                "reason": "formulation_ambigue",
                "note": "Indice légèrement ambigu.",
                "status": "open",
                "flagged_at": "2026-11-20T09:55:00Z",
            }
        ],
    }

    raw_file = tmp_path / "feedback.json"
    raw_file.write_text(json.dumps(payload_obj), encoding="utf-8")
    parsed_raw = validate_feedback_file(raw_file)
    assert isinstance(parsed_raw, FeedbackPayload)
    assert parsed_raw.items[0].item_id.endswith("#c1")

    md_file = tmp_path / "issue_body.md"
    formatted_json = json.dumps(payload_obj, indent=2)
    md_file.write_text(
        f"Bonjour,\nVoici le signalement :\n\n```osarai-feedback-v1\n{formatted_json}\n```\n",
        encoding="utf-8",
    )
    parsed_md = validate_feedback_file(md_file)
    assert len(parsed_md.items) == 1

    # Rejet de traversée de chemin `../` dans `theme_slug` et note > 300 car.
    bad_obj = json.loads(json.dumps(payload_obj))
    bad_obj["items"][0]["theme_slug"] = "../secret"
    bad_obj["items"][0]["note"] = "x" * 305
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps(bad_obj), encoding="utf-8")
    with pytest.raises(OsaraiError) as exc_info:
        validate_feedback_file(bad_file)
    assert exc_info.value.exit_code == ExitCode.VALIDATION_ERROR

    # Fichier vide, bloc absent et JSON mal formé
    empty_fb = tmp_path / "empty.txt"
    empty_fb.write_text("   \n", encoding="utf-8")
    with pytest.raises(OsaraiError):
        validate_feedback_file(empty_fb)

    no_fence = tmp_path / "nofence.md"
    no_fence.write_text("Texte sans bloc feedback", encoding="utf-8")
    with pytest.raises(OsaraiError):
        validate_feedback_file(no_fence)

    broken_json = tmp_path / "broken.json"
    broken_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(OsaraiError):
        validate_feedback_file(broken_json)


def test_backup_payload_validation() -> None:
    backup = BackupPayload.model_validate(
        {
            "schema": "osarai-backup-v1",
            "exported_at": "2026-11-20T12:00:00Z",
            "grade": "5eme",
            "progress": {
                "cycle-4:svt:la-respiration": {
                    "cards": {
                        "c4-svt-la-respiration-c0001": {
                            "state": "a_revoir",
                            "updated_at": "2026-11-20T11:59:00Z",
                        }
                    },
                    "quiz": {
                        "best_score": 8,
                        "total": 10,
                        "missed_ids": ["c4-svt-la-respiration-q0003"],
                        "updated_at": "2026-11-20T11:59:00Z",
                    },
                }
            },
            "flags": [],
        }
    )
    assert backup.grade == "5eme"

    with pytest.raises(ValidationError, match="progress"):
        BackupPayload.model_validate(
            {
                "schema": "osarai-backup-v1",
                "exported_at": "2026-11-20T12:00:00Z",
                "grade": "5eme",
                "progress": {"cle_invalide": {}},
                "flags": [],
            }
        )


def test_yaml_io_errors_and_schema_edge_cases(tmp_path: Path) -> None:
    from osarai.schemas import (
        AssetEntry,
        CurriculumFile,
        FeedbackItem,
        SourcesPolicy,
        ThemeMeta,
        parse_cloze_tokens,
        validate_latex_fragment,
        validate_no_raw_html,
    )
    from osarai.yaml_io import get_yaml_line, load_yaml_with_lines

    missing = tmp_path / "missing.yaml"
    with pytest.raises(OsaraiError):
        load_yaml(missing)
    with pytest.raises(OsaraiError):
        load_yaml_with_lines(missing)
    with pytest.raises(OsaraiError):
        dump_yaml_roundtrip(missing, lambda d: None)

    invalid_yaml = tmp_path / "invalid.yaml"
    invalid_yaml.write_text("a: [unclosed\n", encoding="utf-8")
    with pytest.raises(OsaraiError):
        load_yaml(invalid_yaml)
    with pytest.raises(OsaraiError):
        load_yaml_with_lines(invalid_yaml)
    with pytest.raises(OsaraiError):
        dump_yaml_roundtrip(invalid_yaml, lambda d: None)

    assert get_yaml_line({"a": 1}, "a") is None

    # HTML brut autorisé dans code span, rejeté hors code span
    validate_no_raw_html("Utilisez `<span>` en exemple.")
    with pytest.raises(ValueError, match="HTML brut"):
        validate_no_raw_html("Texte <b>gras</b> interdit")

    # Cas limites LaTeX et Cloze
    for bad_tex in [
        r"\(a \(b\)\)",
        r"a \)",
        r"\[a \[b\]\]",
        r"a \]",
        r"\[non ferme",
        r"\(\frac{1}{2}}\)",
        r"\(\frac{1}{2\)",
    ]:
        with pytest.raises(ValueError):
            validate_latex_fragment(bad_tex, allow_block=True)
    with pytest.raises(ValueError, match="bloc"):
        validate_latex_fragment(r"\[x=1\]", allow_block=False)

    for bad_cloze in [
        "{{mauvais}}",
        "{{c1::unclosed",
        "{{c1::a}b}}",
        "{{c1::   }}",
        "{{c1::a::b::c}}",
    ]:
        with pytest.raises(ValueError):
            parse_cloze_tokens(bad_cloze)

    # OcclusionBox bornes et badge
    assert OcclusionBox(id="b1", x=0, y=0, w=10, h=10, role="mask", badge="   ").badge is None
    with pytest.raises(ValidationError):
        OcclusionBox(id="b1", x=90, y=10, w=20, h=10, role="target", badge="?")
    with pytest.raises(ValidationError):
        OcclusionBox(id="b1", x=10, y=10, w=20, h=10, role="target", badge="TROP_LONG")

    # SourcesPolicy sous-domaines et erreurs
    sources = SourcesPolicy.model_validate(load_yaml(Path("sources.yaml")))
    assert sources.find_domain_rule("https://m.lumni.fr/video/x") is not None
    assert sources.find_domain_rule("https://inconnu.example.org/x") is None
    assert not sources.is_allowed_resource_domain("https://commons.wikimedia.org/wiki/File:X.svg")

    # AssetEntry, CurriculumFile, ThemeMeta, FeedbackItem cas d'erreur
    with pytest.raises(ValidationError):
        AssetEntry(
            asset_id="alveoles",
            filename="c4-svt-la-respiration--autre.webp",
            width=100,
            height=100,
            sha256="a" * 64,
            commons_title="File:Test.svg",
            source_url="https://commons.wikimedia.org/wiki/File:Test.svg",
            license_spdx="CC0-1.0",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
            author="Auteur",
            title="Titre",
            modifications_note=" WebP ",
        )

    with pytest.raises(ValidationError):
        CurriculumFile(
            schema_version=1,
            cycle="cycle-4",
            subject="svt",
            subject_code="svt",
            subject_label="SVT",
            bo_sources=[
                {
                    "title": "BO",
                    "producer": "MEN",
                    "publication_date": "2020-07-30",
                    "url": "https://eduscol.education.gouv.fr/doc.pdf",
                    "license_spdx": "Etalab-2.0",
                    "license_url": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
                    "sha256": "b" * 64,
                }
            ],
            themes=[
                {
                    "theme_slug": "t1",
                    "title": "T1",
                    "macro_theme_bo": "M",
                    "reperes_levels": ["6eme"],
                    "attendus_bo": ["A"],
                    "scope_exclusions": ["E"],
                }
            ],
        )

    with pytest.raises(ValidationError):
        ThemeMeta(
            schema_version=1,
            cycle="cycle-4",
            subject="svt",
            subject_code="svt",
            theme_slug="la-respiration",
            title="Titre",
            reperes_levels=["5eme"],
            scope_exclusions=["Excl"],
            qa_status="hitl_verified",
            key_concepts=[{"concept_id": "c1", "label": "L", "reperes_level": "4eme"}],
            last_card_seq=1,
            last_quiz_seq=1,
        )

    with pytest.raises(ValidationError):
        FeedbackItem(
            cycle="cycle-4",
            subject="svt",
            theme_slug="la-respiration",
            item_id="c4-svt-la-respiration-c0001",
            item_type="quiz",
            content_hash="0123abcd",
            build_sha="deadbeef",
            reason="coquille",
            flagged_at="2026-11-20T10:00:00Z",
        )


def test_validator_cross_file_invariants_and_warnings(sample_repo: Path) -> None:
    """Exerce les contrôles croisés de `validator.py` (avertissements Cloze/longueur, conflits)."""
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"

    # Avertissements non bloquants : réponse > 250 car., auto-divulgation et synonyme Cloze
    def _inject_warnings(doc: dict) -> None:
        doc["cards"][2]["back"] = "x" * 260
        doc["cards"][1]["front"] = (
            "Le dioxygène est vital : un muscle consomme {{c1::dioxygène::synonyme interdit}} "
            "et rejette {{c2::" + ("y" * 255) + "::   }} "
            "({{c3::enrichi::enrichi ou appauvri ?}})."
        )

    dump_yaml_roundtrip(theme_dir / "flashcards.yaml", _inject_warnings)
    warn_rep = validate_target(sample_repo, theme_dir=theme_dir)
    assert warn_rep.ok
    warn_codes = {w.code for w in warn_rep.warnings}
    assert "ANSWER_LENGTH_WARNING" in warn_codes
    assert "CLOZE_SELF_DISCLOSURE_WARNING" in warn_codes
    assert "CLOZE_HINT_WARNING" in warn_codes
    hint_warns = [w for w in warn_rep.warnings if w.code == "CLOZE_HINT_WARNING"]
    assert len(hint_warns) == 1
    assert "synonyme interdit" in hint_warns[0].message

    # Conflits bloquants : `active_ids ∩ retired_ids`, concept non couvert, licence interdite
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda d: (
            d.__setitem__(
                "retired_ids",
                ["c4-svt-la-respiration-c0001", "c4-svt-la-respiration-q0001"],
            ),
            d["key_concepts"].append(
                {"concept_id": "non-couvert", "label": "Orphelin", "reperes_level": "5eme"}
            ),
            d["sources_used"][0].__setitem__("license_spdx", "CC-BY-NC-SA-4.0"),
            d["sources_used"][0].__setitem__("url", "https://www.lumni.fr/article/test"),
            d["sources_used"][0].__setitem__("source_domain", "vikidia.org"),
        ),
    )
    dump_yaml_roundtrip(
        theme_dir / "assets.yaml",
        lambda d: (
            d["assets"][0].__setitem__("hitl_verified", False),
            d["assets"][0].__setitem__("width", 999),
            d["assets"][0].__setitem__("sha256", "0" * 64),
        ),
    )
    dump_yaml_roundtrip(
        theme_dir / "resources.yaml",
        lambda d: (
            d["resources"][2].__setitem__("channel_url", "https://www.youtube.com/@ChaineInconnue"),
        ),
    )
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "sources" / "bo_manifest.yaml",
        lambda d: d["subjects"][0]["documents"][0].__setitem__("sha256", None),
    )

    err_rep = validate_target(sample_repo)
    assert not err_rep.ok
    codes = {e.code for e in err_rep.errors}
    assert "ACTIVE_ID_IN_RETIRED" in codes
    assert "UNCOVERED_CONCEPT" in codes
    assert "DISALLOWED_LICENSE" in codes
    assert "SOURCE_DOMAIN_MISMATCH" in codes
    assert "DISALLOWED_GROUNDING_DOMAIN" in codes
    assert "ASSET_NOT_HITL_VERIFIED" in codes
    assert "ASSET_DIMENSIONS_MISMATCH" in codes
    assert "ASSET_SHA256_MISMATCH" in codes
    assert "DISALLOWED_YOUTUBE_CHANNEL" in codes
    assert "BO_SHA256_MISSING" in codes


def test_emc_subject_control_chars_duplicates_and_pedagogical_warnings(
    sample_repo: Path, tmp_path: Path
) -> None:
    """Vérifie la matière `emc`, le rejet des caractères de contrôle/doublons et les warnings."""
    from osarai.schemas import CurriculumFile, ThemeMeta

    # 1) Validation de la 8ème matière dédiée `emc` (`subject_code: "emc"`, préfixe `c4-emc-*`)
    emc_curr = CurriculumFile.model_validate(
        {
            "schema_version": 1,
            "cycle": "cycle-4",
            "subject": "emc",
            "subject_code": "emc",
            "subject_label": "Enseignement Moral et Civique (EMC)",
            "bo_sources": [
                {
                    "title": "Programme d'EMC Cycle 4",
                    "producer": "Ministère de l'Éducation nationale",
                    "publication_date": "2024-06-13",
                    "url": "https://eduscol.education.gouv.fr/document/99999/download",
                    "license_spdx": "Etalab-2.0",
                    "license_url": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
                    "sha256": "c" * 64,
                }
            ],
            "themes": [
                {
                    "theme_slug": "egalite-et-discriminations",
                    "title": "L'égalité et la lutte contre les discriminations",
                    "macro_theme_bo": "EMC 5e",
                    "reperes_levels": ["5eme"],
                    "attendus_bo": ["Comprendre le principe républicain d'égalité."],
                    "scope_exclusions": ["Contentieux constitutionnel approfondi."],
                }
            ],
        }
    )
    assert emc_curr.subject == "emc"
    emc_meta = ThemeMeta.model_validate(
        {
            "schema_version": 1,
            "cycle": "cycle-4",
            "subject": "emc",
            "subject_code": "emc",
            "theme_slug": "egalite-et-discriminations",
            "title": "L'égalité et la lutte contre les discriminations",
            "reperes_levels": ["5eme"],
            "scope_exclusions": ["Contentieux constitutionnel approfondi."],
            "qa_status": "hitl_verified",
            "key_concepts": [
                {
                    "concept_id": "principe-egalite",
                    "label": "Principe d'égalité",
                    "reperes_level": "5eme",
                }
            ],
            "last_card_seq": 1,
            "last_quiz_seq": 1,
            "retired_ids": ["c4-emc-egalite-et-discriminations-c0001"],
        }
    )
    assert emc_meta.id_prefix == "c4-emc-egalite-et-discriminations"

    # 2) Rejet des caractères de contrôle YAML (`\f` issu de `"\frac"`, `\t` issu de `"\text"`)
    bad_yaml = tmp_path / "bad_escapes.yaml"
    bad_yaml.write_text(
        r'frac_corrompue: "\\(\frac{1}{2}\\)"'
        + "\n"
        + r'text_corrompu: "\\(\text{CO}_2\\)"'
        + "\n",
        encoding="utf-8",
    )
    loaded_bad = load_yaml(bad_yaml)
    with pytest.raises(ValidationError, match="contrôle ASCII"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="basic",
            front="Formule ?",
            back=loaded_bad["frac_corrompue"],
        )
    with pytest.raises(ValidationError, match="tabulation"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="basic",
            front="Gaz ?",
            back=loaded_bad["text_corrompu"],
        )

    # 3) Deux cartes visuelles avec le même énoncé mais des `occlusions` distinctes sont permises
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    dump_yaml_roundtrip(
        theme_dir / "flashcards.yaml",
        lambda d: d["cards"].__setitem__(
            3,
            {
                "id": "c4-svt-la-respiration-c0004",
                "concept_id": "echanges-alveolaires",
                "reperes_level": "5eme",
                "priority": "essentiel",
                "type": "basic",
                "front": d["cards"][0]["front"],
                "back": "Le dioxyde de carbone",
                "asset_id": "alveoles",
                "asset_role": "front_occluded",
                "occlusions": [
                    {
                        "id": "occ-diff",
                        "x": 55.0,
                        "y": 60.0,
                        "w": 20.0,
                        "h": 10.0,
                        "role": "target",
                        "badge": "?",
                    }
                ],
            },
        ),
    )
    assert validate_target(sample_repo).ok

    # 4) Avertissements de calibrage pédagogique (sans bloquer) puis doublons bloquants
    dump_yaml_roundtrip(
        theme_dir / "flashcards.yaml",
        lambda d: [c.__setitem__("priority", "essentiel") for c in d["cards"]],
    )
    dump_yaml_roundtrip(
        theme_dir / "quiz.yaml",
        lambda d: [
            (
                q.__setitem__("difficulty", "facile"),
                q.__setitem__("concept_id", "echanges-alveolaires"),
            )
            for q in d["questions"]
        ],
    )
    calib_rep = validate_target(sample_repo)
    assert calib_rep.ok
    calib_warns = {w.code for w in calib_rep.warnings}
    assert "PRIORITY_BALANCE_WARNING" in calib_warns
    assert "UNCOVERED_CONCEPT_IN_QUIZ" in calib_warns
    assert "QUIZ_DIFFICULTY_WARNING" in calib_warns

    # Injection d'un doublon exact de carte et de QCM -> erreurs bloquantes
    dump_yaml_roundtrip(
        theme_dir / "flashcards.yaml",
        lambda d: d["cards"][5].__setitem__("front", d["cards"][4]["front"]),
    )
    dump_yaml_roundtrip(
        theme_dir / "quiz.yaml",
        lambda d: d["questions"][1].__setitem__("question", d["questions"][0]["question"]),
    )
    dup_rep = validate_target(sample_repo)
    assert not dup_rep.ok
    dup_codes = {e.code for e in dup_rep.errors}
    assert "DUPLICATE_CARD_PROMPT" in dup_codes
    assert "DUPLICATE_QUIZ_QUESTION" in dup_codes


def test_pointer_occlusion_validation_and_unlabeled_asset_warning(sample_repo: Path) -> None:
    """Vérifie le contrat `role: 'pointer'` et l'avertissement `UNLABELED_ASSET_MASK_WARNING`."""
    ptr = OcclusionBox(
        id="ptr-nigeria",
        x=50,
        y=43,
        from_x=44,
        from_y=57,
        role="pointer",
        badge="?",
    )
    ptr_float = OcclusionBox(
        id="ptr-nigeria",
        x=50.0,
        y=43.0,
        from_x=44.0,
        from_y=57.0,
        role="pointer",
        badge="?",
    )
    c1 = Flashcard(
        concept_id="c1",
        reperes_level="5eme",
        priority="essentiel",
        type="basic",
        front="Quel pays est pointé ?",
        back="Le Nigeria",
        asset_id="carte",
        asset_role="front_occluded",
        occlusions=[ptr],
    )
    c2 = Flashcard(
        concept_id="c1",
        reperes_level="5eme",
        priority="essentiel",
        type="basic",
        front="Quel pays est pointé ?",
        back="Le Nigeria",
        asset_id="carte",
        asset_role="front_occluded",
        occlusions=[ptr_float],
    )
    assert compute_content_hash(card_canonical_fields(c1.model_dump(mode="json"))) == (
        compute_content_hash(card_canonical_fields(c2.model_dump(mode="json")))
    )

    # Erreurs géométriques sur `pointer` et `target`
    with pytest.raises(ValidationError, match="from_x"):
        OcclusionBox(id="p1", x=50, y=40, role="pointer")
    with pytest.raises(ValidationError, match="omettez"):
        OcclusionBox(id="p2", x=50, y=40, w=5, h=5, from_x=30, from_y=30, role="pointer")
    with pytest.raises(ValidationError, match="trop courte"):
        OcclusionBox(id="p3", x=50, y=40, from_x=52, from_y=41, role="pointer")
    with pytest.raises(ValidationError, match="obligatoires"):
        OcclusionBox(id="t1", x=10, y=10, role="target")
    with pytest.raises(ValidationError, match="pointer"):
        OcclusionBox(id="t2", x=10, y=10, w=10, h=10, from_x=30, from_y=30, role="target")

    # Interdiction d'un `front_occluded` ne contenant que `mask` sans `target` ni `pointer`
    with pytest.raises(ValidationError, match="au moins une cible"):
        Flashcard(
            concept_id="c1",
            reperes_level="5eme",
            priority="essentiel",
            type="basic",
            front="Question ?",
            back="Réponse",
            asset_id="carte",
            asset_role="front_occluded",
            occlusions=[OcclusionBox(id="m1", x=10, y=10, w=10, h=10, role="mask")],
        )
    with pytest.raises(ValidationError, match="au moins une cible"):
        QuizQuestion(
            concept_id="c1",
            reperes_level="5eme",
            difficulty="facile",
            question="Question ?",
            choices=["A", "B", "C", "D"],
            answer_index=0,
            explanation="Explication.",
            asset_id="carte",
            asset_role="front_occluded",
            occlusions=[OcclusionBox(id="m1", x=10, y=10, w=10, h=10, role="mask")],
        )

    # Si `has_labels: false` dans `assets.yaml`, un `role: 'target'` déclenche l'avertissement
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    dump_yaml_roundtrip(
        theme_dir / "assets.yaml",
        lambda d: d["assets"][0].__setitem__("has_labels", False),
    )
    dump_yaml_roundtrip(
        theme_dir / "quiz.yaml",
        lambda d: (
            d["questions"][0].__setitem__("asset_id", "alveoles"),
            d["questions"][0].__setitem__("asset_role", "front_occluded"),
            d["questions"][0].__setitem__(
                "occlusions",
                [{"id": "q-m", "x": 10.0, "y": 10.0, "w": 15.0, "h": 10.0, "role": "target"}],
            ),
        ),
    )
    rep = validate_target(sample_repo)
    assert rep.ok
    unlabeled_warns = [w for w in rep.warnings if w.code == "UNLABELED_ASSET_MASK_WARNING"]
    assert len(unlabeled_warns) == 2


def test_changelog_extraction_and_release_metadata_validation(sample_repo: Path) -> None:
    """Vérifie `extract_changelog_section` et la cohérence des 4 fichiers de version."""
    assert extract_changelog_section("", "0.2.2") is None
    assert extract_changelog_section("## [0.2.2] - 2026-12-03\n", "") is None

    sample_cl = (
        "# Journal\n\n"
        "## [0.2.2] - 2026-12-03\n\n"
        "### Ajouté\n"
        "- **Portail Web — Zoom** : détail complet de la version.\n\n"
        "---\n\n"
        "## [0.1.0] - 2026-11-24\n\n"
        "### Ajouté\n"
        "- **MVP — Socle initial** : livraison fondatrice.\n"
    )
    sec_022 = extract_changelog_section(sample_cl, "0.2.2")
    assert sec_022 is not None
    assert "**Portail Web — Zoom**" in sec_022
    assert "---" not in sec_022

    sec_010 = extract_changelog_section(sample_cl, "0.1.0")
    assert sec_010 is not None
    assert "**MVP — Socle initial**" in sec_010
    assert extract_changelog_section(sample_cl, "9.9.9") is None

    # 1) `pyproject.toml` mal formé -> INVALID_PYPROJECT_TOML
    pyproject = sample_repo / "pyproject.toml"
    pyproject.write_text("project = [\n", encoding="utf-8")
    bad_toml = validate_target(sample_repo)
    assert any(e.code == "INVALID_PYPROJECT_TOML" for e in bad_toml.errors)

    # 2) Version vide -> VERSION_MISMATCH
    pyproject.write_text('[project]\nname = "osarai"\n', encoding="utf-8")
    empty_ver = validate_target(sample_repo)
    assert any(e.code == "VERSION_MISMATCH" for e in empty_ver.errors)

    # 3) Désynchronisation `__init__.py` / `uv.lock` et `CHANGELOG.md` manquant
    pyproject.write_text('[project]\nname = "osarai"\nversion = "0.5.0"\n', encoding="utf-8")
    init_file = sample_repo / "src" / "osarai" / "__init__.py"
    init_file.parent.mkdir(parents=True, exist_ok=True)
    init_file.write_text('__version__ = "0.4.0"\n', encoding="utf-8")
    uv_lock = sample_repo / "uv.lock"
    uv_lock.write_text('name = "osarai"\nversion = "0.4.0"\n', encoding="utf-8")

    mismatch_rep = validate_target(sample_repo)
    err_files = {(e.code, e.file) for e in mismatch_rep.errors}
    assert ("VERSION_MISMATCH", "src/osarai/__init__.py") in err_files
    assert ("VERSION_MISMATCH", "uv.lock") in err_files
    assert ("CHANGELOG_MISSING_VERSION", "CHANGELOG.md") in err_files

    # 4) Section CHANGELOG télégraphique sans puce `- **Titre** : ...` -> rejetée
    init_file.write_text('__version__ = "0.5.0"\n', encoding="utf-8")
    uv_lock.write_text('name = "osarai"\nversion = "0.5.0"\n', encoding="utf-8")
    changelog_file = sample_repo / "CHANGELOG.md"
    changelog_file.write_text("## [0.5.0] - 2026-12-03\n\n- Trop court.\n", encoding="utf-8")
    short_cl_rep = validate_target(sample_repo)
    assert any(e.code == "CHANGELOG_MISSING_VERSION" for e in short_cl_rep.errors)

    # 5) Synchronisation complète des 4 fichiers -> OK
    changelog_file.write_text(
        "## [0.5.0] - 2026-12-03\n\n- **Domaine — Nouveauté** : explication complète.\n",
        encoding="utf-8",
    )
    ok_rep = validate_target(sample_repo)
    assert ok_rep.ok, [e.to_dict() for e in ok_rep.errors]


def test_real_repository_themes_pass_validation() -> None:
    """Confirme que tous les thèmes réels (schema_version: 2) et CHANGELOG.md sont à jour."""
    real_root = Path(__file__).resolve().parents[1]
    report = validate_target(real_root)
    assert report.ok, [i.to_dict() for i in report.errors]
    assert report.checked_themes >= 4
    unexpected_warnings = [w for w in report.warnings if w.code != "ASSET_SIZE_WARNING"]
    assert unexpected_warnings == []

    entries = audit_themes(real_root)
    assert len(entries) >= 4
    for entry in entries:
        assert entry.schema_version == 2
        assert entry.needs_update is False
        assert entry.curriculum_status == "synced"
    assert audit_themes(real_root, outdated_only=True) == []

    real_notes = extract_changelog_section(
        (real_root / "CHANGELOG.md").read_text(encoding="utf-8"), __version__
    )
    assert real_notes is not None and len(real_notes) > 150


def test_schema_v2_per_concept_quotas_curriculum_drift_and_audit(git_sample_repo: Path) -> None:
    """Vérifie `schema_version: 2`, quotas 3..5/concept, dérive BO, `audit_themes` et Git."""
    theme_dir = git_sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    curr_path = git_sample_repo / "curriculum" / "cycle-4" / "svt.yaml"

    # 1) En `schema_version: 2`, moins de 3 `key_concepts` dans `ThemeMeta` est rejeté
    raw_meta = load_yaml(theme_dir / "meta.yaml")
    raw_meta["schema_version"] = 2
    with pytest.raises(ValidationError, match="entre 3 et 15"):
        ThemeMeta.model_validate(raw_meta)

    # 2) En `schema_version: 1`, `< 20` cartes ou `< 10` QCM reste bloquant
    orig_cards = (theme_dir / "flashcards.yaml").read_text(encoding="utf-8")
    orig_quiz = (theme_dir / "quiz.yaml").read_text(encoding="utf-8")
    dump_yaml_roundtrip(theme_dir / "flashcards.yaml", lambda d: d["cards"].__delitem__(slice(5)))
    dump_yaml_roundtrip(theme_dir / "quiz.yaml", lambda d: d["questions"].__delitem__(slice(3)))
    v1_short = validate_target(git_sample_repo)
    v1_codes = {e.code for e in v1_short.errors}
    assert "V1_CARDS_COUNT_OUT_OF_RANGE" in v1_codes
    assert "V1_QUIZ_COUNT_OUT_OF_RANGE" in v1_codes
    (theme_dir / "flashcards.yaml").write_text(orig_cards, encoding="utf-8")
    (theme_dir / "quiz.yaml").write_text(orig_quiz, encoding="utf-8")

    # 3) Un NOUVEAU thème créé en `schema_version: 1` est bloqué par `--against-ref origin/main`
    dump_yaml_roundtrip(
        curr_path,
        lambda d: d["themes"].append(
            {
                "theme_slug": "nouveau-theme",
                "title": "Nouveau thème SVT",
                "macro_theme_bo": "Le corps humain et la santé",
                "reperes_levels": ["5eme"],
                "attendus_bo": ["Attendu test."],
                "scope_exclusions": ["Exclusion test."],
            }
        ),
    )
    new_dir = git_sample_repo / "content" / "cycle-4" / "svt" / "nouveau-theme"
    shutil.copytree(theme_dir, new_dir)
    for f_name in ("flashcards.yaml", "quiz.yaml", "assets.yaml"):
        txt = (new_dir / f_name).read_text(encoding="utf-8")
        (new_dir / f_name).write_text(
            txt.replace("la-respiration", "nouveau-theme"), encoding="utf-8"
        )
    shutil.move(
        new_dir / "assets" / "c4-svt-la-respiration--alveoles.webp",
        new_dir / "assets" / "c4-svt-nouveau-theme--alveoles.webp",
    )
    (new_dir / "summary.md").write_text(
        (new_dir / "summary.md")
        .read_text(encoding="utf-8")
        .replace("la-respiration", "nouveau-theme"),
        encoding="utf-8",
    )
    dump_yaml_roundtrip(
        new_dir / "meta.yaml",
        lambda d: (
            d.__setitem__("theme_slug", "nouveau-theme"),
            d.__setitem__("title", "Nouveau thème SVT"),
            d.__setitem__("scope_exclusions", ["Exclusion test."]),
        ),
    )
    new_v1_rep = validate_target(git_sample_repo, against_ref="origin/main")
    assert any(e.code == "NEW_THEME_MUST_USE_LATEST_SCHEMA" for e in new_v1_rep.errors)
    shutil.rmtree(new_dir)
    dump_yaml_roundtrip(curr_path, lambda d: d["themes"].pop())

    # 4) Migration vers `schema_version: 2` : contrôle `MISSING_CURRICULUM_SHA256`,
    #    `attendus_indices` obligatoires et bornes 3..5/concept
    assert ConceptEntry(
        concept_id="c1", label="L", reperes_level="5eme", attendus_indices=[2, 1]
    ).attendus_indices == [1, 2]
    for bad_indices in ([], [0], [-1], [1, 1]):
        with pytest.raises(ValidationError):
            ConceptEntry(
                concept_id="c1", label="L", reperes_level="5eme", attendus_indices=bad_indices
            )

    curr_model = CurriculumFile.model_validate(load_yaml(curr_path))
    expected_sha = compute_curriculum_theme_sha256(curr_model.themes[0])

    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda d: (
            d.__setitem__("schema_version", 2),
            d["key_concepts"].append(
                {
                    "concept_id": "effort-musculaire",
                    "label": "Adaptation à l'effort",
                    "reperes_level": "5eme",
                }
            ),
        ),
    )
    missing_sha_rep = validate_target(git_sample_repo)
    mis_codes = {e.code for e in missing_sha_rep.errors}
    assert "MISSING_CURRICULUM_SHA256" in mis_codes
    assert "MISSING_ATTENDUS_INDICES" in mis_codes
    assert "CONCEPT_TOO_FEW_CARDS" in mis_codes
    assert "CONCEPT_TOO_MANY_CARDS" in mis_codes
    assert "CONCEPT_TOO_FEW_QUIZ" in mis_codes
    assert any("attendus_indices manquant" in r for r in audit_themes(git_sample_repo)[0].reasons)

    # Test de `ATTENDU_INDEX_OUT_OF_RANGE` et `UNCOVERED_ATTENDU_BO`
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda m: (
            m["key_concepts"][0].__setitem__("attendus_indices", [1]),
            m["key_concepts"][1].__setitem__("attendus_indices", [1]),
            m["key_concepts"][2].__setitem__("attendus_indices", [99]),
        ),
    )
    bad_att_rep = validate_target(git_sample_repo)
    bad_att_codes = {e.code for e in bad_att_rep.errors}
    assert "ATTENDU_INDEX_OUT_OF_RANGE" in bad_att_codes
    assert "UNCOVERED_ATTENDU_BO" in bad_att_codes
    assert any(
        "attendu(s) BO non couvert(s)" in r for r in audit_themes(git_sample_repo)[0].reasons
    )

    # Test de `CONCEPT_TOO_MANY_QUIZ` (>= 7 sur un même concept)
    dump_yaml_roundtrip(
        theme_dir / "quiz.yaml",
        lambda d: [q.__setitem__("concept_id", "echanges-alveolaires") for q in d["questions"]],
    )
    too_many_q_rep = validate_target(git_sample_repo)
    assert any(e.code == "CONCEPT_TOO_MANY_QUIZ" for e in too_many_q_rep.errors)

    # Rééquilibrer avec 1 concept à 6 cartes + 6 QCM (`CONCEPT_DENSITY_WARNING`) et les autres à 4/3
    def _rebalance_cards(doc: dict) -> None:
        # 20 cartes existantes : 6 sur c1, 5 sur c2, 5 sur c3, et retrait propre des 4 dernières
        retired: list[str] = []
        while len(doc["cards"]) > 16:
            retired.append(doc["cards"].pop()["id"])
        targets = ["echanges-alveolaires"] * 6 + ["besoins-organes"] * 5 + ["effort-musculaire"] * 5
        for card_obj, cid in zip(doc["cards"], targets, strict=True):
            card_obj["concept_id"] = cid
        dump_yaml_roundtrip(
            theme_dir / "meta.yaml",
            lambda m: (
                m.__setitem__("curriculum_sha256", expected_sha),
                m.__setitem__("retired_ids", retired),
                m["key_concepts"][0].__setitem__("attendus_indices", [2]),
                m["key_concepts"][1].__setitem__("attendus_indices", [1]),
                m["key_concepts"][2].__setitem__("attendus_indices", [1, 2]),
            ),
        )

    def _rebalance_quiz(doc: dict) -> None:
        # 10 existantes + 2 nouvelles -> 6 sur c1 (warning), 3 sur c2, 3 sur c3
        for idx in (11, 12):
            doc["questions"].append(
                {
                    "concept_id": "effort-musculaire",
                    "reperes_level": "5eme",
                    "difficulty": "moyen" if idx == 11 else "difficile",
                    "question": f"Question QCM ajoutée {idx} sur l'effort musculaire ?",
                    "choices": [f"Bonne {idx}", f"Faux A {idx}", f"Faux B {idx}", f"Faux C {idx}"],
                    "answer_index": 0,
                    "explanation": f"Explication {idx}.",
                }
            )
        q_targets = (
            ["echanges-alveolaires"] * 6 + ["besoins-organes"] * 3 + ["effort-musculaire"] * 3
        )
        for q_obj, cid in zip(doc["questions"], q_targets, strict=True):
            q_obj["concept_id"] = cid

    dump_yaml_roundtrip(theme_dir / "flashcards.yaml", _rebalance_cards)
    dump_yaml_roundtrip(theme_dir / "quiz.yaml", _rebalance_quiz)
    assign_missing_ids(theme_dir)

    v2_ok = validate_target(git_sample_repo, against_ref="origin/main")
    assert v2_ok.ok, [e.to_dict() for e in v2_ok.errors]
    density_warns = [w for w in v2_ok.warnings if w.code == "CONCEPT_DENSITY_WARNING"]
    assert len(density_warns) == 2
    assert any(w.code == "TITLE_POLE_IMBALANCE_WARNING" for w in v2_ok.warnings)

    audit_clean = audit_themes(git_sample_repo)
    assert len(audit_clean) == 1
    assert audit_clean[0].needs_update is False
    assert audit_clean[0].curriculum_status == "synced"
    assert audit_themes(git_sample_repo, outdated_only=True) == []

    # 5) Modification du BO dans `curriculum/` -> `CURRICULUM_DRIFT_WARNING` + `drift`
    #    et test de `ATTENDU_LEXICAL_GAP_WARNING` lorsqu'un attendu lexicalement étranger est lié
    dump_yaml_roundtrip(
        curr_path,
        lambda d: d["themes"][0]["attendus_bo"].append(
            "Caractériser la photosynthèse chlorophyllienne des chloroplastes végétaux foliaires."
        ),
    )
    uncovered_drift = validate_target(git_sample_repo)
    assert any(e.code == "UNCOVERED_ATTENDU_BO" for e in uncovered_drift.errors)
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml",
        lambda m: m["key_concepts"][2].__setitem__("attendus_indices", [1, 2, 3]),
    )
    drift_rep = validate_target(git_sample_repo)
    assert drift_rep.ok
    drift_warn_codes = {w.code for w in drift_rep.warnings}
    assert "CURRICULUM_DRIFT_WARNING" in drift_warn_codes
    assert "ATTENDU_LEXICAL_GAP_WARNING" in drift_warn_codes
    drift_audit = audit_themes(git_sample_repo, outdated_only=True)
    assert len(drift_audit) == 1
    assert drift_audit[0].curriculum_status == "drift"
    assert drift_audit[0].needs_update is True

    # 6) Rétrogradation `schema_version: 2` -> `1` interdite face à `origin/main`
    new_sha = compute_curriculum_theme_sha256(
        CurriculumFile.model_validate(load_yaml(curr_path)).themes[0]
    )
    dump_yaml_roundtrip(
        theme_dir / "meta.yaml", lambda m: m.__setitem__("curriculum_sha256", new_sha)
    )
    subprocess.run(["git", "-C", str(git_sample_repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "commit", "-m", "upgrade to v2"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(git_sample_repo), "update-ref", "refs/remotes/origin/main", "HEAD"],
        check=True,
    )
    dump_yaml_roundtrip(theme_dir / "meta.yaml", lambda m: m.__setitem__("schema_version", 1))
    downgrade_rep = validate_target(git_sample_repo, against_ref="origin/main")
    assert any(e.code == "SCHEMA_VERSION_DOWNGRADED" for e in downgrade_rep.errors)


def test_audit_coverage_filters_incomplete_and_validation_errors(sample_repo: Path) -> None:
    """Vérifie `audit_coverage` (matrice Collège, `incomplete`, `missing_only`, erreurs)."""
    full = audit_coverage(sample_repo)
    assert full.curricula_expected == 15  # 7 en cycle-3 + 8 en cycle-4
    assert full.curricula_initialized == 1
    assert full.curricula_missing == 14
    assert full.themes_expected == 1
    assert full.themes_published == 1

    # Ajouter 2 thèmes (1 en 5eme incomplet, 1 en 4eme manquant) et déclarer `emc` dans bo_manifest
    curr_path = sample_repo / "curriculum" / "cycle-4" / "svt.yaml"
    dump_yaml_roundtrip(
        curr_path,
        lambda d: d["themes"].extend(
            [
                {
                    "theme_slug": "la-digestion",
                    "title": "La digestion",
                    "macro_theme_bo": "Le corps humain et la santé",
                    "reperes_levels": ["5eme"],
                    "attendus_bo": ["Expliquer la digestion."],
                    "scope_exclusions": ["Biochimie enzymatique avancée."],
                },
                {
                    "theme_slug": "tectonique",
                    "title": "Séismes et tectonique",
                    "macro_theme_bo": "La planète Terre",
                    "reperes_levels": ["4eme"],
                    "attendus_bo": ["Expliquer les séismes."],
                    "scope_exclusions": ["Sismologie du manteau profond."],
                },
            ]
        ),
    )
    inc_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-digestion"
    inc_dir.mkdir(parents=True, exist_ok=True)
    (inc_dir / "meta.yaml").write_text("schema_version: 2\n", encoding="utf-8")

    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "sources" / "bo_manifest.yaml",
        lambda d: d["subjects"].append(
            {
                "cycle": "cycle-4",
                "subject": "emc",
                "documents": [
                    {
                        "title": "BO EMC",
                        "url": "https://eduscol.education.gouv.fr/document/99/download",
                        "doc_type": "programme",
                        "publication_date": "2024-06-13",
                        "sha256": "b" * 64,
                    }
                ],
            }
        ),
    )

    cov_5e = audit_coverage(sample_repo, grade="5eme")
    assert cov_5e.curricula_expected == 8
    assert cov_5e.themes_expected == 2
    assert cov_5e.themes_published == 1
    assert cov_5e.themes_incomplete == 1
    assert cov_5e.themes_missing == 0
    emc_entry = next(s for s in cov_5e.subjects if s.subject == "emc")
    assert emc_entry.bo_manifest_declared is True
    assert emc_entry.curriculum_path == "curriculum/cycle-4/emc.yaml"

    svt_missing = audit_coverage(
        sample_repo, cycle="cycle-4", subject="svt", missing_only=True
    ).to_dict()
    assert svt_missing["themes_expected"] == 3
    assert svt_missing["themes_published"] == 1
    svt_themes = svt_missing["subjects"][0]["themes"]
    assert [t["status"] for t in svt_themes] == ["incomplete", "missing"]
    assert svt_themes[0]["theme_path"] == "content/cycle-4/svt/la-digestion"
    assert "quiz.yaml" in svt_themes[0]["missing_files"]
    assert svt_themes[1]["theme_path"] == "content/cycle-4/svt/tectonique"

    for bad_kwargs in [
        {"cycle": "cycle-2"},
        {"subject": "latin"},
        {"grade": "2nde"},
        {"cycle": "cycle-3", "grade": "5eme"},
        {"cycle": "cycle-3", "subject": "technologie"},
    ]:
        with pytest.raises(OsaraiError) as exc_info:
            audit_coverage(sample_repo, **bad_kwargs)
        assert exc_info.value.exit_code == ExitCode.VALIDATION_ERROR


def test_validate_latex_rejects_katex_spacing_before_script() -> None:
    """Rejette `\\,^\\circ` (incompatible KaTeX) et autorise `\\,\\text{°C}` ou `\\,{}^\\circ`."""
    with pytest.raises(ValueError, match="Exposant ou indice sans atome de base"):
        validate_latex_fragment(r"Température de \(37\,^\circ\text{C}\).")

    assert validate_latex_fragment(
        r"Températures : \(0\,\text{°C}\) et \(37\,{}^\circ\text{C}\)."
    ) == (
        2,
        0,
    )


def test_validate_latex_katex_errors_unwrapped_cmds_and_inline_only() -> None:
    """Couvre les macros hors délimiteurs, erreurs KaTeX et l'interdiction de `\\[...\\]` inline."""
    # Spans de code et blocs de code ne déclenchent aucun faux positif
    assert validate_latex_fragment(r"Code `\text{CO}_2` et formule \(\text{O}_2\).") == (1, 0)

    # Commande LaTeX oubliée hors délimiteurs
    with pytest.raises(ValueError, match="hors délimiteurs mathématiques"):
        validate_latex_fragment(r"Le gaz \text{CO}_2 est absorbé.")

    # Erreurs KaTeX (exposant tronqué, double exposant/indice, \left/\right, \begin/\end)
    for bad_katex in [
        r"\(\text{CO}_\)",
        r"\(\frac{x^}{2}\)",
        r"\(x^2^3\)",
        r"\(u_n_1\)",
        r"\(\left( \frac{1}{2}\)",
        r"\(\begin{aligned} x &= 1 \end{pmatrix}\)",
        r"\(\begin{aligned} x &= 1\)",
    ]:
        with pytest.raises(ValueError):
            validate_latex_fragment(bad_katex)

    # Expressions valides combinant indice + exposant ou accolades imbriquées
    assert validate_latex_fragment(r"\(x_n^2 + x^{2^3} + \left(\frac{1}{2}\right)\)") == (1, 0)

    # Interdiction de \[...\] dans Flashcard et QuizQuestion (compilés par md.renderInline)
    with pytest.raises(ValidationError, match="bloc"):
        Flashcard(
            concept_id="echanges-alveolaires",
            reperes_level="5eme",
            priority="essentiel",
            type="basic",
            front=r"Formule : \[x = 1\]",
            back="1",
        )
    with pytest.raises(ValidationError, match="bloc"):
        QuizQuestion(
            concept_id="echanges-alveolaires",
            reperes_level="5eme",
            difficulty="facile",
            question=r"Que vaut \[x = 1\] ?",
            choices=["1", "2", "3", "4"],
            answer_index=0,
            explanation="Explication.",
        )


def test_summary_math_block_requires_blank_lines(sample_repo: Path) -> None:
    """Reproduit le bogue `\\[...\\]` sans lignes vides dans une liste de `summary.md`."""
    summary_path = sample_repo / "content/cycle-4/svt/la-respiration/summary.md"
    original = summary_path.read_text(encoding="utf-8")

    broken = original.replace(
        "## Pièges fréquents au contrôle",
        (
            "1. Étape :\n   \\[A + B \\rightarrow C\\]\n"
            "   Suite immédiate.\n\n## Pièges fréquents au contrôle"
        ),
    )
    summary_path.write_text(broken, encoding="utf-8")
    report_broken = validate_target(sample_repo)
    assert not report_broken.ok
    assert any(i.code == "SUMMARY_MATH_NOT_RENDERED" for i in report_broken.issues)

    fixed = original.replace(
        "## Pièges fréquents au contrôle",
        (
            "1. Étape :\n\n   \\[A + B \\rightarrow C\\]\n\n"
            "   Suite isolée.\n\n## Pièges fréquents au contrôle"
        ),
    )
    summary_path.write_text(fixed, encoding="utf-8")
    report_fixed = validate_target(sample_repo)
    assert report_fixed.ok


@respx.mock
def test_curriculum_auditor_svt_nutrition_retrospective_c3_and_resource_probes(
    sample_repo: Path,
) -> None:
    """Reproduit le cas réel SVT 5e (nutrition animale omise) et teste C3 + `--probe-resources`."""
    # 1) Sans `.osarai_tmp/bo_texts/` : `BO_TEXTS_NOT_EXTRACTED` et `MISSING_REPERES_DOC`
    initial = audit_curricula(sample_repo)
    assert len(initial) == 1
    init_codes = {i.code for i in initial[0].issues}
    assert "BO_TEXTS_NOT_EXTRACTED" in init_codes
    assert "MISSING_REPERES_DOC" in init_codes
    assert "EMPTY_GRADE_IN_CURRICULUM" in init_codes

    # 2) Simulation rétrospective du bogue SVT 5e sur BO consolidé (> 50 pages) :
    #    - `bo_manifest.yaml` avec document `ressource` partiel (1 seul macro-thème sur 2)
    #    - thème composite ne gardant que le pôle végétal dans `attendus_bo`
    #    - tableau BO combinant l'énoncé animal (microorganismes/ciliés/organes) et végétal
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "sources" / "bo_manifest.yaml",
        lambda d: d["subjects"][0]["documents"].append(
            {
                "title": "Ressources d'accompagnement — Le corps humain et la santé",
                "url": "https://eduscol.education.gouv.fr/document/55555/download",
                "doc_type": "ressource",
                "publication_date": "2020-09-01",
                "sha256": "b" * 64,
            }
        ),
    )
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "cycle-4" / "svt.yaml",
        lambda d: d["themes"].extend(
            [
                {
                    "theme_slug": "nutrition-incomplet",
                    "title": "La nutrition des animaux et des plantes chlorophylliennes",
                    "macro_theme_bo": "Le vivant et son évolution",
                    "reperes_levels": ["5eme", "4eme"],
                    "attendus_bo": [
                        "Expliquer la photosynthèse des plantes chlorophylliennes à la lumière.",
                        (
                            "Décrire le prélèvement racinaire de l'eau et des sels "
                            "minéraux par les plantes."
                        ),
                        (
                            "Relier les stomates foliaires des plantes à l'absorption "
                            "du dioxyde de carbone."
                        ),
                    ],
                    "scope_exclusions": ["Cycle de Calvin biochimique (Lycée)."],
                },
                {
                    "theme_slug": "theme-surcharge",
                    "title": "Évolution biologique",
                    "macro_theme_bo": "Le vivant et son évolution",
                    "reperes_levels": ["3eme"],
                    "attendus_bo": [f"Attendu génétique distinct numéro {k}." for k in range(1, 7)],
                    "scope_exclusions": ["Génétique des populations (Lycée)."],
                },
            ]
        ),
    )

    bo_svt_dir = sample_repo / ".osarai_tmp" / "bo_texts" / "cycle-4-svt"
    bo_svt_dir.mkdir(parents=True, exist_ok=True)
    pages_blocks = [f"## Page {p}\nAutre discipline avant SVT.\n" for p in range(1, 52)]
    pages_blocks.append(
        "## Page 52\nD'après le BOEN n° 31\nSciences de la vie et de la Terre\n"
        "| Compétences travaillées | Domaines du socle |\n"
        "| --- | --- |\n"
        "| Pratiquer des démarches scientifiques complexes dans des laboratoires scolaires | 4 |\n"
        "| Connaissances et compétences associées | Exemples de situations |\n"
        "| --- | --- |\n"
        "| Relier les besoins des cellules d'un organe et l'approvisionnement en dioxygène "
        "par les alvéoles pulmonaires \uf0b7 Relier les besoins des cellules animales aux "
        "fonctions des organes digestifs et symbiose avec les microorganismes ciliés du rumen "
        "\uf0b7 Expliquer la photosynthèse des plantes chlorophylliennes à la lumière "
        "et la production foliaire de matière organique |\n"
    )
    pages_blocks.append(
        "## Page 53\nTechnologie\n| Connaissances et compétences associées | Ex |\n"
    )
    (bo_svt_dir / "01-programme-cycle-4.md").write_text("\n".join(pages_blocks), encoding="utf-8")

    svt_aud = audit_curricula(sample_repo, cycle="cycle-4", subject="svt")[0]
    assert svt_aud.bo_texts_status == "audited"
    assert svt_aud.bo_statements_checked == 3
    assert svt_aud.bo_statements_covered == 2
    svt_codes = {i.code for i in svt_aud.issues}
    assert "PARTIAL_BO_RESOURCES_WARNING" in svt_codes
    assert "COMPOSITE_THEME_WARNING" in svt_codes
    assert "OVERLOADED_THEME_WARNING" in svt_codes
    assert "BO_STATEMENT_LOW_COVERAGE" in svt_codes

    # 3) Découpage C3 `Sixième` (2e colonne) et sélection du PDF `programme` le plus récent
    c3_curr = sample_repo / "curriculum" / "cycle-3"
    c3_curr.mkdir(parents=True, exist_ok=True)
    (c3_curr / "physique-chimie.yaml").write_text(
        """schema_version: 1
cycle: "cycle-3"
subject: "physique-chimie"
subject_code: "pc"
subject_label: "Physique-Chimie (Sciences 6e)"
bo_sources:
  - title: "BO Sciences Cycle 3"
    producer: "MEN"
    publication_date: 2023-06-22
    url: "https://eduscol.education.gouv.fr/document/777/download"
    license_spdx: "Etalab-2.0"
    license_url: "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"
    sha256: "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
themes:
  - theme_slug: "melanges-et-etats"
    title: "États et mélanges de la matière"
    macro_theme_bo: "Matière, mouvement, énergie, information"
    reperes_levels: ["6eme"]
    attendus_bo:
      - "Distinguer les mélanges homogènes et hétérogènes par filtration et décantation."
    scope_exclusions:
      - " Chromatographie sur couche mince."
""",
        encoding="utf-8",
    )
    c3_bo_dir = sample_repo / ".osarai_tmp" / "bo_texts" / "cycle-3-physique-chimie"
    c3_bo_dir.mkdir(parents=True, exist_ok=True)
    (c3_bo_dir / "01-ancien.md").write_text(
        "## Page 1\nAncien programme abrogé.\n", encoding="utf-8"
    )
    (c3_bo_dir / "02-nouveau.md").write_text(
        "## Page 1\nMatière, mouvement, énergie, information\n"
        "| Attendus de fin de cours moyen | Attendus de fin de sixième |\n"
        "| --- | --- |\n"
        "| Connaissances CM1/CM2 non évaluées ici | Distinguer les mélanges homogènes et "
        "hétérogènes par filtration et décantation |\n"
        "Le vivant, sa diversité et les fonctions qui le caractérisent\n"
        "| Attendus de fin de cours moyen | Attendus de fin de sixième |\n"
        "| --- | --- |\n"
        "| CM | Décrire le développement des insectes pollinisateurs et des amphibiens |\n",
        encoding="utf-8",
    )
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "sources" / "bo_manifest.yaml",
        lambda d: d["subjects"].append(
            {
                "cycle": "cycle-3",
                "subject": "physique-chimie",
                "documents": [
                    {
                        "title": "Ancien BO C3",
                        "url": "https://eduscol.education.gouv.fr/document/776/download",
                        "doc_type": "programme",
                        "publication_date": "2020-07-30",
                        "sha256": "c" * 64,
                    },
                    {
                        "title": "Nouveau BO C3 2023",
                        "url": "https://eduscol.education.gouv.fr/document/777/download",
                        "doc_type": "programme",
                        "publication_date": "2023-06-22",
                        "sha256": "c" * 64,
                    },
                ],
            }
        ),
    )
    c3_aud = audit_curricula(sample_repo, cycle="cycle-3", subject="physique-chimie")[0]
    assert c3_aud.bo_statements_checked == 1
    assert c3_aud.bo_statements_covered == 1
    assert c3_aud.bo_recall_ratio == 1.0

    # 4) Sonde `--probe-resources` mockée (`ready`, `partial_resources`, `bo_gap...`)
    sources = SourcesPolicy.model_validate(load_yaml(sample_repo / "sources.yaml"))
    respx.get("https://fr.vikidia.org/w/api.php").mock(
        side_effect=lambda req: httpx.Response(
            200,
            json={
                "query": {
                    "search": (
                        [{"title": "Évolution", "wordcount": 420, "snippet": "Génétique"}]
                        if "Évolution" in str(req.url)
                        else [{"title": "Ébauche", "wordcount": 40, "snippet": "Court"}]
                    )
                }
            },
        )
    )
    respx.get("https://fr.wikipedia.org/w/api.php").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": {"search": [{"title": "Article", "wordcount": 900, "snippet": "Texte"}]}
            },
        )
    )
    respx.get("https://commons.wikimedia.org/w/api.php").mock(
        return_value=httpx.Response(200, json={"query": {"pages": {}}})
    )

    probed = audit_curricula(
        sample_repo,
        cycle="cycle-4",
        subject="svt",
        missing_only=True,
        probe_resources=True,
        sources=sources,
    )[0]
    by_slug = {p.theme_slug: p for p in probed.resource_probes}
    assert "la-respiration" not in by_slug  # masqué par `missing_only=True`
    assert by_slug["nutrition-incomplet"].readiness == "bo_gap_or_missing_grounding"
    assert by_slug["theme-surcharge"].readiness == "bo_gap_or_missing_grounding"

    c3_probed = audit_curricula(
        sample_repo,
        cycle="cycle-3",
        subject="physique-chimie",
        probe_resources=True,
        sources=sources,
    )[0]
    assert c3_probed.resource_probes[0].readiness == "partial_resources"
    assert any("MISSING_COMMONS_DIAGRAMS" in n for n in c3_probed.resource_probes[0].notes)

    # Erreurs de validation d'arguments
    with pytest.raises(OsaraiError):
        audit_curricula(sample_repo, probe_resources=True, sources=None)
    for bad_kw in [
        {"cycle": "cycle-9"},
        {"subject": "astrologie"},
        {"grade": "terminale"},
        {"cycle": "cycle-3", "grade": "5eme"},
    ]:
        with pytest.raises(OsaraiError):
            audit_curricula(sample_repo, **bad_kw)


def test_related_themes_intra_cycle_exclusions_and_methods_section(
    sample_repo: Path,
) -> None:
    """Vérifie `related_themes`, `INTRA_CYCLE_EXCLUSION_WARNING` et la section Méthodes."""
    svt_curr_path = sample_repo / "curriculum" / "cycle-4" / "svt.yaml"
    base_curr = CurriculumFile.model_validate(load_yaml(svt_curr_path))
    sha_before = compute_curriculum_theme_sha256(base_curr.themes[0])

    # 1) Rejet d'une auto-référence ou d'un slug inconnu dans `related_themes`
    bad_self = load_yaml(svt_curr_path)
    bad_self["themes"][0]["related_themes"] = ["la-respiration"]
    with pytest.raises(ValidationError):
        CurriculumFile.model_validate(bad_self)

    bad_unknown = load_yaml(svt_curr_path)
    bad_unknown["themes"][0]["related_themes"] = ["chapitre-inexistant"]
    with pytest.raises(ValidationError):
        CurriculumFile.model_validate(bad_unknown)

    # 2) Lien `related_themes` valide sans altérer `curriculum_sha256` + exclusion intra-cycle
    dump_yaml_roundtrip(
        svt_curr_path,
        lambda d: (
            d["themes"][0].update({"related_themes": ["circulation-effort"]}),
            d["themes"].append(
                {
                    "theme_slug": "circulation-effort",
                    "title": "Circulation sanguine et adaptation à l'effort",
                    "macro_theme_bo": "Le corps humain et la santé",
                    "reperes_levels": ["5eme"],
                    "attendus_bo": ["Expliquer la mise en mouvement du sang par le cœur."],
                    "scope_exclusions": [
                        "Régulation de la pression artérielle (traitée en classe de 4ème)."
                    ],
                    "related_themes": ["la-respiration"],
                }
            ),
        ),
    )
    updated_curr = CurriculumFile.model_validate(load_yaml(svt_curr_path))
    assert compute_curriculum_theme_sha256(updated_curr.themes[0]) == sha_before

    svt_audit = audit_curricula(sample_repo, cycle="cycle-4", subject="svt")[0]
    intra_issues = [i for i in svt_audit.issues if i.code == "INTRA_CYCLE_EXCLUSION_WARNING"]
    assert len(intra_issues) == 1
    assert intra_issues[0].theme_slug == "circulation-effort"

    # Dès que l'exclusion renvoie au Lycée (ou à un `theme_slug` frère), l'alerte disparaît
    dump_yaml_roundtrip(
        svt_curr_path,
        lambda d: d["themes"][1].update(
            {
                "scope_exclusions": [
                    "Régulation neuro-hormonale de la pression artérielle (programme de Lycée)."
                ]
            }
        ),
    )
    svt_audit_clean = audit_curricula(sample_repo, cycle="cycle-4", subject="svt")[0]
    assert not any(i.code == "INTRA_CYCLE_EXCLUSION_WARNING" for i in svt_audit_clean.issues)

    # 3) Initialiser un commit Git de base puis ajouter un nouveau thème sans section Méthodes
    subprocess.run(["git", "init"], cwd=sample_repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=sample_repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=sample_repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "add", "."], cwd=sample_repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "base"],
        cwd=sample_repo,
        check=True,
        capture_output=True,
    )

    new_theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "circulation-effort"
    shutil.copytree(
        sample_repo / "content" / "cycle-4" / "svt" / "la-respiration",
        new_theme_dir,
    )
    expected_new_sha = compute_curriculum_theme_sha256(
        CurriculumFile.model_validate(load_yaml(svt_curr_path)).themes[1]
    )
    dump_yaml_roundtrip(
        new_theme_dir / "meta.yaml",
        lambda d: d.update(
            {
                "schema_version": 2,
                "theme_slug": "circulation-effort",
                "title": "Circulation sanguine et adaptation à l'effort",
                "scope_exclusions": [
                    "Régulation neuro-hormonale de la pression artérielle (programme de Lycée)."
                ],
                "curriculum_sha256": expected_new_sha,
                "key_concepts": [
                    {
                        "concept_id": "coeur-double-pompe",
                        "label": "Rôle du cœur cloisonné",
                        "reperes_level": "5eme",
                        "attendus_indices": [1],
                    },
                    {
                        "concept_id": "vaisseaux-sanguins",
                        "label": "Artères, capillaires et veines",
                        "reperes_level": "5eme",
                        "attendus_indices": [1],
                    },
                    {
                        "concept_id": "adaptation-effort",
                        "label": "Adaptation cardiorespiratoire à l'effort",
                        "reperes_level": "5eme",
                        "attendus_indices": [1],
                    },
                ],
                "last_card_seq": 0,
                "last_quiz_seq": 0,
                "retired_ids": [],
            }
        ),
    )
    (new_theme_dir / "assets.yaml").write_text("schema_version: 1\nassets: []\n", encoding="utf-8")
    shutil.rmtree(new_theme_dir / "assets", ignore_errors=True)
    cards_raw = []
    quiz_raw = []
    for c_id in ("coeur-double-pompe", "vaisseaux-sanguins", "adaptation-effort"):
        for k in range(1, 4):
            cards_raw.append(
                {
                    "concept_id": c_id,
                    "reperes_level": "5eme",
                    "priority": "essentiel",
                    "type": "basic",
                    "front": f"Question circulation {c_id} {k} ?",
                    "back": f"Réponse sang cœur effort {c_id} {k}.",
                }
            )
            quiz_raw.append(
                {
                    "concept_id": c_id,
                    "reperes_level": "5eme",
                    "difficulty": "facile",
                    "question": f"QCM circulation {c_id} {k} ?",
                    "choices": [f"Bonne {k}", f"Faux A {k}", f"Faux B {k}", f"Faux C {k}"],
                    "answer_index": 0,
                    "explanation": "Le cœur met le sang en mouvement dans un circuit fermé.",
                }
            )
    dump_yaml_roundtrip(new_theme_dir / "flashcards.yaml", lambda d: d.update({"cards": cards_raw}))
    dump_yaml_roundtrip(new_theme_dir / "quiz.yaml", lambda d: d.update({"questions": quiz_raw}))
    (new_theme_dir / "summary.md").write_text(
        "## L'essentiel à retenir\n\nLe cœur met le sang en mouvement.\n\n"
        "## Définitions clés\n\n- **Cœur** : muscle creux cloisonné.\n\n"
        "## Schémas et repères\n\nCircuit fermé artères, capillaires, veines.\n\n"
        "## Pièges fréquents au contrôle\n\nLe sang rouge et bleu ne se mélange pas.\n",
        encoding="utf-8",
    )
    assign_missing_ids(new_theme_dir)

    rep_warn_only = validate_target(sample_repo)
    assert rep_warn_only.ok
    assert any(i.code == "SUMMARY_MISSING_METHODS_WARNING" for i in rep_warn_only.issues)

    rep_missing_methods = validate_target(sample_repo, against_ref="HEAD")
    assert not rep_missing_methods.ok
    assert any(i.code == "NEW_THEME_MISSING_METHODS_SECTION" for i in rep_missing_methods.issues)

    (new_theme_dir / "summary.md").write_text(
        "## L'essentiel à retenir\n\nLe cœur met le sang en mouvement.\n\n"
        "## Définitions clés\n\n- **Cœur** : muscle creux cloisonné.\n\n"
        "## Méthodes et exercices-types résolus\n\n"
        "Comparer le débit sanguin au repos et à l'effort.\n\n"
        "## Schémas et repères\n\nCircuit fermé artères, capillaires, veines.\n\n"
        "## Pièges fréquents au contrôle\n\nLe sang rouge et bleu ne se mélange pas.\n",
        encoding="utf-8",
    )
    rep_with_methods = validate_target(sample_repo, against_ref="HEAD")
    assert rep_with_methods.ok


def test_curriculum_auditor_bo_2024_2025_emc_anglais_technologie() -> None:
    """Vérifie le tranchage Cycle 4 et l'extraction BO 2024–2025 (EMC, Anglais, Technologie)."""
    from osarai.curriculum_auditor import (
        CYCLE_PROGRESSION_SUBJECTS,
        STRICT_ANNUAL_SUBJECTS,
        _extract_atomic_bo_statements,
        _filter_subject_pages,
    )

    assert {"emc", "francais", "anglais"} <= STRICT_ANNUAL_SUBJECTS
    assert "technologie" in CYCLE_PROGRESSION_SUBJECTS

    # 1) EMC 2024 : page 1 sommaire ignorée, page partagée 6e/5e nettoyée, coupure à LYCÉE
    emc_pages = [
        (1, "Sommaire\nCinquième : Égalité, fraternité et solidarité\n"),
        (
            14,
            "Sixième : Apprendre à vivre dans une société démocratique\n"
            "| Notions abordées | Contenus d’enseignement | Démarches |\n"
            "| --- | --- |\n"
            "| Vie privée | L’enfant a droit au respect de sa vie privée "
            "numérique et familiale. | |\n",
        ),
        (
            16,
            "Avoir des droits (6e)\n"
            "Cinquième : Égalité, fraternité et solidarité\n"
            "| Notions abordées | Contenus d’enseignement | Démarches |\n"
            "| --- | --- |\n"
            "| Vie privée | Contenu de sixième à exclure impérativement du cycle quatre. | |\n"
            "| Notions abordées | Contenus d’enseignement | Démarches |\n"
            "| --- | --- |\n"
            "| Égalité | \uf0b7 L’égalité entre les femmes et les hommes est garantie "
            "par la Constitution et la loi. | |\n",
        ),
        (
            20,
            "Troisième : Faire vivre la démocratie\n"
            "| Notions abordées | Contenus d’enseignement | Démarches |\n"
            "| --- | --- |\n"
            "| Constitution | \uf0b7 La Constitution garantit la séparation des pouvoirs "
            "et la laïcité républicaine. | |\n",
        ),
        (
            22,
            "LYCÉE\n"
            "| Notions abordées | Contenus d’enseignement | Démarches |\n"
            "| --- | --- |\n"
            "| Cohésion | Contenu lycée à ignorer pour le collège et le cycle quatre. | |\n",
        ),
    ]
    emc_c4 = _filter_subject_pages("cycle-4", "emc", emc_pages)
    assert [p for p, _ in emc_c4] == [16, 20]
    emc_stmts = _extract_atomic_bo_statements("cycle-4", emc_c4, subject="emc")
    assert len(emc_stmts) == 2
    assert all(
        "sixième" not in txt.lower() and "lycée" not in txt.lower() for _, txt, _ in emc_stmts
    )

    emc_c3 = _filter_subject_pages("cycle-3", "emc", emc_pages)
    assert [p for p, _ in emc_c3] == [14]

    # EMC page unique sans double tableau sur la page de départ
    emc_single = _filter_subject_pages(
        "cycle-4",
        "emc",
        [
            (1, "Sommaire\n"),
            (
                2,
                "Cinquième : Égalité\n"
                "| Notions abordées | Contenus d’enseignement |\n"
                "| --- | --- |\n"
                "| Parité | La parité garantit une représentation équilibrée "
                "des citoyennes et citoyens. |\n",
            ),
        ],
    )
    assert len(_extract_atomic_bo_statements("cycle-4", emc_single, subject="emc")) == 1

    # 2) Anglais 2025 : sommaire ignoré, 6e isolée vs 5e-3e, Axes + Phonologie + Grammaire
    anglais_pages = [
        (1, "Sommaire\nClasse de sixième\nClasse de cinquième\n"),
        (
            5,
            "Classe de sixième\n"
            "Axe 1. Contes de sixième\n"
            "Cet axe de sixième explore les personnages imaginaires élémentaires du primaire.\n"
            "Objets d’étude possibles\n",
        ),
        (
            13,
            "Fin de grammaire sixième hors cycle quatre.\n"
            "Classe de cinquième\n"
            "Axe 6. Le Royaume-Uni\n"
            "Découvrir les nations constitutives, le patrimoine britannique "
            "et la monarchie parlementaire.\n"
            "Objets d’étude possibles\n"
            "Phonologie et prosodie\n"
            "| A1+ |\n"
            "| --- |\n"
            "| La prononciation du -s final et de la terminaison -ed régulière : "
            "played /pleɪd/ ; watched /wɒtʃt/. |\n"
            "| A2 |\n"
            "| Les voyelles longues et courtes et les diphtongues anglophones : "
            "sheep /iː/, ship /ɪ/. |\n"
            "Lexique en lien avec les axes culturels\n"
            "Grammaire A1+ / A2\n"
            "Le verbe\n"
            "\uf02d (A2) Utiliser le prétérit simple régulier et irrégulier\n"
            "pour raconter des événements passés datés : I watched a film.\n"
            "Le nom : forme et fonction du groupe nominal\n"
            "\uf02d (A2) Employer comparatifs, superlatifs et antonymes "
            "(quiet/noisy, urban/rural, etc.)\n",
        ),
    ]
    en_c4 = _filter_subject_pages("cycle-4", "anglais", anglais_pages)
    assert [p for p, _ in en_c4] == [13]
    en_stmts = _extract_atomic_bo_statements("cycle-4", en_c4, subject="anglais")
    assert len(en_stmts) == 5
    assert all("sixième" not in txt.lower() for _, txt, _ in en_stmts)

    en_c3 = _filter_subject_pages("cycle-3", "anglais", anglais_pages)
    assert [p for p, _ in en_c3] == [5, 13]
    en_c3_stmts = _extract_atomic_bo_statements("cycle-3", en_c3, subject="anglais")
    assert any("sixième" in txt.lower() for _, txt, _ in en_c3_stmts)

    # 3) Technologie 2024 : tableaux `5e | 4e | 3e` (y compris fusionnés) + puces `Connaissances`
    techno_pages = [
        (
            4,
            "Bulletin officiel n° 9 du 29 février 2024\n"
            "Connaissances\n"
            "\uf0be Les grands types d’apprentissage automatique des intelligences artificielles\n"
            "et leurs usages sociétaux et éthiques ;\n"
            "o unités de quantité d’information : bit, octet, multiples "
            "et taille des fichiers numériques ;\n"
            "Autre rubrique hors connaissances.\n"
            "Liens avec le CRCN\n"
            "\uf0be Item CRCN à ne pas extraire comme connaissance disciplinaire principale.\n"
            "© Ministère de l’Éducation nationale\n"
            "|  | 5e |  |  | 4e |  |  | 3e |  |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "|  | Collecter, trier et classer des fichiers numériques mesurés par capteurs "
            "Comparer des principes techniques de motorisation mécanique "
            "par poulies et engrenages |  "
            "| Paramétrer une adresse IPv4 fixe sur un commutateur de réseau local connecté "
            "| Paramétrer une adresse IPv4 fixe sur un commutateur de réseau local connecté |  "
            "| Élaborer un schéma-bloc complet de la chaîne d’énergie et d’information |  |\n",
        ),
    ]
    tec_stmts = _extract_atomic_bo_statements("cycle-4", techno_pages, subject="technologie")
    texts = [txt for _, txt, _ in tec_stmts]
    assert len(tec_stmts) == 6
    assert sum("IPv4 fixe" in t for t in texts) == 1  # déduplication cellule fusionnée
    assert any("intelligences artificielles" in t for t in texts)
    assert any("bit, octet" in t for t in texts)
    assert not any("Item CRCN" in t for t in texts)
