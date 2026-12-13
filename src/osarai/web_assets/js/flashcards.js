// Îlot de révision des cartes mémoire (`basic`, `cloze` dépliées, masques et flèches SVG)

import { isItemQuarantined } from "./feedback.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const GRADE_ORDER = { "6eme": 0, "5eme": 1, "4eme": 2, "3eme": 3, "cycle-4": 3, all: 3 };
const GRADE_LABELS = {
  "6eme": "6ème",
  "5eme": "5ème",
  "4eme": "4ème",
  "3eme": "3ème",
  "cycle-4": "3ème (Cycle 4)",
  all: "3ème (Collège)",
};

function createSvgEl(tagName, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tagName);
  for (const [key, val] of Object.entries(attrs)) {
    el.setAttribute(key, String(val));
  }
  return el;
}

function appendPointerLayer(container, asset, pointers, isRevealed) {
  const width = Math.max(1, Number(asset.width) || 1000);
  const height = Math.max(1, Number(asset.height) || 1000);
  const svg = createSvgEl("svg", {
    class: "occlusion-svg-layer",
    viewBox: `0 0 ${width} ${height}`,
    "aria-hidden": "true",
    focusable: "false",
  });

  const ref = Math.min(width, height);
  const badgeR = Math.max(13, Math.round(ref * 0.03));
  const shaftW = Math.max(3, ref * 0.006);
  const headLen = Math.max(11, ref * 0.022);
  const headHalfW = Math.max(6.5, ref * 0.013);
  const strokeW = Math.max(1.6, ref * 0.0035);
  const haloR = Math.max(2.5, ref * 0.0045);

  const fillColor = isRevealed ? "#15803d" : "#b45309";
  const outlineColor = isRevealed ? "#14532d" : "#7c2d12";

  for (const box of pointers) {
    const tipX = (Number(box.x) / 100) * width;
    const tipY = (Number(box.y) / 100) * height;
    const origX = (Number(box.from_x) / 100) * width;
    const origY = (Number(box.from_y) / 100) * height;

    const dx = tipX - origX;
    const dy = tipY - origY;
    const len = Math.max(1, Math.hypot(dx, dy));
    const ux = dx / len;
    const uy = dy / len;
    const px = -uy;
    const py = ux;

    const shaftEndX = tipX - ux * (headLen * 0.65);
    const shaftEndY = tipY - uy * (headLen * 0.65);
    const baseX = tipX - ux * headLen;
    const baseY = tipY - uy * headLen;
    const triPoints =
      `${tipX.toFixed(1)},${tipY.toFixed(1)} ` +
      `${(baseX + px * headHalfW).toFixed(1)},${(baseY + py * headHalfW).toFixed(1)} ` +
      `${(baseX - px * headHalfW).toFixed(1)},${(baseY - py * headHalfW).toFixed(1)}`;

    const group = createSvgEl("g", {
      class: isRevealed ? "occlusion-pointer is-revealed" : "occlusion-pointer",
      "data-tip-x": String(box.x),
      "data-tip-y": String(box.y),
    });

    // 1. Halo blanc 100 % uniforme à angles arrondis (contraste WCAG >= 3:1 sur tout fond)
    group.appendChild(
      createSvgEl("line", {
        x1: origX.toFixed(1),
        y1: origY.toFixed(1),
        x2: shaftEndX.toFixed(1),
        y2: shaftEndY.toFixed(1),
        stroke: "#ffffff",
        "stroke-width": (shaftW + 2 * haloR).toFixed(1),
        "stroke-linecap": "round",
      })
    );
    group.appendChild(
      createSvgEl("polygon", {
        points: triPoints,
        fill: "#ffffff",
        stroke: "#ffffff",
        "stroke-width": (strokeW + 2 * haloR).toFixed(1),
        "stroke-linejoin": "round",
      })
    );
    group.appendChild(
      createSvgEl("circle", {
        cx: origX.toFixed(1),
        cy: origY.toFixed(1),
        r: (badgeR + strokeW * 0.5 + haloR).toFixed(1),
        fill: "#ffffff",
      })
    );

    // 2. Flèche colorée (`?` ambre avant réponse, `✓` émeraude après révélation)
    group.appendChild(
      createSvgEl("line", {
        x1: origX.toFixed(1),
        y1: origY.toFixed(1),
        x2: shaftEndX.toFixed(1),
        y2: shaftEndY.toFixed(1),
        stroke: fillColor,
        "stroke-width": shaftW.toFixed(1),
        "stroke-linecap": "round",
      })
    );
    group.appendChild(
      createSvgEl("polygon", {
        points: triPoints,
        fill: fillColor,
        stroke: outlineColor,
        "stroke-width": strokeW.toFixed(1),
        "stroke-linejoin": "round",
      })
    );
    group.appendChild(
      createSvgEl("circle", {
        cx: origX.toFixed(1),
        cy: origY.toFixed(1),
        r: badgeR.toFixed(1),
        fill: fillColor,
        stroke: outlineColor,
        "stroke-width": strokeW.toFixed(1),
      })
    );

    const badgeLabel = isRevealed ? "✓" : String(box.badge || "?");
    const textEl = createSvgEl("text", {
      x: origX.toFixed(1),
      y: origY.toFixed(1),
      fill: "#ffffff",
      "text-anchor": "middle",
      "dominant-baseline": "central",
      "font-family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
      "font-weight": "800",
      "font-size": String(Math.round(badgeR * 1.15)),
    });
    textEl.textContent = badgeLabel;
    group.appendChild(textEl);

    svg.appendChild(group);
  }

  container.appendChild(svg);
}

export function buildAssetFigure(asset, role, occlusions, isRevealed) {
  const figure = document.createElement("figure");
  figure.className = "study-figure";

  const stage = document.createElement("div");
  stage.className = "asset-stage";

  const container = document.createElement("div");
  container.className = "asset-container" + (isRevealed ? " is-revealed" : "");
  container.style.setProperty("--asset-w", String(asset.width));
  container.style.setProperty("--asset-h", String(asset.height));

  const img = document.createElement("img");
  img.src = `assets/${asset.filename}`;
  img.width = Number(asset.width);
  img.height = Number(asset.height);
  img.alt =
    role === "front_occluded" && !isRevealed
      ? "Illustration pédagogique à identifier"
      : String(asset.title || "Illustration pédagogique");
  container.appendChild(img);

  if (role === "front_occluded" && Array.isArray(occlusions)) {
    const pointers = [];
    for (const box of occlusions) {
      if (box.role === "pointer") {
        pointers.push(box);
        continue;
      }
      const boxEl = document.createElement("div");
      const boxRole = box.role === "target" ? "target" : "mask";
      boxEl.className = `occlusion-box occlusion-box--${boxRole}`;
      boxEl.style.left = `${box.x}%`;
      boxEl.style.top = `${box.y}%`;
      boxEl.style.width = `${box.w}%`;
      boxEl.style.height = `${box.h}%`;
      if (box.badge) {
        const span = document.createElement("span");
        span.textContent = String(box.badge);
        boxEl.appendChild(span);
      }
      container.appendChild(boxEl);
    }
    if (pointers.length > 0) {
      appendPointerLayer(container, asset, pointers, isRevealed);
    }
  }

  const zoomBtn = document.createElement("button");
  zoomBtn.type = "button";
  zoomBtn.className = "btn-zoom-asset";
  zoomBtn.textContent = "Agrandir le schéma";
  zoomBtn.setAttribute("aria-label", "Agrandir le schéma en plein écran");

  stage.append(container, zoomBtn);
  figure.appendChild(stage);

  const details = document.createElement("details");
  details.className = "tasl-details";
  if (isRevealed || role !== "front_occluded") {
    details.open = true;
  }

  const summary = document.createElement("summary");
  summary.textContent = "Crédit de l'illustration (TASL)";

  const creditP = document.createElement("p");
  const titleStrong = document.createElement("strong");
  titleStrong.textContent = String(asset.title || asset.commons_title || "Illustration");

  const authorText = document.createTextNode(` — Auteur : ${asset.author || "Wikimedia"} · `);

  const srcLink = document.createElement("a");
  srcLink.href = String(asset.source_url || "#");
  srcLink.target = "_blank";
  srcLink.rel = "noopener noreferrer";
  srcLink.textContent = "Source Wikimedia";

  const sepText = document.createTextNode(" · Licence ");

  const licLink = document.createElement("a");
  licLink.href = String(asset.license_url || "#");
  licLink.target = "_blank";
  licLink.rel = "noopener noreferrer";
  licLink.textContent = String(asset.license_spdx || "");

  const modText = document.createTextNode(` (${asset.modifications_note || ""})`);

  creditP.append(titleStrong, authorText, srcLink, sepText, licLink, modText);
  details.append(summary, creditP);
  figure.appendChild(details);

  return { figure, container, details, img };
}

export function scrollStudyTop(targetEl) {
  if (!targetEl || typeof targetEl.getBoundingClientRect !== "function") return;
  const rect = targetEl.getBoundingClientRect();
  const rootStyle = window.getComputedStyle(document.documentElement);
  const headerOffset = Number.parseFloat(rootStyle.getPropertyValue("--header-offset")) || 88;
  const outAbove = rect.top < headerOffset - 4;
  const outBelow = rect.top > window.innerHeight * 0.65;
  if (!outAbove && !outBelow) return;

  const reducedMotion =
    Boolean(window.matchMedia) && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  targetEl.scrollIntoView({
    block: "start",
    behavior: reducedMotion ? "auto" : "smooth",
  });
}

export function hasOpenOverlay() {
  if (document.querySelector("dialog[open]")) return true;
  const toolsPopover = document.getElementById("header-tools-popover");
  if (!toolsPopover) return false;
  if (toolsPopover.classList.contains(":popover-open")) return true;
  try {
    return toolsPopover.matches(":popover-open");
  } catch {
    return false;
  }
}

export function shuffleCopy(items) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export function initFlashcards({
  themeData,
  getGrade,
  readThemeProgress,
  writeThemeProgress,
  renderMath,
  openFlagModal,
  requestPersist,
}) {
  const panel = document.getElementById("panel-flashcards");
  const stage = document.getElementById("flashcards-stage");
  if (!stage || !themeData || !Array.isArray(themeData.flashcards)) return;

  const filterButtons = Array.from(document.querySelectorAll("[data-card-filter]"));
  const shuffleBtn = document.getElementById("btn-shuffle-cards");
  const reviewCountEl = document.getElementById("review-only-count");
  const allLevelsWrap = document.getElementById("cards-all-levels-wrap");
  const allLevelsToggle = document.getElementById("cards-all-levels-toggle");
  const gradeBanner = document.getElementById("cards-grade-banner");

  let activeFilter = "all";
  let includeAllLevels = true;
  if (allLevelsToggle) {
    allLevelsToggle.checked = true;
  }
  let isShuffled = false;
  let shuffledRank = null;
  let currentIndex = 0;
  let isRevealed = false;
  let pendingSpaceReveal = false;

  function rebuildShuffleOrder() {
    const shuffledIds = shuffleCopy(themeData.flashcards.map((c) => c.item_id));
    shuffledRank = new Map(shuffledIds.map((id, idx) => [id, idx]));
  }

  function getDeck() {
    const grade = getGrade();
    const maxOrder = GRADE_ORDER[grade] ?? 1;
    const progress = readThemeProgress();
    const cardStates = progress.cards || {};

    const nonQuarantined = themeData.flashcards.filter(
      (c) => !isItemQuarantined(c.item_id, c.content_hash)
    );

    const higherCount = nonQuarantined.filter(
      (c) => (GRADE_ORDER[c.reperes_level] ?? 1) > maxOrder
    ).length;

    if (allLevelsWrap) {
      allLevelsWrap.hidden = higherCount === 0;
    }
    if (gradeBanner) {
      if (higherCount > 0 && !includeAllLevels) {
        gradeBanner.hidden = false;
        gradeBanner.textContent =
          `Pile filtrée cumulativement jusqu'à la classe de ${GRADE_LABELS[grade] || grade} ` +
          `(${higherCount} carte(s) de niveau supérieur masquée(s)).`;
      } else {
        gradeBanner.hidden = true;
      }
    }

    const gradeFiltered = includeAllLevels
      ? nonQuarantined
      : nonQuarantined.filter((c) => (GRADE_ORDER[c.reperes_level] ?? 1) <= maxOrder);

    const reviewTotal = gradeFiltered.filter(
      (c) => cardStates[c.item_id] && cardStates[c.item_id].state === "a_revoir"
    ).length;
    if (reviewCountEl) {
      reviewCountEl.textContent = `(${reviewTotal})`;
    }

    let filtered = gradeFiltered;
    if (activeFilter === "essentiel") {
      filtered = gradeFiltered.filter((c) => c.priority === "essentiel");
    } else if (activeFilter === "a_revoir") {
      filtered = gradeFiltered.filter(
        (c) => cardStates[c.item_id] && cardStates[c.item_id].state === "a_revoir"
      );
    }

    if (isShuffled && shuffledRank) {
      return [...filtered].sort(
        (a, b) => (shuffledRank.get(a.item_id) ?? 0) - (shuffledRank.get(b.item_id) ?? 0)
      );
    }
    return filtered;
  }

  function markCardState(itemId, state) {
    const progress = readThemeProgress();
    if (!progress.cards || typeof progress.cards !== "object") {
      progress.cards = {};
    }
    progress.cards[itemId] = {
      state,
      updated_at: new Date().toISOString(),
    };
    writeThemeProgress(progress);
    if (typeof requestPersist === "function") {
      requestPersist();
    }
  }

  function render(shouldScrollTop = false) {
    const deck = getDeck();
    stage.replaceChildren();

    if (deck.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent =
        activeFilter === "a_revoir"
          ? "Aucune carte marquée « À revoir » dans cette sélection."
          : "Aucune carte mémoire active pour ce filtre ou ce niveau.";
      stage.appendChild(empty);
      if (shouldScrollTop) {
        scrollStudyTop(empty);
      }
      return;
    }

    if (currentIndex >= deck.length) {
      currentIndex = 0;
    }
    const card = deck[currentIndex];
    const progress = readThemeProgress();
    const savedState = progress.cards?.[card.item_id]?.state || null;

    const box = document.createElement("div");
    box.className = "flashcard-box";

    const metaBar = document.createElement("div");
    metaBar.className = "study-meta-bar";

    const posSpan = document.createElement("span");
    posSpan.textContent =
      `Carte ${currentIndex + 1} / ${deck.length} · ` +
      `${GRADE_LABELS[card.reperes_level] || card.reperes_level} · ` +
      (card.priority === "essentiel" ? "Essentiel" : "Approfondissement");

    const statusSpan = document.createElement("span");
    statusSpan.textContent =
      savedState === "a_revoir"
        ? "Statut : À revoir"
        : savedState === "connu"
          ? "Statut : Connu"
          : "Non évaluée";

    metaBar.append(posSpan, statusSpan);
    box.appendChild(metaBar);

    const asset = card.asset_id ? themeData.assets?.[card.asset_id] : null;
    if (asset && card.asset_role === "front_occluded") {
      const { figure } = buildAssetFigure(asset, "front_occluded", card.occlusions, isRevealed);
      box.appendChild(figure);
    }

    const promptDiv = document.createElement("div");
    promptDiv.className = "card-prompt";
    // Contenu pré-rendu au build par markdown-it-py (html=False) et validé hors-ligne
    promptDiv.innerHTML = isRevealed && card.type === "cloze" ? card.back_html : card.front_html;
    box.appendChild(promptDiv);

    if (isRevealed) {
      const answerPanel = document.createElement("div");
      answerPanel.className = "card-answer-panel";

      if (card.type === "basic") {
        const ansBody = document.createElement("div");
        ansBody.className = "card-answer-body";
        ansBody.innerHTML = card.back_html;
        answerPanel.appendChild(ansBody);
      }

      if (asset && card.asset_role === "back_reference") {
        const { figure } = buildAssetFigure(asset, "back_reference", [], true);
        answerPanel.appendChild(figure);
      }

      if (card.explanation_html) {
        const expDiv = document.createElement("div");
        expDiv.className = "card-explanation";
        expDiv.innerHTML = card.explanation_html;
        answerPanel.appendChild(expDiv);
      }

      box.appendChild(answerPanel);
    }

    // Zone 1 : Barre d'auto-évaluation (centrée avant réponse, 2 colonnes gauche/droite après)
    const evalBar = document.createElement("div");
    evalBar.className = isRevealed
      ? "card-eval-bar card-eval-bar--split"
      : "card-eval-bar card-eval-bar--single";

    if (!isRevealed) {
      const revealBtn = document.createElement("button");
      revealBtn.type = "button";
      revealBtn.className = "btn btn-primary";
      revealBtn.textContent = "Voir la réponse";
      revealBtn.addEventListener("click", () => {
        isRevealed = true;
        render(false);
      });
      evalBar.appendChild(revealBtn);
    } else {
      const reviewBtn = document.createElement("button");
      reviewBtn.type = "button";
      reviewBtn.className = "btn btn-amber btn-eval";
      reviewBtn.textContent = "À revoir";
      reviewBtn.addEventListener("click", () => {
        markCardState(card.item_id, "a_revoir");
        isRevealed = false;
        const nextDeck = getDeck();
        currentIndex = nextDeck.length ? (currentIndex + 1) % nextDeck.length : 0;
        render(true);
      });

      const knownBtn = document.createElement("button");
      knownBtn.type = "button";
      knownBtn.className = "btn btn-success btn-eval";
      knownBtn.textContent = "Je connais";
      knownBtn.addEventListener("click", () => {
        markCardState(card.item_id, "connu");
        isRevealed = false;
        const nextDeck = getDeck();
        currentIndex = nextDeck.length ? (currentIndex + 1) % nextDeck.length : 0;
        render(true);
      });

      evalBar.append(reviewBtn, knownBtn);
    }

    // Zone 2 : Barre de navigation alignée gauche / droite (séparée de l'évaluation)
    const navBar = document.createElement("div");
    navBar.className = "card-nav-bar";

    const prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "btn btn-subtle";
    prevBtn.textContent = "← Précédente";
    prevBtn.disabled = deck.length <= 1;
    prevBtn.addEventListener("click", () => {
      isRevealed = false;
      currentIndex = (currentIndex - 1 + deck.length) % deck.length;
      render(true);
    });

    const nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "btn btn-subtle";
    nextBtn.textContent = "Suivante →";
    nextBtn.disabled = deck.length <= 1;
    nextBtn.addEventListener("click", () => {
      isRevealed = false;
      currentIndex = (currentIndex + 1) % deck.length;
      render(true);
    });

    navBar.append(prevBtn, nextBtn);

    // Zone 3 : Signalement d'erreur isolé en retrait en bas
    const flagRow = document.createElement("div");
    flagRow.className = "study-flag-row";

    const flagBtn = document.createElement("button");
    flagBtn.type = "button";
    flagBtn.className = "btn btn-flag-subtle";
    flagBtn.textContent = "⚑ Signaler une erreur";
    flagBtn.addEventListener("click", () => {
      openFlagModal({
        cycle: themeData.cycle,
        subject: themeData.subject,
        theme_slug: themeData.theme_slug,
        item_id: card.item_id,
        item_type: "flashcard",
        content_hash: card.content_hash,
        build_sha: themeData.build_sha,
      });
    });

    flagRow.appendChild(flagBtn);
    box.append(evalBar, navBar, flagRow);

    stage.appendChild(box);
    renderMath(box);
    if (shouldScrollTop) {
      scrollStudyTop(box);
    }
  }

  for (const btn of filterButtons) {
    btn.addEventListener("click", () => {
      activeFilter = btn.dataset.cardFilter || "all";
      for (const b of filterButtons) {
        const selected = b === btn;
        b.setAttribute("aria-pressed", selected ? "true" : "false");
      }
      currentIndex = 0;
      isRevealed = false;
      render(false);
    });
  }

  if (shuffleBtn) {
    shuffleBtn.addEventListener("click", () => {
      isShuffled = !isShuffled;
      shuffleBtn.setAttribute("aria-pressed", isShuffled ? "true" : "false");
      if (isShuffled) {
        rebuildShuffleOrder();
      }
      currentIndex = 0;
      isRevealed = false;
      render(false);
    });
  }

  if (allLevelsToggle) {
    allLevelsToggle.addEventListener("change", () => {
      includeAllLevels = Boolean(allLevelsToggle.checked);
      currentIndex = 0;
      isRevealed = false;
      render(false);
    });
  }

  function canHandleStudyKey(event) {
    if (!panel || panel.hasAttribute("hidden")) return false;
    if (event.defaultPrevented || event.isComposing) return false;
    if (event.ctrlKey || event.altKey || event.metaKey) return false;
    if (hasOpenOverlay()) return false;
    const tgt = event.target instanceof Element ? event.target : null;
    if (tgt && tgt.closest('input, textarea, select, [contenteditable], [role="tablist"]')) {
      return false;
    }
    return true;
  }

  document.addEventListener("keydown", (event) => {
    if (!canHandleStudyKey(event)) return;
    const deck = getDeck();
    if (deck.length === 0) return;

    const tgt = event.target instanceof Element ? event.target : null;
    const onNativeInteractive = Boolean(tgt && tgt.closest("button, a[href], summary"));

    if (event.key === " " && !onNativeInteractive && !isRevealed) {
      event.preventDefault();
      if (!event.repeat) {
        pendingSpaceReveal = true;
      }
      return;
    }

    if (event.repeat) return;

    if (event.key === "Enter" && !onNativeInteractive && !isRevealed) {
      event.preventDefault();
      isRevealed = true;
      render(false);
      return;
    }

    if ((event.key === "1" || event.key === "2") && isRevealed) {
      event.preventDefault();
      const currentCard = deck[Math.min(currentIndex, deck.length - 1)];
      markCardState(currentCard.item_id, event.key === "1" ? "a_revoir" : "connu");
      isRevealed = false;
      const nextDeck = getDeck();
      currentIndex = nextDeck.length ? (currentIndex + 1) % nextDeck.length : 0;
      render(true);
      return;
    }

    if (event.key === "ArrowLeft" && deck.length > 1) {
      event.preventDefault();
      isRevealed = false;
      currentIndex = (currentIndex - 1 + deck.length) % deck.length;
      render(true);
    } else if (event.key === "ArrowRight" && deck.length > 1) {
      event.preventDefault();
      isRevealed = false;
      currentIndex = (currentIndex + 1) % deck.length;
      render(true);
    }
  });

  document.addEventListener("keyup", (event) => {
    if (event.key !== " " || !pendingSpaceReveal) return;
    pendingSpaceReveal = false;
    if (!canHandleStudyKey(event) || isRevealed) return;
    event.preventDefault();
    isRevealed = true;
    render(false);
  });

  window.addEventListener("osarai:grade-changed", () => {
    currentIndex = 0;
    isRevealed = false;
    render(false);
  });

  window.addEventListener("osarai:flags-changed", () => {
    isRevealed = false;
    render(false);
  });

  render(false);
}
