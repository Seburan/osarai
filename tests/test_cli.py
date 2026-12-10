"""Tests CLI (`typer.testing.CliRunner`) pour les Jalons 1 et 2."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import httpx
import respx
from PIL import Image
from typer.testing import CliRunner

from osarai import __version__
from osarai.cli import app
from osarai.yaml_io import dump_yaml_roundtrip

runner = CliRunner()


def test_cli_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_cli_validate_text_and_json_modes(sample_repo: Path) -> None:
    res_txt = runner.invoke(app, ["validate", "--repo-root", str(sample_repo)])
    assert res_txt.exit_code == 0
    assert "Validation réussie" in res_txt.stdout

    res_json = runner.invoke(app, ["validate", "--repo-root", str(sample_repo), "--json"])
    assert res_json.exit_code == 0
    data = json.loads(res_json.stdout)
    assert data["ok"] is True
    assert data["checked_themes"] == 1
    assert data["error_count"] == 0

    # Image entre 150 Ko et 300 Ko : sortie CLI code 0 malgré l'avertissement ASSET_SIZE_WARNING
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"
    asset_path = theme_dir / "assets" / "c4-svt-la-respiration--alveoles.webp"
    med_img = Image.effect_noise((520, 420), 100.0).convert("RGB")
    med_img.save(asset_path, format="WEBP", lossless=True)
    med_sha = hashlib.sha256(asset_path.read_bytes()).hexdigest()
    dump_yaml_roundtrip(
        theme_dir / "assets.yaml",
        lambda d: (
            d["assets"][0].__setitem__("width", 520),
            d["assets"][0].__setitem__("height", 420),
            d["assets"][0].__setitem__("sha256", med_sha),
        ),
    )
    warn_cli = runner.invoke(app, ["validate", "--repo-root", str(sample_repo), "--json"])
    assert warn_cli.exit_code == 0
    warn_payload = json.loads(warn_cli.stdout)
    assert warn_payload["ok"] is True
    assert warn_payload["error_count"] == 0
    assert warn_payload["warning_count"] == 2
    assert {i["code"] for i in warn_payload["issues"]} == {
        "THEME_SCHEMA_OUTDATED",
        "ASSET_SIZE_WARNING",
    }


def test_cli_assign_ids_and_validate_failure_exit_code_2(sample_repo: Path) -> None:
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"

    def _add_items_without_id(doc: dict) -> None:
        doc["cards"].append(
            {
                "concept_id": "echanges-alveolaires",
                "reperes_level": "5eme",
                "priority": "essentiel",
                "type": "basic",
                "front": "Nouvelle carte via CLI ?",
                "back": "Réponse CLI.",
            }
        )

    dump_yaml_roundtrip(theme_dir / "flashcards.yaml", _add_items_without_id)

    fail_res = runner.invoke(app, ["validate", "--repo-root", str(sample_repo), "--json"])
    assert fail_res.exit_code == 2
    fail_payload = json.loads(fail_res.stdout)
    assert fail_payload["ok"] is False
    missing_issue = next(i for i in fail_payload["issues"] if i["code"] == "MISSING_CARD_ID")
    assert missing_issue["expected_id"] == "c4-svt-la-respiration-c0021"

    assign_res = runner.invoke(app, ["assign-ids", "--theme", str(theme_dir), "--json"])
    assert assign_res.exit_code == 0
    assign_payload = json.loads(assign_res.stdout)
    assert assign_payload["assigned_card_ids"] == ["c4-svt-la-respiration-c0021"]

    ok_res = runner.invoke(app, ["validate", "--repo-root", str(sample_repo)])
    assert ok_res.exit_code == 0


def test_cli_validate_feedback_mode(tmp_path: Path) -> None:
    fb = tmp_path / "fb.json"
    fb.write_text(
        json.dumps(
            {
                "schema": "osarai-feedback-v1",
                "exported_at": "2026-11-20T10:00:00Z",
                "items": [
                    {
                        "cycle": "cycle-4",
                        "subject": "svt",
                        "theme_slug": "la-respiration",
                        "item_id": "c4-svt-la-respiration-q0001",
                        "item_type": "quiz",
                        "content_hash": "abcdef12",
                        "build_sha": "12345678",
                        "reason": "coquille",
                        "note": "Petite faute d'accord.",
                        "status": "open",
                        "flagged_at": "2026-11-20T09:50:00Z",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    res = runner.invoke(app, ["validate", "--feedback", str(fb), "--json"])
    assert res.exit_code == 0
    assert json.loads(res.stdout)["item_count"] == 1

    res_txt = runner.invoke(app, ["validate", "--feedback", str(fb)])
    assert res_txt.exit_code == 0
    assert "osarai-feedback-v1" in res_txt.stdout

    missing = runner.invoke(
        app, ["validate", "--feedback", str(tmp_path / "absent.json"), "--json"]
    )
    assert missing.exit_code == 2
    assert json.loads(missing.stdout)["ok"] is False

    missing_txt = runner.invoke(app, ["validate", "--feedback", str(tmp_path / "absent.json")])
    assert missing_txt.exit_code == 2

    bad_assign = runner.invoke(app, ["assign-ids", "--theme", str(tmp_path / "no-theme")])
    assert bad_assign.exit_code == 2


@respx.mock
def test_cli_jalon2_subcommands(sample_repo: Path, sample_tabular_pdf: Path) -> None:
    theme_dir = sample_repo / "content" / "cycle-4" / "svt" / "la-respiration"

    # 1) preview-occlusions
    prev_res = runner.invoke(
        app,
        [
            "preview-occlusions",
            "--repo-root",
            str(sample_repo),
            "--theme",
            str(theme_dir),
            "--json",
        ],
    )
    assert prev_res.exit_code == 0
    assert json.loads(prev_res.stdout)["count"] == 2

    # 2) sync-bo --discover-url et erreurs d'options
    bad_bo = runner.invoke(app, ["sync-bo", "--repo-root", str(sample_repo)])
    assert bad_bo.exit_code == 2

    respx.get("https://eduscol.education.gouv.fr/4362/enseigner-au-cycle-4").mock(
        return_value=httpx.Response(
            200,
            text='<a href="/doc/prog.pdf">Programme</a>',
        )
    )
    bo_disc = runner.invoke(
        app,
        [
            "sync-bo",
            "--repo-root",
            str(sample_repo),
            "--discover-url",
            "https://eduscol.education.gouv.fr/4362/enseigner-au-cycle-4",
            "--json",
        ],
    )
    assert bo_disc.exit_code == 0
    assert json.loads(bo_disc.stdout)["count"] == 1

    pdf_bytes = sample_tabular_pdf.read_bytes()
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "sources" / "bo_manifest.yaml",
        lambda d: d["subjects"][0]["documents"][0].__setitem__("sha256", None),
    )
    respx.get("https://eduscol.education.gouv.fr/document/12345/download").mock(
        return_value=httpx.Response(200, content=pdf_bytes)
    )
    bo_sync = runner.invoke(
        app,
        [
            "sync-bo",
            "--repo-root",
            str(sample_repo),
            "--cycle",
            "cycle-4",
            "--subject",
            "svt",
            "--json",
        ],
    )
    assert bo_sync.exit_code == 0
    assert len(json.loads(bo_sync.stdout)["documents"]) == 1

    # 3) fetch-grounding --search et --url
    respx.get("https://fr.vikidia.org/w/api.php").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": {
                    "search": [{"title": "Respiration", "snippet": "Texte", "wordcount": 120}],
                    "rightsinfo": {
                        "url": "https://creativecommons.org/licenses/by-sa/3.0/deed.fr",
                        "text": "CC BY-SA 3.0",
                    },
                    "pages": {
                        "1": {
                            "pageid": 1,
                            "title": "Respiration",
                            "extract": "Contenu libre Vikidia.",
                            "revisions": [{"revid": 123, "timestamp": "2026-11-01T00:00:00Z"}],
                        }
                    },
                }
            },
        )
    )
    fg_search = runner.invoke(
        app,
        [
            "fetch-grounding",
            "--repo-root",
            str(sample_repo),
            "--search",
            "respiration",
            "--domain",
            "fr.vikidia.org",
            "--json",
        ],
    )
    assert fg_search.exit_code == 0
    assert json.loads(fg_search.stdout)["count"] == 1

    fg_url = runner.invoke(
        app,
        [
            "fetch-grounding",
            "--repo-root",
            str(sample_repo),
            "--url",
            "https://fr.vikidia.org/wiki/Respiration",
            "--json",
        ],
    )
    assert fg_url.exit_code == 0
    assert json.loads(fg_url.stdout)["credit"]["license_spdx"] == "CC-BY-SA-3.0"

    # 4) fetch-commons --search et --file
    img_buf = io.BytesIO()
    Image.new("RGB", (600, 400), color=(250, 250, 250)).save(img_buf, format="PNG")
    respx.get("https://commons.wikimedia.org/w/api.php").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": {
                    "pages": {
                        "7": {
                            "title": "File:Test_img.png",
                            "imageinfo": [
                                {
                                    "mime": "image/png",
                                    "width": 600,
                                    "height": 400,
                                    "url": "https://upload.wikimedia.org/test_img.png",
                                    "extmetadata": {
                                        "LicenseShortName": {"value": "CC0"},
                                        "Artist": {"value": "Auteur Libre"},
                                    },
                                }
                            ],
                        }
                    }
                }
            },
        )
    )
    respx.get("https://upload.wikimedia.org/test_img.png").mock(
        return_value=httpx.Response(200, content=img_buf.getvalue())
    )
    fc_search = runner.invoke(
        app,
        ["fetch-commons", "--repo-root", str(sample_repo), "--search", "poumon", "--json"],
    )
    assert fc_search.exit_code == 0
    assert json.loads(fc_search.stdout)["count"] == 1

    fc_import = runner.invoke(
        app,
        [
            "fetch-commons",
            "--repo-root",
            str(sample_repo),
            "--file",
            "File:Test_img.png",
            "--theme",
            str(theme_dir),
            "--asset-id",
            "schema-test",
            "--json",
        ],
    )
    assert fc_import.exit_code == 0
    assert json.loads(fc_import.stdout)["asset"]["hitl_verified"] is False

    # 5) probe-links (code 0 pour tri HITL même sur lien candidat mort) et check-urls
    respx.get("https://www.lumni.fr/video/la-respiration-humaine").mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>La respiration — Lumni</title></head></html>",
        )
    )
    respx.get("https://fr.vikidia.org/wiki/Appareil_respiratoire").mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>Appareil respiratoire — Vikidia</title></head></html>",
        )
    )
    respx.get("https://www.youtube.com/oembed").mock(
        return_value=httpx.Response(
            200,
            json={"title": "Vidéo Lumni", "author_url": "https://www.youtube.com/@Lumni"},
        )
    )
    respx.get("https://www.lumni.fr/video/introuvable").mock(return_value=httpx.Response(404))

    probe_res = runner.invoke(
        app,
        [
            "probe-links",
            "--repo-root",
            str(sample_repo),
            "--url",
            "https://www.lumni.fr/video/la-respiration-humaine",
            "--url",
            "https://www.lumni.fr/video/introuvable",
            "--json",
        ],
    )
    assert probe_res.exit_code == 0
    probe_data = json.loads(probe_res.stdout)
    assert probe_data["results"][0]["ok"] is True
    assert probe_data["results"][1]["ok"] is False

    chk_res = runner.invoke(
        app,
        ["check-urls", "--repo-root", str(sample_repo), "--json"],
    )
    assert chk_res.exit_code == 0
    assert json.loads(chk_res.stdout)["ok"] is True

    # Sorties humaines sans --json et erreurs d'options CLI
    chk_txt = runner.invoke(app, ["check-urls", "--repo-root", str(sample_repo)])
    assert chk_txt.exit_code == 0
    assert "Liens vérifiés" in chk_txt.stdout

    probe_err = runner.invoke(app, ["probe-links", "--repo-root", str(sample_repo), "--json"])
    assert probe_err.exit_code == 2

    fg_err = runner.invoke(app, ["fetch-grounding", "--repo-root", str(sample_repo), "--json"])
    assert fg_err.exit_code == 2

    fc_err = runner.invoke(
        app, ["fetch-commons", "--repo-root", str(sample_repo), "--file", "File:X.png", "--json"]
    )
    assert fc_err.exit_code == 2


def test_cli_build_site_text_and_json(sample_repo: Path, tmp_path: Path) -> None:
    out_dir = tmp_path / "dist_cli"
    res_json = runner.invoke(
        app,
        [
            "build-site",
            "--repo-root",
            str(sample_repo),
            "--output",
            str(out_dir),
            "--base-url",
            "/osarai",
            "--json",
        ],
    )
    assert res_json.exit_code == 0
    payload = json.loads(res_json.stdout)
    assert payload["ok"] is True
    assert payload["themes_count"] == 1
    assert (out_dir / "assets" / "vendor" / "katex" / "LICENSE").is_file()

    res_txt = runner.invoke(
        app,
        [
            "build-site",
            "--repo-root",
            str(sample_repo),
            "--output",
            str(tmp_path / "dist_txt"),
            "--base-url",
            "/",
        ],
    )
    assert res_txt.exit_code == 0
    assert "Portail statique compilé" in res_txt.stdout


def test_cli_audit_themes_text_json_and_errors(sample_repo: Path, tmp_path: Path) -> None:
    res_txt = runner.invoke(app, ["audit-themes", "--repo-root", str(sample_repo)])
    assert res_txt.exit_code == 0
    assert "À METTRE À JOUR" in res_txt.stdout
    assert "schema=v1/v2" in res_txt.stdout

    res_json = runner.invoke(
        app,
        ["audit-themes", "--repo-root", str(sample_repo), "--outdated-only", "--json"],
    )
    assert res_json.exit_code == 0
    payload = json.loads(res_json.stdout)
    assert payload["ok"] is True
    assert payload["latest_schema_version"] == 2
    assert payload["needs_update_count"] == 1
    assert payload["themes"][0]["needs_update"] is True

    missing_res = runner.invoke(
        app,
        ["audit-themes", "--repo-root", str(sample_repo), "--theme", str(tmp_path / "absent")],
    )
    assert missing_res.exit_code == 2


def test_cli_audit_coverage_emojis_paths_json_and_errors(sample_repo: Path) -> None:
    dump_yaml_roundtrip(
        sample_repo / "curriculum" / "cycle-4" / "svt.yaml",
        lambda d: d["themes"].append(
            {
                "theme_slug": "la-digestion",
                "title": "La digestion",
                "macro_theme_bo": "Le corps humain et la santé",
                "reperes_levels": ["5eme"],
                "attendus_bo": ["Expliquer la digestion."],
                "scope_exclusions": ["Biochimie avancée."],
            }
        ),
    )

    res_all = runner.invoke(
        app, ["audit-coverage", "--repo-root", str(sample_repo), "--grade", "5eme"]
    )
    assert res_all.exit_code == 0
    assert "📊 Couverture Osarai" in res_all.stdout
    assert "✅ [5eme] content/cycle-4/svt/la-respiration" in res_all.stdout
    assert "❌ [5eme] content/cycle-4/svt/la-digestion" in res_all.stdout
    assert "❌ curriculum/cycle-4/emc.yaml" in res_all.stdout

    res_mis = runner.invoke(
        app,
        [
            "audit-coverage",
            "--repo-root",
            str(sample_repo),
            "--grade",
            "5eme",
            "--missing-only",
        ],
    )
    assert res_mis.exit_code == 0
    assert "content/cycle-4/svt/la-respiration" not in res_mis.stdout
    assert "❌ [5eme] content/cycle-4/svt/la-digestion" in res_mis.stdout

    res_json = runner.invoke(
        app,
        ["audit-coverage", "--repo-root", str(sample_repo), "--subject", "svt", "--json"],
    )
    assert res_json.exit_code == 0
    payload = json.loads(res_json.stdout)
    assert payload["ok"] is True
    assert payload["curricula_expected"] == 2  # svt en cycle-3 et cycle-4

    err_res = runner.invoke(
        app,
        [
            "audit-coverage",
            "--repo-root",
            str(sample_repo),
            "--cycle",
            "cycle-3",
            "--grade",
            "5eme",
        ],
    )
    assert err_res.exit_code == 2


@respx.mock
def test_cli_audit_curriculum_text_json_probes_and_errors(sample_repo: Path) -> None:
    respx.get("https://fr.vikidia.org/w/api.php").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": {"search": [{"title": "Respiration", "wordcount": 500, "snippet": "O2"}]}
            },
        )
    )
    respx.get("https://fr.wikipedia.org/w/api.php").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": {"search": [{"title": "Respiration", "wordcount": 1200, "snippet": "O2"}]}
            },
        )
    )
    respx.get("https://commons.wikimedia.org/w/api.php").mock(
        return_value=httpx.Response(
            200,
            json={
                "query": {
                    "pages": {
                        "1": {
                            "title": "File:Alveoles.svg",
                            "imageinfo": [
                                {
                                    "url": "https://upload.wikimedia.org/Alveoles.svg",
                                    "descriptionurl": "https://commons.wikimedia.org/wiki/File:Alveoles.svg",
                                    "mime": "image/svg+xml",
                                    "width": 800,
                                    "height": 600,
                                    "extmetadata": {
                                        "LicenseShortName": {"value": "CC0"},
                                        "LicenseUrl": {
                                            "value": "https://creativecommons.org/publicdomain/zero/1.0/"
                                        },
                                        "Artist": {"value": "Auteur"},
                                        "ObjectName": {"value": "Schéma alvéoles"},
                                    },
                                }
                            ],
                        }
                    }
                }
            },
        )
    )

    res_txt = runner.invoke(
        app,
        [
            "audit-curriculum",
            "--repo-root",
            str(sample_repo),
            "--grade",
            "5eme",
            "--probe-resources",
        ],
    )
    assert res_txt.exit_code == 0
    assert "📚 Audit des programmes" in res_txt.stdout
    assert "🟢 [5eme] content/cycle-4/svt/la-respiration" in res_txt.stdout

    res_json = runner.invoke(
        app,
        ["audit-curriculum", "--repo-root", str(sample_repo), "--subject", "svt", "--json"],
    )
    assert res_json.exit_code == 0
    payload = json.loads(res_json.stdout)
    assert payload["ok"] is True
    assert payload["curricula_audited"] == 1
    assert payload["subjects"][0]["subject"] == "svt"

    bad_res = runner.invoke(
        app,
        [
            "audit-curriculum",
            "--repo-root",
            str(sample_repo),
            "--cycle",
            "cycle-3",
            "--grade",
            "5eme",
        ],
    )
    assert bad_res.exit_code == 2
