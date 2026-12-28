// Îlot de révision des cartes mémoire (`basic`, `cloze` dépliées, masques/flèches SVG et FSRS-5)

import { isItemQuarantined } from "./feedback.js";
import {
  MASTERY_LABELS,
  RATING_LABELS,
  formatIntervalFr,
  getMasteryBucket,
  isCardDueNowOrLearnAhead,
  isCardNew,
  previewIntervals,
  reviewCard,
} from "./srs.js";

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
const VALID_FILTERS = new Set(["due", "all", "essentiel"]);
const NEW_BATCH_SIZE = 10;
const MS_PER_DAY = 24 * 60 * 60 * 1000;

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

function nextUniformRandom() {
  if (typeof window !== "undefined" && window.crypto && typeof window.crypto.getRandomValues === "function") {
    const buf = new Uint32Array(1);
    window.crypto.getRandomValues(buf);
    return buf[0] / 0x100000000;
  }
  return Math.random();
}

export function shuffleCopy(items) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(nextUniformRandom() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export function buildConceptRankMap(concepts) {
  const map = new Map();
  if (Array.isArray(concepts)) {
    concepts.forEach((c, idx) => {
      if (c && typeof c.concept_id === "string") {
        map.set(c.concept_id, idx);
      }
    });
  }
  return map;
}

export function sortByConceptOrder(items, conceptRankMap) {
  return items
    .map((item, origIdx) => ({ item, origIdx }))
    .sort((a, b) => {
      const ra = conceptRankMap.has(a.item.concept_id)
        ? conceptRankMap.get(a.item.concept_id)
        : Number.MAX_SAFE_INTEGER;
      const rb = conceptRankMap.has(b.item.concept_id)
        ? conceptRankMap.get(b.item.concept_id)
        : Number.MAX_SAFE_INTEGER;
      if (ra !== rb) return ra - rb;
      return a.origIdx - b.origIdx;
    })
    .map((entry) => entry.item);
}

function formatDueMeta(cardState, nowMs) {
  if (!cardState || isCardNew(cardState)) return "";
  if (isCardDueNowOrLearnAhead(cardState, nowMs)) return " · À réviser";
  if (!cardState.due) return "";
  const diffDays = (Date.parse(cardState.due) - nowMs) / MS_PER_DAY;
  if (!Number.isFinite(diffDays) || diffDays <= 0) return " · À réviser";
  return ` · Prochaine : ${formatIntervalFr(diffDays)}`;
}

export function initFlashcards({
  themeData,
  themeKey,
  baseUrl = "",
  getGrade,
  readThemeProgress,
  writeThemeProgress,
  setThemeSrsPaused,
  recordActivity,
  renderMath,
  openFlagModal,
  requestPersist,
}) {
  const panel = document.getElementById("panel-flashcards");
  const stage = document.getElementById("flashcards-stage");
  if (!stage || !themeData || !Array.isArray(themeData.flashcards)) return;

  const filterButtons = Array.from(document.querySelectorAll("[data-card-filter]"));
  const orderGroup = document.getElementById("cards-order-group");
  const orderButtons = Array.from(document.querySelectorAll("[data-card-order]"));
  const dueCountEl = document.getElementById("due-only-count");
  const allLevelsWrap = document.getElementById("cards-all-levels-wrap");
  const allLevelsToggle = document.getElementById("cards-all-levels-toggle");
  const modeBanner = document.getElementById("cards-mode-banner");
  const gradeBanner = document.getElementById("cards-grade-banner");

  const conceptRankMap = buildConceptRankMap(themeData.concepts);
  const urlFilter = new URLSearchParams(window.location.search).get("filter");
  let activeFilter = VALID_FILTERS.has(urlFilter) ? urlFilter : "due";
  let freeOrder = "concept"; // "concept" | "random"
  let includeAllLevels = true;
  if (allLevelsToggle) {
    allLevelsToggle.checked = true;
  }
  let shuffledRank = null;
  let currentIndex = 0;
  let isRevealed = false;
  let pendingSpaceReveal = false;
  let hadDueInSession = false;
  let batchCompleted = false;
  let sessionNewIds = [];
  let lastRatedNote = "";

  function syncToolbarUI() {
    for (const b of filterButtons) {
      const selected = (b.dataset.cardFilter || "due") === activeFilter;
      b.setAttribute("aria-pressed", selected ? "true" : "false");
    }
    if (orderGroup) {
      orderGroup.hidden = activeFilter === "due";
    }
    for (const b of orderButtons) {
      const selected = (b.dataset.cardOrder || "concept") === freeOrder;
      b.setAttribute("aria-pressed", selected ? "true" : "false");
    }
  }

  function rebuildShuffleOrder() {
    const shuffledIds = shuffleCopy(themeData.flashcards.map((c) => c.item_id));
    shuffledRank = new Map(shuffledIds.map((id, idx) => [id, idx]));
  }

  function getDeckContext(nowMs = Date.now()) {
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

    // Cartes dues + rattrapage learn-ahead (triées par échéance croissante : les +10 min passent en fin de pile)
    const dueList = gradeFiltered
      .filter((c) => isCardDueNowOrLearnAhead(cardStates[c.item_id], nowMs))
      .sort((a, b) => {
        const sa = cardStates[a.item_id];
        const sb = cardStates[b.item_id];
        const dueA = Date.parse(sa?.due || "") || 0;
        const dueB = Date.parse(sb?.due || "") || 0;
        if (dueA !== dueB) return dueA - dueB;
        const aRelearn = sa?.state === "relearning" ? 0 : 1;
        const bRelearn = sb?.state === "relearning" ? 0 : 1;
        return aRelearn - bRelearn;
      });

    const newList = gradeFiltered.filter((c) => isCardNew(cardStates[c.item_id]));

    if (dueCountEl) {
      dueCountEl.textContent = `(${dueList.length})`;
    }

    let filtered = gradeFiltered;
    let srsSubmode = "free";

    if (activeFilter === "due") {
      const byId = new Map(gradeFiltered.map((c) => [c.item_id, c]));
      const activeNewBatch = sessionNewIds
        .map((id) => byId.get(id))
        .filter((c) => c && isCardNew(cardStates[c.item_id]));
      const immediatelyDue = dueList.filter(
        (c) => (Date.parse(cardStates[c.item_id]?.due || "") || 0) <= nowMs
      );
      const learnAheadDue = dueList.filter(
        (c) => (Date.parse(cardStates[c.item_id]?.due || "") || 0) > nowMs
      );

      if (activeNewBatch.length > 0) {
        // Les cartes ratées (+10 min learn-ahead) reviennent en fin de série, après les nouvelles du lot
        filtered = [...immediatelyDue, ...activeNewBatch, ...learnAheadDue];
        srsSubmode = immediatelyDue.length > 0 ? "due" : "new-batch";
      } else if (dueList.length > 0) {
        hadDueInSession = true;
        filtered = [...immediatelyDue, ...learnAheadDue];
        srsSubmode = "due";
      } else if (!hadDueInSession && !batchCompleted && newList.length > 0) {
        const initialBatch = shuffleCopy(newList).slice(0, NEW_BATCH_SIZE);
        sessionNewIds = initialBatch.map((c) => c.item_id);
        filtered = initialBatch;
        srsSubmode = "new-batch";
      } else {
        filtered = [];
        srsSubmode = "caught-up";
      }
    } else {
      if (activeFilter === "essentiel") {
        filtered = gradeFiltered.filter((c) => c.priority === "essentiel");
      }
      if (freeOrder === "random") {
        if (!shuffledRank) rebuildShuffleOrder();
        filtered = [...filtered].sort(
          (a, b) => (shuffledRank.get(a.item_id) ?? 0) - (shuffledRank.get(b.item_id) ?? 0)
        );
      } else {
        filtered = sortByConceptOrder(filtered, conceptRankMap);
      }
    }

    return {
      deck: filtered,
      cardStates,
      srsPaused: Boolean(progress.srs_paused),
      dueList,
      newList,
      srsSubmode,
    };
  }

  function applyRating(card, rating) {
    const nowMs = Date.now();
    const wasInNewBatch =
      activeFilter === "due" && sessionNewIds.includes(card.item_id);
    const progress = readThemeProgress();
    if (!progress.cards || typeof progress.cards !== "object") {
      progress.cards = {};
    }
    const prevState = progress.cards[card.item_id];
    const nextState = reviewCard(prevState, rating, nowMs);
    const intervalLabel = formatIntervalFr(nextState.interval_days);
    const { interval_days: _ignored, ...persistedState } = nextState;

    progress.cards[card.item_id] = persistedState;
    writeThemeProgress(progress);
    if (typeof recordActivity === "function") {
      recordActivity({ cardsDelta: 1, themeKey }, nowMs);
    }
    if (typeof requestPersist === "function") {
      requestPersist();
    }

    lastRatedNote = `Carte notée « ${RATING_LABELS[rating]} » — prochaine révision dans ${intervalLabel}.`;
    isRevealed = false;

    if (wasInNewBatch) {
      const remainingUnseenInBatch = sessionNewIds.filter(
        (id) => isCardNew(progress.cards[id])
      );
      if (remainingUnseenInBatch.length === 0) {
        sessionNewIds = [];
        batchCompleted = true;
      }
    }

    const { deck: nextDeck } = getDeckContext(nowMs);
    const stillPresent = nextDeck.some((c) => c.item_id === card.item_id);
    if (!nextDeck.length) {
      currentIndex = 0;
    } else if (activeFilter === "due") {
      // En mode SRS, la carte suivante due passe en tête (les rattrapages +10 min reculent en fin de pile)
      currentIndex = 0;
    } else if (stillPresent) {
      currentIndex = (currentIndex + 1) % nextDeck.length;
    } else {
      currentIndex = currentIndex % nextDeck.length;
    }
    render(true);
  }

  function render(shouldScrollTop = false) {
    const nowMs = Date.now();
    const { deck, cardStates, srsPaused, newList, srsSubmode } = getDeckContext(nowMs);
    stage.replaceChildren();

    if (srsPaused) {
      const pauseBar = document.createElement("div");
      pauseBar.className = "paused-theme-banner";
      const txt = document.createElement("span");
      txt.textContent =
        "Les rappels SRS de ce chapitre sont en pause (contrôle passé). Vous pouvez réviser librement ou réactiver les rappels.";
      pauseBar.appendChild(txt);
      if (typeof setThemeSrsPaused === "function") {
        const resumeBtn = document.createElement("button");
        resumeBtn.type = "button";
        resumeBtn.className = "btn btn-outline";
        resumeBtn.textContent = "Réactiver les rappels";
        resumeBtn.addEventListener("click", () => {
          setThemeSrsPaused(false);
          render(false);
        });
        pauseBar.appendChild(resumeBtn);
      }
      stage.appendChild(pauseBar);
    }

    if (modeBanner) {
      if (activeFilter === "due" && srsSubmode === "due") {
        modeBanner.hidden = false;
        modeBanner.textContent =
          "Mode Révision espacée (SRS) : priorité aux cartes dues et aux cartes à retravailler (les erreurs reviennent en fin de séance).";
      } else if (activeFilter === "due" && srsSubmode === "new-batch") {
        modeBanner.hidden = false;
        modeBanner.textContent =
          "Mode Révision espacée (SRS) : découverte d'une série courte de nouvelles cartes (10 max, ordre aléatoire).";
      } else if (activeFilter === "all" || activeFilter === "essentiel") {
        modeBanner.hidden = false;
        modeBanner.textContent =
          freeOrder === "random"
            ? "Mode Révision libre (veille de contrôle · ordre aléatoire) : réviser en avance ne raccourcit jamais votre planning long terme."
            : "Mode Révision libre (veille de contrôle · par notion) : réviser en avance ne raccourcit jamais votre planning long terme.";
      } else {
        modeBanner.hidden = true;
      }
    }

    if (deck.length === 0) {
      const emptyBox = document.createElement("div");
      emptyBox.className = "empty-state";

      const msg = document.createElement("p");
      if (activeFilter === "due") {
        msg.textContent =
          newList.length > 0
            ? `Bravo ! Toutes les cartes dues de ce chapitre sont à jour. Il reste ${newList.length} nouvelle(s) carte(s) à découvrir.`
            : "Bravo ! Toutes les cartes mémoire de ce chapitre sont à jour pour aujourd'hui.";
      } else {
        msg.textContent = "Aucune carte mémoire active pour ce filtre ou ce niveau.";
      }
      emptyBox.appendChild(msg);

      if (activeFilter === "due") {
        const actions = document.createElement("div");
        actions.className = "study-actions-group";

        if (newList.length > 0) {
          const discoverBtn = document.createElement("button");
          discoverBtn.type = "button";
          discoverBtn.className = "btn btn-primary";
          const batchCount = Math.min(NEW_BATCH_SIZE, newList.length);
          discoverBtn.textContent = `Découvrir ${batchCount} nouvelle(s) carte(s)`;
          discoverBtn.addEventListener("click", () => {
            batchCompleted = false;
            sessionNewIds = shuffleCopy(newList).slice(0, NEW_BATCH_SIZE).map((c) => c.item_id);
            currentIndex = 0;
            isRevealed = false;
            render(true);
          });
          actions.appendChild(discoverBtn);
        }

        const freeBtn = document.createElement("button");
        freeBtn.type = "button";
        freeBtn.className = "btn btn-outline";
        freeBtn.textContent = "Révision libre (toutes les cartes)";
        freeBtn.addEventListener("click", () => {
          activeFilter = "all";
          syncToolbarUI();
          currentIndex = 0;
          isRevealed = false;
          render(true);
        });
        actions.appendChild(freeBtn);

        const progLink = document.createElement("a");
        progLink.href = `${baseUrl}/progression/`;
        progLink.className = "btn btn-subtle";
        progLink.textContent = "Voir ma progression";
        actions.appendChild(progLink);

        emptyBox.appendChild(actions);
      }

      stage.appendChild(emptyBox);
      if (shouldScrollTop) {
        scrollStudyTop(emptyBox);
      }
      return;
    }

    if (currentIndex >= deck.length) {
      currentIndex = 0;
    }
    const card = deck[currentIndex];
    const savedCard = cardStates[card.item_id] || null;
    const bucket = getMasteryBucket(savedCard, nowMs);

    const box = document.createElement("div");
    box.className = "flashcard-box";

    if (lastRatedNote) {
      const srNotice = document.createElement("p");
      srNotice.className = "sr-only";
      srNotice.setAttribute("role", "status");
      srNotice.textContent = lastRatedNote;
      box.appendChild(srNotice);
      lastRatedNote = "";
    }

    const metaBar = document.createElement("div");
    metaBar.className = "study-meta-bar";

    const posSpan = document.createElement("span");
    posSpan.textContent =
      `Carte ${currentIndex + 1} / ${deck.length} · ` +
      `${GRADE_LABELS[card.reperes_level] || card.reperes_level} · ` +
      (card.priority === "essentiel" ? "Essentiel" : "Approfondissement");

    const statusSpan = document.createElement("span");
    statusSpan.className = `srs-status-pill srs-status-pill--${bucket}`;
    statusSpan.textContent = `${MASTERY_LABELS[bucket]}${formatDueMeta(savedCard, nowMs)}`;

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

    // Zone 1 : Révélation ou 4 boutons FSRS avec délai projeté
    const evalBar = document.createElement("div");
    evalBar.className = isRevealed
      ? "card-eval-bar card-eval-bar--srs"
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
      const previews = previewIntervals(savedCard, nowMs);
      const ratingsSpec = [
        { rating: 1, cls: "btn-srs-again", label: RATING_LABELS[1] },
        { rating: 2, cls: "btn-srs-hard", label: RATING_LABELS[2] },
        { rating: 3, cls: "btn-srs-good", label: RATING_LABELS[3] },
        { rating: 4, cls: "btn-srs-easy", label: RATING_LABELS[4] },
      ];
      for (const spec of ratingsSpec) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `btn btn-srs ${spec.cls}`;
        btn.dataset.srsRating = String(spec.rating);

        const titleSpan = document.createElement("span");
        titleSpan.className = "srs-btn-label";
        titleSpan.textContent = spec.label;

        const intervalSpan = document.createElement("span");
        intervalSpan.className = "srs-btn-interval";
        intervalSpan.textContent = previews[spec.rating].label;

        btn.append(titleSpan, intervalSpan);
        btn.addEventListener("click", () => applyRating(card, spec.rating));
        evalBar.appendChild(btn);
      }
    }

    // Zone 2 : Navigation gauche / droite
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
      const next = btn.dataset.cardFilter || "due";
      activeFilter = VALID_FILTERS.has(next) ? next : "due";
      if (activeFilter === "due") {
        batchCompleted = false;
        hadDueInSession = false;
      } else {
        sessionNewIds = [];
      }
      syncToolbarUI();
      currentIndex = 0;
      isRevealed = false;
      render(false);
    });
  }

  for (const btn of orderButtons) {
    btn.addEventListener("click", () => {
      const nextOrder = btn.dataset.cardOrder === "random" ? "random" : "concept";
      freeOrder = nextOrder;
      if (freeOrder === "random") {
        rebuildShuffleOrder();
      }
      syncToolbarUI();
      currentIndex = 0;
      isRevealed = false;
      render(false);
    });
  }

  if (allLevelsToggle) {
    allLevelsToggle.addEventListener("change", () => {
      includeAllLevels = Boolean(allLevelsToggle.checked);
      sessionNewIds = [];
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
    const { deck } = getDeckContext();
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

    if (["1", "2", "3", "4"].includes(event.key) && isRevealed) {
      event.preventDefault();
      const currentCard = deck[Math.min(currentIndex, deck.length - 1)];
      applyRating(currentCard, Number(event.key));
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
    sessionNewIds = [];
    currentIndex = 0;
    isRevealed = false;
    render(false);
  });

  window.addEventListener("osarai:flags-changed", () => {
    isRevealed = false;
    render(false);
  });

  syncToolbarUI();
  render(false);
}
