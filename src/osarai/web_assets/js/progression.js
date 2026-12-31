// Tableau de bord local `/progression/` : file SRS avec pause, maîtrise symétrique Cartes/QCM, courbes SVG et gestion des données

import { isItemQuarantined } from "./feedback.js";
import { getItemMasteryScore, getMasteryBucket, isCardDueNowOrLearnAhead } from "./srs.js";
import {
  applyBackupPayload,
  buildBackupV2Payload,
  getStoredTheme,
  inspectBackupPayload,
  readActivity,
  readAllProgress,
  readMeta,
  resetAllProgress,
  resetSubjectProgress,
  resetThemeProgress,
  setThemeSrsPaused,
  toLocalDateKey,
  writeMeta,
} from "./storage.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const MS_PER_DAY = 24 * 60 * 60 * 1000;
const BACKUP_REMINDER_DAYS = 14;

const SCOPE_LEVELS = {
  "6eme": ["6eme"],
  "5eme": ["5eme"],
  "4eme": ["4eme"],
  "3eme": ["3eme"],
  "cycle-4": ["5eme", "4eme", "3eme"],
  all: ["6eme", "5eme", "4eme", "3eme"],
};

function createSvgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

function formatShortFrDate(isoOrDate) {
  const d = isoOrDate instanceof Date ? isoOrDate : new Date(isoOrDate);
  if (Number.isNaN(d.getTime())) return "—";
  return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function formatFullFrDate(isoStr) {
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return "Date inconnue";
  return d.toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function matchesScope(levels, scope) {
  const allowed = SCOPE_LEVELS[scope] || SCOPE_LEVELS["5eme"];
  return Array.isArray(levels) && levels.some((lvl) => allowed.includes(lvl));
}

function computeThemeStats(theme, progressEntry, nowMs) {
  const retiredSet = new Set(theme.retired_ids || []);
  const cardsMap = progressEntry?.cards || {};
  const quizEntry = progressEntry?.quiz || null;
  const srsPaused = Boolean(progressEntry?.srs_paused);

  const activeCards = (theme.card_items || []).filter((c) => {
    const parentId = String(c.item_id).split("#")[0];
    if (retiredSet.has(parentId)) return false;
    return !isItemQuarantined(c.item_id, c.content_hash);
  });

  const activeQuizzes = (theme.quiz_items || []).filter((q) => {
    if (retiredSet.has(q.item_id)) return false;
    return !isItemQuarantined(q.item_id, q.content_hash);
  });

  const buckets = { new: 0, learning: 0, consolidating: 0, mastered: 0 };
  let rawDueCount = 0;

  const conceptStatsMap = new Map();
  for (const c of theme.concepts || []) {
    conceptStatsMap.set(c.concept_id, {
      concept_id: c.concept_id,
      label: c.label,
      reperes_level: c.reperes_level,
      cardsTotal: 0,
      cardsStudied: 0,
      cardsSolid: 0,
      cardsDue: 0,
      cardScoreSum: 0,
      quizTotal: 0,
      quizStudied: 0,
      quizSolid: 0,
      quizAnswered: 0,
      quizPassed: 0,
      quizDue: 0,
      quizScoreSum: 0,
      buckets: { new: 0, learning: 0, consolidating: 0, mastered: 0 },
    });
  }

  let cardScoreSum = 0;
  for (const card of activeCards) {
    const st = cardsMap[card.item_id] || null;
    const b = getMasteryBucket(st, nowMs);
    const itemScore = getItemMasteryScore(st, nowMs);
    buckets[b] += 1;
    cardScoreSum += itemScore;
    const isDue = isCardDueNowOrLearnAhead(st, nowMs);
    if (isDue) rawDueCount += 1;

    const cs = conceptStatsMap.get(card.concept_id);
    if (cs) {
      cs.cardsTotal += 1;
      cs.cardScoreSum += itemScore;
      cs.buckets[b] += 1;
      if (b !== "new") cs.cardsStudied += 1;
      if (b === "mastered" || b === "consolidating") cs.cardsSolid += 1;
      if (!srsPaused && isDue) cs.cardsDue += 1;
    }
  }

  const cardsTotal = activeCards.length;
  const cardsSolid = buckets.mastered + buckets.consolidating;
  const cardsStudied = cardsTotal - buckets.new;
  const dueCount = srsPaused ? 0 : rawDueCount;
  const cardPct = cardsTotal > 0 ? Math.round((cardScoreSum / cardsTotal) * 100) : 0;

  const quizBuckets = { new: 0, learning: 0, consolidating: 0, mastered: 0 };
  let quizAnsweredItems = 0;
  let quizPassedItems = 0;
  let quizFailedItems = 0;
  let rawQuizDueCount = 0;
  let quizScoreSum = 0;
  const quizItemsMap = quizEntry?.items || {};

  for (const q of activeQuizzes) {
    const qRec = quizItemsMap[q.item_id];
    const cs = conceptStatsMap.get(q.concept_id);
    if (cs) cs.quizTotal += 1;
    let qBucket = "new";
    let qScore = 0;
    if (qRec && qRec.attempts > 0) {
      quizAnsweredItems += 1;
      if (qRec.last_ok) {
        quizPassedItems += 1;
      } else {
        quizFailedItems += 1;
      }
      const rawBucket = getMasteryBucket(qRec.srs, nowMs);
      qBucket = rawBucket === "new" ? "learning" : rawBucket;
      qScore = getItemMasteryScore(qRec.srs, nowMs);
      const isQDue = Boolean(qRec.srs && isCardDueNowOrLearnAhead(qRec.srs, nowMs));
      if (isQDue) rawQuizDueCount += 1;
      if (cs) {
        cs.quizAnswered += 1;
        cs.quizStudied += 1;
        cs.quizScoreSum += qScore;
        if (qRec.last_ok) cs.quizPassed += 1;
        if (qBucket === "mastered" || qBucket === "consolidating") cs.quizSolid += 1;
        if (!srsPaused && isQDue) cs.quizDue += 1;
      }
    }
    quizBuckets[qBucket] += 1;
    quizScoreSum += qScore;
    if (cs) cs.buckets[qBucket] += 1;
  }
  const quizDueCount = srsPaused ? 0 : rawQuizDueCount;
  const totalDueCount = dueCount + quizDueCount;

  const quizTotal = activeQuizzes.length;
  // Repli rétrocompatible pour les thèmes migrés depuis v1 (sans détail `quiz.items`)
  if (quizAnsweredItems === 0 && quizEntry && quizEntry.total > 0 && quizTotal > 0) {
    quizPassedItems = Math.min(quizTotal, Math.max(0, quizEntry.best_score || 0));
    quizAnsweredItems = Math.min(quizTotal, Math.max(quizPassedItems, quizEntry.total || 0));
    quizFailedItems = Math.max(0, quizAnsweredItems - quizPassedItems);
    quizBuckets.learning = quizAnsweredItems;
    quizBuckets.new = Math.max(0, quizTotal - quizAnsweredItems);
    quizScoreSum = quizPassedItems * 0.35;
  }
  const quizSolid = quizBuckets.mastered + quizBuckets.consolidating;
  const quizStudied = quizTotal - quizBuckets.new;
  const quizPct = quizTotal > 0 ? Math.round((quizScoreSum / quizTotal) * 100) : 0;
  const quizTestedAccuracyPct =
    quizAnsweredItems > 0 ? Math.round((quizPassedItems / quizAnsweredItems) * 100) : null;

  let masteryPct = 0;
  if (cardsTotal > 0 && quizTotal > 0) {
    masteryPct = Math.round(cardPct * 0.6 + quizPct * 0.4);
  } else if (cardsTotal > 0) {
    masteryPct = cardPct;
  } else if (quizTotal > 0) {
    masteryPct = quizPct;
  }

  const concepts = [...conceptStatsMap.values()].map((cs) => {
    const cCardPct = cs.cardsTotal > 0 ? (cs.cardScoreSum / cs.cardsTotal) * 100 : 0;
    const cQuizPct = cs.quizTotal > 0 ? (cs.quizScoreSum / cs.quizTotal) * 100 : 0;
    let cMastery = 0;
    if (cs.cardsTotal > 0 && cs.quizTotal > 0) {
      cMastery = Math.round(cCardPct * 0.6 + cQuizPct * 0.4);
    } else if (cs.cardsTotal > 0) {
      cMastery = Math.round(cCardPct);
    } else if (cs.quizTotal > 0) {
      cMastery = Math.round(cQuizPct);
    }
    return { ...cs, masteryPct: cMastery };
  });

  return {
    theme,
    srsPaused,
    cardsTotal,
    cardsSolid,
    cardsStudied,
    cardScoreSum,
    buckets,
    rawDueCount,
    dueCount,
    rawQuizDueCount,
    quizDueCount,
    totalDueCount,
    cardPct,
    quizTotal,
    quizBuckets,
    quizSolid,
    quizStudied,
    quizScoreSum,
    quizPct,
    quizAnsweredItems,
    quizPassedItems,
    quizFailedItems,
    quizTestedAccuracyPct,
    bestScore: quizEntry?.best_score ?? null,
    bestTotal: quizEntry?.total ?? null,
    attempts: Array.isArray(quizEntry?.attempts) ? quizEntry.attempts : [],
    masteryPct,
    concepts,
  };
}

function buildSegmentedBar({
  labelText = "",
  rightMeta = "",
  segments,
  total,
  ariaLabel,
  showLegend = true,
  compact = false,
}) {
  const block = document.createElement("div");
  block.className = "mastery-metric-block" + (compact ? " mastery-metric-block--compact" : "");

  if (labelText || rightMeta) {
    const head = document.createElement("div");
    head.className = "mastery-metric-head";

    const labelP = document.createElement("p");
    labelP.className = "mastery-metric-label";
    labelP.textContent = labelText;
    head.appendChild(labelP);

    if (rightMeta) {
      const metaSpan = document.createElement("span");
      metaSpan.className = "mastery-metric-meta";
      metaSpan.textContent = rightMeta;
      head.appendChild(metaSpan);
    }
    block.appendChild(head);
  }

  const bar = document.createElement("div");
  bar.className = "mastery-bar" + (compact ? " mastery-bar--sm" : "");
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", ariaLabel);

  const safeTotal = Math.max(1, total);
  for (const s of segments) {
    if (s.count <= 0) continue;
    const el = document.createElement("span");
    el.className = `mastery-seg mastery-seg--${s.key}`;
    el.style.width = `${(s.count / safeTotal) * 100}%`;
    bar.appendChild(el);
  }
  block.appendChild(bar);

  if (showLegend) {
    const legend = document.createElement("ul");
    legend.className = "mastery-legend";
    for (const s of segments) {
      const li = document.createElement("li");
      li.className = `mastery-legend-item mastery-legend-item--${s.key}`;
      const dot = document.createElement("span");
      dot.className = `mastery-dot mastery-dot--${s.key}`;
      dot.setAttribute("aria-hidden", "true");
      const txt = document.createElement("span");
      txt.textContent = `${s.legendLabel} : ${s.count}`;
      li.append(dot, txt);
      legend.appendChild(li);
    }
    block.appendChild(legend);
  }

  return block;
}

function buildSrsSegments(bucketsObj) {
  return [
    { key: "mastered", count: bucketsObj.mastered, legendLabel: "Maîtrisées" },
    { key: "consolidating", count: bucketsObj.consolidating, legendLabel: "En consolidation" },
    { key: "learning", count: bucketsObj.learning, legendLabel: "En apprentissage" },
    { key: "new", count: bucketsObj.new, legendLabel: "Nouvelles" },
  ];
}

function renderActivityChart(container, activity, nowMs) {
  container.replaceChildren();
  const days = [];
  for (let offset = 13; offset >= 0; offset -= 1) {
    const d = new Date(nowMs - offset * MS_PER_DAY);
    const key = toLocalDateKey(d);
    const entry = activity.days[key] || { cards_reviewed: 0, quiz_answered: 0 };
    days.push({
      key,
      label: formatShortFrDate(d),
      cards: entry.cards_reviewed,
      quiz: entry.quiz_answered,
      total: entry.cards_reviewed + entry.quiz_answered,
    });
  }

  const totalActions = days.reduce((acc, d) => acc + d.total, 0);
  if (totalActions === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent =
      "Aucune activité enregistrée sur les 14 derniers jours. Révisez quelques cartes mémoire ou un QCM pour voir votre courbe apparaître.";
    container.appendChild(empty);
    return;
  }

  const maxVal = Math.max(4, ...days.map((d) => d.total));
  const width = 560;
  const height = 185;
  const padL = 34;
  const padR = 12;
  const padT = 16;
  const padB = 30;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const step = plotW / days.length;
  const barW = Math.max(10, step * 0.62);

  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": `Activité des 14 derniers jours : ${totalActions} révision(s) au total (maximum ${maxVal} sur une journée).`,
  });

  for (const frac of [0, 0.5, 1]) {
    const y = padT + plotH * (1 - frac);
    svg.appendChild(
      createSvgEl("line", {
        x1: padL,
        y1: y.toFixed(1),
        x2: width - padR,
        y2: y.toFixed(1),
        class: "chart-grid-line",
      })
    );
    const lbl = createSvgEl("text", {
      x: padL - 6,
      y: (y + 4).toFixed(1),
      "text-anchor": "end",
      class: "chart-axis-text",
    });
    lbl.textContent = String(Math.round(maxVal * frac));
    svg.appendChild(lbl);
  }

  days.forEach((d, idx) => {
    const x = padL + idx * step + (step - barW) / 2;
    const hTotal = (d.total / maxVal) * plotH;
    const hCards = (d.cards / maxVal) * plotH;
    const hQuiz = Math.max(0, hTotal - hCards);

    if (hCards > 0) {
      svg.appendChild(
        createSvgEl("rect", {
          x: x.toFixed(1),
          y: (padT + plotH - hCards).toFixed(1),
          width: barW.toFixed(1),
          height: hCards.toFixed(1),
          rx: "3",
          class: "chart-bar-cards",
        })
      );
    }
    if (hQuiz > 0) {
      svg.appendChild(
        createSvgEl("rect", {
          x: x.toFixed(1),
          y: (padT + plotH - hCards - hQuiz).toFixed(1),
          width: barW.toFixed(1),
          height: hQuiz.toFixed(1),
          rx: "3",
          class: "chart-bar-quiz",
        })
      );
    }

    if (idx % 2 === 0 || idx === days.length - 1) {
      const tx = createSvgEl("text", {
        x: (x + barW / 2).toFixed(1),
        y: height - 8,
        "text-anchor": "middle",
        class: "chart-axis-text",
      });
      tx.textContent = d.label;
      svg.appendChild(tx);
    }
  });

  const legend = document.createElement("p");
  legend.className = "chart-legend";
  const cDot = document.createElement("span");
  cDot.className = "chart-swatch chart-swatch--cards";
  cDot.setAttribute("aria-hidden", "true");
  const cTxt = document.createTextNode(" Cartes mémoire   ");
  const qDot = document.createElement("span");
  qDot.className = "chart-swatch chart-swatch--quiz";
  qDot.setAttribute("aria-hidden", "true");
  const qTxt = document.createTextNode(" Questions QCM");
  legend.append(cDot, cTxt, qDot, qTxt);

  // Alternative sémantique accessible aux lecteurs d'écran (encapsulée dans div.sr-only pour zéro débordement mobile)
  const srWrap = document.createElement("div");
  srWrap.className = "sr-only";
  const srTable = document.createElement("table");
  const cap = document.createElement("caption");
  cap.textContent = "Activité quotidienne des 14 derniers jours";
  const thead = document.createElement("thead");
  const headTr = document.createElement("tr");
  for (const col of ["Date", "Cartes révisées", "Questions QCM"]) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = col;
    headTr.appendChild(th);
  }
  thead.appendChild(headTr);
  const tbody = document.createElement("tbody");
  for (const d of days) {
    const tr = document.createElement("tr");
    for (const val of [d.label, String(d.cards), String(d.quiz)]) {
      const td = document.createElement("td");
      td.textContent = val;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
  srTable.append(cap, thead, tbody);
  srWrap.appendChild(srTable);

  container.append(svg, legend, srWrap);
}

function renderQuizChart(container, themeStatsList) {
  container.replaceChildren();
  const attempts = [];
  for (const st of themeStatsList) {
    for (const att of st.attempts || []) {
      const denom = att.answered > 0 ? att.answered : att.total;
      if (denom <= 0) continue;
      attempts.push({
        date: att.date,
        ts: Date.parse(att.date) || 0,
        themeTitle: st.theme.title,
        score: att.score,
        denom,
        pct: Math.round((att.score / denom) * 100),
      });
    }
  }
  attempts.sort((a, b) => a.ts - b.ts);
  const recent = attempts.slice(-12);

  if (recent.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent =
      "Aucun QCM terminé pour ce niveau. Terminez un quiz dans un thème pour suivre l'évolution de vos scores.";
    container.appendChild(empty);
    return;
  }

  const width = 560;
  const height = 185;
  const padL = 38;
  const padR = 16;
  const padT = 16;
  const padB = 30;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const avgPct = Math.round(recent.reduce((acc, a) => acc + a.pct, 0) / recent.length);
  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": `Évolution des ${recent.length} derniers QCM : moyenne de ${avgPct} %, dernier score ${recent[recent.length - 1].pct} %.`,
  });

  for (const pctTick of [0, 50, 100]) {
    const y = padT + plotH * (1 - pctTick / 100);
    svg.appendChild(
      createSvgEl("line", {
        x1: padL,
        y1: y.toFixed(1),
        x2: width - padR,
        y2: y.toFixed(1),
        class: "chart-grid-line",
      })
    );
    const lbl = createSvgEl("text", {
      x: padL - 6,
      y: (y + 4).toFixed(1),
      "text-anchor": "end",
      class: "chart-axis-text",
    });
    lbl.textContent = `${pctTick}%`;
    svg.appendChild(lbl);
  }

  const points = recent.map((att, idx) => {
    const x =
      recent.length === 1
        ? padL + plotW / 2
        : padL + (idx / (recent.length - 1)) * plotW;
    const y = padT + plotH * (1 - att.pct / 100);
    return { x, y, att };
  });

  if (points.length >= 2) {
    svg.appendChild(
      createSvgEl("polyline", {
        points: points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
        fill: "none",
        class: "chart-line",
      })
    );
  }

  points.forEach((p, idx) => {
    svg.appendChild(
      createSvgEl("circle", {
        cx: p.x.toFixed(1),
        cy: p.y.toFixed(1),
        r: "5",
        class: "chart-dot",
      })
    );
    const valLbl = createSvgEl("text", {
      x: p.x.toFixed(1),
      y: Math.max(12, p.y - 9).toFixed(1),
      "text-anchor": "middle",
      class: "chart-value-text",
    });
    valLbl.textContent = `${p.att.pct}%`;
    svg.appendChild(valLbl);

    if (recent.length <= 6 || idx % 2 === 0 || idx === recent.length - 1) {
      const tx = createSvgEl("text", {
        x: p.x.toFixed(1),
        y: height - 8,
        "text-anchor": "middle",
        class: "chart-axis-text",
      });
      tx.textContent = formatShortFrDate(p.att.date);
      svg.appendChild(tx);
    }
  });

  const srWrap = document.createElement("div");
  srWrap.className = "sr-only";
  const srTable = document.createElement("table");
  const cap = document.createElement("caption");
  cap.textContent = "Historique des derniers scores QCM";
  const thead = document.createElement("thead");
  const headTr = document.createElement("tr");
  for (const col of ["Date", "Thème", "Résultat"]) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = col;
    headTr.appendChild(th);
  }
  thead.appendChild(headTr);
  const tbody = document.createElement("tbody");
  for (const att of recent) {
    const tr = document.createElement("tr");
    for (const val of [
      formatShortFrDate(att.date),
      att.themeTitle,
      `${att.score}/${att.denom} (${att.pct} %)`,
    ]) {
      const td = document.createElement("td");
      td.textContent = val;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
  srTable.append(cap, thead, tbody);
  srWrap.appendChild(srTable);

  container.append(svg, srWrap);
}

export function initProgression({ baseUrl, getGrade, showToast, requestPersist }) {
  const root = document.getElementById("progression-root");
  if (!root) return;

  const statusEl = document.getElementById("progression-status");
  const dueHeading = document.getElementById("due-queue-heading");
  const duePill = document.getElementById("progression-due-pill");
  const dueList = document.getElementById("progression-due-list");
  const kpiGrid = document.getElementById("progression-kpi-grid");
  const subjectsList = document.getElementById("progression-subjects-list");
  const activityWrap = document.getElementById("chart-activity-wrap");
  const quizWrap = document.getElementById("chart-quiz-wrap");
  const reminderBanner = document.getElementById("backup-reminder-banner");
  const lastExportMeta = document.getElementById("backup-last-export-meta");

  const exportBtn = document.getElementById("btn-export-backup-v2");
  const importBtn = document.getElementById("btn-import-backup-v2");
  const importInput = document.getElementById("input-import-backup-v2");
  const importDialog = document.getElementById("import-backup-dialog");
  const importPreview = document.getElementById("import-backup-preview");

  const resetRadios = Array.from(document.querySelectorAll('input[name="reset-scope"]'));
  const resetThemeWrap = document.getElementById("reset-theme-wrap");
  const resetThemeSelect = document.getElementById("reset-theme-select");
  const resetSubjectWrap = document.getElementById("reset-subject-wrap");
  const resetSubjectSelect = document.getElementById("reset-subject-select");
  const openResetBtn = document.getElementById("btn-open-reset-dialog");
  const resetDialog = document.getElementById("reset-confirm-dialog");
  const resetConfirmMsg = document.getElementById("reset-confirm-message");

  let catalog = null;
  let pendingImport = null;
  let pendingReset = null;

  function announce(msg) {
    if (statusEl) statusEl.textContent = msg;
  }

  function handlePauseToggle(themeKey, themeTitle, nextPaused, restoreFocusToDue = false) {
    setThemeSrsPaused(themeKey, nextPaused);
    if (typeof requestPersist === "function") {
      requestPersist();
    }
    const msg = nextPaused
      ? `Rappels mis en pause pour « ${themeTitle} » (historique et maîtrise conservés).`
      : `Rappels réactivés pour « ${themeTitle} ».`;
    announce(msg);
    showToast(msg);

    if (restoreFocusToDue) {
      const nextBtn = dueList?.querySelector(".due-row a.btn");
      if (nextBtn) {
        nextBtn.focus();
      } else if (dueHeading) {
        dueHeading.focus();
      }
    }
  }

  function syncResetSelectorsUI() {
    const scope =
      document.querySelector('input[name="reset-scope"]:checked')?.value || "theme";
    if (resetThemeWrap) resetThemeWrap.hidden = scope !== "theme";
    if (resetSubjectWrap) resetSubjectWrap.hidden = scope !== "subject";
  }

  function populateResetDropdowns(allProgress) {
    if (!catalog) return;
    const prevTheme = resetThemeSelect?.value || "";
    const prevSubject = resetSubjectSelect?.value || "";

    if (resetThemeSelect) {
      resetThemeSelect.replaceChildren();
      const knownKeys = new Set();
      for (const th of catalog.themes || []) {
        knownKeys.add(th.key);
        const opt = document.createElement("option");
        opt.value = th.key;
        const hasData = Boolean(allProgress[th.key]);
        opt.textContent = `${th.subject_label} — ${th.title}${hasData ? " (commencé)" : ""}`;
        resetThemeSelect.appendChild(opt);
      }
      for (const extraKey of Object.keys(allProgress)) {
        if (knownKeys.has(extraKey)) continue;
        const opt = document.createElement("option");
        opt.value = extraKey;
        opt.textContent = `${extraKey} (archive locale)`;
        resetThemeSelect.appendChild(opt);
      }
      if (prevTheme && [...resetThemeSelect.options].some((o) => o.value === prevTheme)) {
        resetThemeSelect.value = prevTheme;
      }
    }

    if (resetSubjectSelect) {
      resetSubjectSelect.replaceChildren();
      for (const subj of catalog.subjects || []) {
        const opt = document.createElement("option");
        opt.value = `${subj.cycle}:${subj.subject}`;
        opt.textContent = `${subj.subject_label} (${subj.cycle})`;
        resetSubjectSelect.appendChild(opt);
      }
      if (prevSubject && [...resetSubjectSelect.options].some((o) => o.value === prevSubject)) {
        resetSubjectSelect.value = prevSubject;
      }
    }
  }

  function renderDashboard() {
    if (!catalog) return;
    const nowMs = Date.now();
    const scope = getGrade();
    const allProgress = readAllProgress();
    const activity = readActivity();
    const meta = readMeta();

    const scopedThemes = (catalog.themes || []).filter((th) =>
      matchesScope(th.reperes_levels, scope)
    );
    const themeStats = scopedThemes.map((th) =>
      computeThemeStats(th, allProgress[th.key], nowMs)
    );

    const allThemeStats = (catalog.themes || []).map((th) =>
      computeThemeStats(th, allProgress[th.key], nowMs)
    );
    const totalDueAllGrades = allThemeStats.reduce((acc, s) => acc + s.totalDueCount, 0);

    // 1. File unifiée « À réviser aujourd'hui » (Cartes + QCM) + Chapitres en pause
    const dueStats = themeStats
      .filter((s) => !s.srsPaused && s.totalDueCount > 0)
      .sort((a, b) => b.totalDueCount - a.totalDueCount);
    const pausedStats = themeStats.filter((s) => s.srsPaused);
    const scopedDueCards = dueStats.reduce((acc, s) => acc + s.dueCount, 0);
    const scopedDueQuizzes = dueStats.reduce((acc, s) => acc + s.quizDueCount, 0);
    const scopedDueTotal = scopedDueCards + scopedDueQuizzes;

    if (duePill) {
      duePill.textContent = `${scopedDueTotal} à réviser`;
    }

    if (dueList) {
      dueList.replaceChildren();
      if (dueStats.length === 0) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        const p = document.createElement("p");
        p.textContent =
          totalDueAllGrades > 0
            ? `Aucun élément dû pour ce niveau (${totalDueAllGrades} à réviser dans d'autres niveaux — changez le sélecteur Niveau en haut).`
            : pausedStats.length > 0
              ? "Aucun élément dû actif pour aujourd'hui. Vous pouvez réactiver un chapitre en pause ci-dessous ou démarrer un nouveau chapitre."
              : "Aucun élément dû pour aujourd'hui ! Ouvrez un chapitre pour démarrer une séance de cartes mémoire ou de QCM en répétition espacée.";
        const link = document.createElement("a");
        link.href = `${baseUrl}/`;
        link.className = "btn btn-outline";
        link.textContent = "Explorer les matières";
        empty.append(p, link);
        dueList.appendChild(empty);
      } else {
        for (const st of dueStats) {
          const row = document.createElement("article");
          row.className = "due-row";

          const info = document.createElement("div");
          info.className = "due-row-info";

          const tag = document.createElement("span");
          tag.className = "grade-badge";
          tag.textContent = st.theme.subject_label;

          const title = document.createElement("h3");
          title.textContent = st.theme.title;

          const dueParts = [];
          if (st.dueCount > 0) {
            dueParts.push(`${st.dueCount} carte${st.dueCount > 1 ? "s" : ""}`);
          }
          if (st.quizDueCount > 0) {
            dueParts.push(`${st.quizDueCount} QCM`);
          }
          const sub = document.createElement("p");
          sub.className = "due-row-meta";
          sub.textContent =
            `${dueParts.join(" · ")} à réviser · ` +
            `Cartes ${st.cardPct} % · QCM ${st.quizPct} %`;

          info.append(tag, title, sub);

          const actions = document.createElement("div");
          actions.className = "due-row-actions";

          if (st.dueCount > 0) {
            const ctaCards = document.createElement("a");
            ctaCards.href = `${baseUrl}${st.theme.url}?tab=flashcards&filter=due`;
            ctaCards.className = "btn btn-primary";
            ctaCards.textContent = `Cartes (${st.dueCount})`;
            actions.appendChild(ctaCards);
          }

          if (st.quizDueCount > 0) {
            const ctaQuiz = document.createElement("a");
            ctaQuiz.href = `${baseUrl}${st.theme.url}?tab=quiz&mode=due`;
            ctaQuiz.className = st.dueCount > 0 ? "btn btn-outline" : "btn btn-primary";
            ctaQuiz.textContent = `QCM (${st.quizDueCount})`;
            actions.appendChild(ctaQuiz);
          }

          const pauseBtn = document.createElement("button");
          pauseBtn.type = "button";
          pauseBtn.className = "btn btn-subtle btn-pause-toggle";
          pauseBtn.textContent = "Mettre en pause";
          pauseBtn.setAttribute(
            "aria-label",
            `Mettre en pause les rappels pour ${st.theme.title}`
          );
          pauseBtn.addEventListener("click", () => {
            handlePauseToggle(st.theme.key, st.theme.title, true, true);
          });

          actions.appendChild(pauseBtn);
          row.append(info, actions);
          dueList.appendChild(row);
        }
      }

      if (pausedStats.length > 0) {
        const pausedDetails = document.createElement("details");
        pausedDetails.className = "paused-themes-details";

        const summary = document.createElement("summary");
        summary.textContent =
          `${pausedStats.length} chapitre${pausedStats.length > 1 ? "s" : ""} en pause ` +
          "(rappels masqués, historique conservé)";
        pausedDetails.appendChild(summary);

        const ul = document.createElement("ul");
        ul.className = "paused-themes-list";
        for (const st of pausedStats) {
          const li = document.createElement("li");
          li.className = "paused-theme-item";

          const labelSpan = document.createElement("span");
          labelSpan.className = "paused-theme-label";
          labelSpan.textContent = `${st.theme.subject_label} — ${st.theme.title}`;

          const resumeBtn = document.createElement("button");
          resumeBtn.type = "button";
          resumeBtn.className = "btn btn-outline btn-pause-toggle";
          resumeBtn.textContent = "Réactiver les rappels";
          resumeBtn.setAttribute(
            "aria-label",
            `Réactiver les rappels pour ${st.theme.title}`
          );
          resumeBtn.addEventListener("click", () => {
            handlePauseToggle(st.theme.key, st.theme.title, false, false);
          });

          li.append(labelSpan, resumeBtn);
          ul.appendChild(li);
        }
        pausedDetails.appendChild(ul);
        dueList.appendChild(pausedDetails);
      }
    }

    // 2. KPI Grid — maîtrise progressive par palier FSRS (Option P-A)
    const totalCards = themeStats.reduce((a, s) => a + s.cardsTotal, 0);
    const totalCardScoreSum = themeStats.reduce((a, s) => a + s.cardScoreSum, 0);
    const totalSolid = themeStats.reduce((a, s) => a + s.cardsSolid, 0);
    const totalStudied = themeStats.reduce((a, s) => a + s.cardsStudied, 0);
    const totalCardsPct = totalCards > 0 ? Math.round((totalCardScoreSum / totalCards) * 100) : 0;

    const totalQuizzes = themeStats.reduce((a, s) => a + s.quizTotal, 0);
    const totalQuizScoreSum = themeStats.reduce((a, s) => a + s.quizScoreSum, 0);
    const totalQuizSolid = themeStats.reduce((a, s) => a + s.quizSolid, 0);
    const totalQuizStudied = themeStats.reduce((a, s) => a + s.quizStudied, 0);
    const totalQuizPassed = themeStats.reduce((a, s) => a + s.quizPassedItems, 0);
    const totalQuizAnswered = themeStats.reduce((a, s) => a + s.quizAnsweredItems, 0);
    const totalQuizPct =
      totalQuizzes > 0 ? Math.round((totalQuizScoreSum / totalQuizzes) * 100) : 0;
    const quizAccuracySuffix =
      totalQuizAnswered > 0
        ? ` · ${Math.round((totalQuizPassed / totalQuizAnswered) * 100)} % réussis`
        : "";
    const quizSubText =
      `${totalQuizStudied} / ${totalQuizzes} étudié${totalQuizStudied > 1 ? "s" : ""} · ` +
      `${totalQuizSolid} consolidé${totalQuizSolid > 1 ? "s" : ""}${quizAccuracySuffix}`;

    let cards7d = 0;
    let quiz7d = 0;
    let activeDays7d = 0;
    for (let offset = 0; offset < 7; offset += 1) {
      const key = toLocalDateKey(nowMs - offset * MS_PER_DAY);
      const dayEntry = activity.days[key];
      const dayCards = dayEntry ? dayEntry.cards_reviewed : 0;
      const dayQuiz = dayEntry ? dayEntry.quiz_answered : 0;
      if (dayCards + dayQuiz > 0) {
        cards7d += dayCards;
        quiz7d += dayQuiz;
        activeDays7d += 1;
      }
    }
    const actions7d = cards7d + quiz7d;

    if (kpiGrid) {
      kpiGrid.replaceChildren();
      const dueSub =
        `${scopedDueCards} carte${scopedDueCards > 1 ? "s" : ""} · ${scopedDueQuizzes} QCM · ` +
        `${dueStats.length} thème${dueStats.length > 1 ? "s" : ""}` +
        (pausedStats.length > 0 ? ` · ${pausedStats.length} en pause` : "");

      const kpis = [
        {
          label: "À réviser aujourd'hui",
          value: `${scopedDueTotal} à réviser`,
          sub: dueSub,
        },
        {
          label: "Maîtrise Cartes (niveau)",
          value: `${totalCardsPct} %`,
          sub: `${totalStudied} / ${totalCards} étudiée${totalStudied > 1 ? "s" : ""} · ${totalSolid} consolidée${totalSolid > 1 ? "s" : ""}`,
        },
        {
          label: "Maîtrise QCM (niveau)",
          value: `${totalQuizPct} %`,
          sub: quizSubText,
        },
        {
          label: "Activité (7 derniers jours)",
          value: `${actions7d} révision${actions7d > 1 ? "s" : ""}`,
          sub: `${cards7d} carte${cards7d > 1 ? "s" : ""} · ${quiz7d} QCM · ${activeDays7d} j actif${activeDays7d > 1 ? "s" : ""}`,
        },
      ];
      for (const kpi of kpis) {
        const card = document.createElement("article");
        card.className = "kpi-card";

        const lbl = document.createElement("p");
        lbl.className = "kpi-label";
        lbl.textContent = kpi.label;

        const val = document.createElement("p");
        val.className = "kpi-value";
        val.textContent = kpi.value;
        if (kpi.fraction) {
          const fracSpan = document.createElement("span");
          fracSpan.className = "kpi-fraction";
          fracSpan.textContent = `(${kpi.fraction})`;
          val.append(" ", fracSpan);
        }

        const sub = document.createElement("p");
        sub.className = "kpi-sub";
        sub.textContent = kpi.sub;

        card.append(lbl, val, sub);
        kpiGrid.appendChild(card);
      }
    }

    // 3. Maîtrise par matière (2 barres explicites avec légendes), thème et notion clé
    if (subjectsList) {
      subjectsList.replaceChildren();
      const scopedSubjects = (catalog.subjects || [])
        .filter((subj) => matchesScope(subj.reperes_levels, scope))
        .sort((a, b) => {
          const aThemes = themeStats.filter(
            (s) => s.theme.cycle === a.cycle && s.theme.subject === a.subject
          );
          const bThemes = themeStats.filter(
            (s) => s.theme.cycle === b.cycle && s.theme.subject === b.subject
          );
          const aStarted = aThemes.some(
            (s) => s.cardsStudied > 0 || s.quizAnsweredItems > 0
          )
            ? 1
            : 0;
          const bStarted = bThemes.some(
            (s) => s.cardsStudied > 0 || s.quizAnsweredItems > 0
          )
            ? 1
            : 0;
          if (aStarted !== bStarted) return bStarted - aStarted;
          const aHasPub = aThemes.length > 0 ? 1 : 0;
          const bHasPub = bThemes.length > 0 ? 1 : 0;
          if (aHasPub !== bHasPub) return bHasPub - aHasPub;
          return a.subject_label.localeCompare(b.subject_label, "fr");
        });

      if (scopedSubjects.length === 0) {
        const empty = document.createElement("p");
        empty.className = "empty-state";
        empty.textContent = "Aucune matière initialisée pour le niveau sélectionné.";
        subjectsList.appendChild(empty);
      } else {
        for (const subj of scopedSubjects) {
          const subjThemes = themeStats.filter(
            (s) => s.theme.cycle === subj.cycle && s.theme.subject === subj.subject
          );
          const subjBuckets = { new: 0, learning: 0, consolidating: 0, mastered: 0 };
          const subjQuizBuckets = { new: 0, learning: 0, consolidating: 0, mastered: 0 };
          let subjCardsTotal = 0;
          let subjCardsStudied = 0;
          let subjCardScoreSum = 0;
          let subjDueTotal = 0;
          let subjQuizTotal = 0;
          let subjQuizStudied = 0;
          let subjQuizScoreSum = 0;

          for (const st of subjThemes) {
            subjCardsTotal += st.cardsTotal;
            subjCardsStudied += st.cardsStudied;
            subjCardScoreSum += st.cardScoreSum;
            subjDueTotal += st.totalDueCount;
            subjBuckets.new += st.buckets.new;
            subjBuckets.learning += st.buckets.learning;
            subjBuckets.consolidating += st.buckets.consolidating;
            subjBuckets.mastered += st.buckets.mastered;

            subjQuizTotal += st.quizTotal;
            subjQuizStudied += st.quizStudied;
            subjQuizScoreSum += st.quizScoreSum;
            subjQuizBuckets.new += st.quizBuckets.new;
            subjQuizBuckets.learning += st.quizBuckets.learning;
            subjQuizBuckets.consolidating += st.quizBuckets.consolidating;
            subjQuizBuckets.mastered += st.quizBuckets.mastered;
          }
          const subjCardPct =
            subjCardsTotal > 0 ? Math.round((subjCardScoreSum / subjCardsTotal) * 100) : 0;
          const subjQuizPct =
            subjQuizTotal > 0 ? Math.round((subjQuizScoreSum / subjQuizTotal) * 100) : 0;

          const card = document.createElement("article");
          card.className = "mastery-subject-card";

          const head = document.createElement("div");
          head.className = "mastery-subject-head";

          const h3 = document.createElement("h3");
          const subjLink = document.createElement("a");
          subjLink.href = `${baseUrl}${subj.url}`;
          subjLink.textContent = subj.subject_label;
          h3.appendChild(subjLink);

          const metaSpan = document.createElement("span");
          metaSpan.className = "coverage-pill";
          const pair =
            subj.grade_counts?.[scope] && subj.grade_counts[scope][1] > 0
              ? subj.grade_counts[scope]
              : subj.grade_counts?.all || [subjThemes.length, subj.total_themes_count];
          metaSpan.textContent = `${pair[0]} / ${pair[1]} thème(s) disponible(s)${
            subjDueTotal > 0 ? ` · ${subjDueTotal} à réviser` : ""
          }`;

          head.append(h3, metaSpan);
          card.appendChild(head);

          if (subjThemes.length === 0) {
            const note = document.createElement("p");
            note.className = "section-note";
            note.textContent =
              "Aucun chapitre publié pour cette matière dans ce niveau pour l'instant.";
            card.appendChild(note);
            subjectsList.appendChild(card);
            continue;
          }

          // Barre 1 : Cartes mémoire + légende 4 états
          card.appendChild(
            buildSegmentedBar({
              labelText: `Cartes mémoire — Maîtrise : ${subjCardPct} %`,
              rightMeta: `${subjCardsStudied} / ${subjCardsTotal} étudiée${subjCardsStudied > 1 ? "s" : ""}`,
              total: subjCardsTotal,
              ariaLabel: `Cartes mémoire en ${subj.subject_label} : maîtrise ${subjCardPct} % (${subjBuckets.mastered} maîtrisées, ${subjBuckets.consolidating} en consolidation, ${subjBuckets.learning} en apprentissage, ${subjBuckets.new} nouvelles sur ${subjCardsTotal}).`,
              segments: buildSrsSegments(subjBuckets),
              showLegend: true,
              compact: false,
            })
          );

          // Barre 2 : Quiz QCM + même légende 4 états SRS que les Cartes mémoire
          card.appendChild(
            buildSegmentedBar({
              labelText: `Quiz QCM — Maîtrise : ${subjQuizPct} %`,
              rightMeta: `${subjQuizStudied} / ${subjQuizTotal} étudié${subjQuizStudied > 1 ? "s" : ""}`,
              total: subjQuizTotal,
              ariaLabel: `Quiz QCM en ${subj.subject_label} : maîtrise ${subjQuizPct} % (${subjQuizBuckets.mastered} maîtrisées, ${subjQuizBuckets.consolidating} en consolidation, ${subjQuizBuckets.learning} en apprentissage, ${subjQuizBuckets.new} nouvelles sur ${subjQuizTotal}).`,
              segments: buildSrsSegments(subjQuizBuckets),
              showLegend: true,
              compact: false,
            })
          );

          const themeListEl = document.createElement("div");
          themeListEl.className = "mastery-theme-list";

          for (const st of subjThemes) {
            const tBox = document.createElement("div");
            tBox.className = "mastery-theme-row" + (st.srsPaused ? " is-paused" : "");

            const tTop = document.createElement("div");
            tTop.className = "mastery-theme-top";

            const tLink = document.createElement("a");
            tLink.href = `${baseUrl}${st.theme.url}`;
            tLink.className = "mastery-theme-link";
            tLink.textContent = st.theme.title;

            const tBadges = document.createElement("div");
            tBadges.className = "mastery-theme-badges";

            const totalTag = document.createElement("span");
            totalTag.className = "mastery-pct-tag mastery-pct-tag--total";
            totalTag.textContent = `Total : ${st.masteryPct} %`;
            tBadges.appendChild(totalTag);

            const cardsDueSuffix =
              !st.srsPaused && st.dueCount > 0
                ? ` · ${st.dueCount} due${st.dueCount > 1 ? "s" : ""}`
                : "";
            const cardsLink = document.createElement("a");
            cardsLink.href =
              `${baseUrl}${st.theme.url}?tab=flashcards` +
              (!st.srsPaused && st.dueCount > 0 ? "&filter=due" : "");
            cardsLink.className = "mastery-action-pill";
            cardsLink.textContent = `Cartes : ${st.cardPct} %${cardsDueSuffix}`;
            const cardsSr = document.createElement("span");
            cardsSr.className = "sr-only";
            cardsSr.textContent = ` — ${st.theme.title}`;
            cardsLink.appendChild(cardsSr);
            tBadges.appendChild(cardsLink);

            const quizDueSuffix =
              !st.srsPaused && st.quizDueCount > 0
                ? ` · ${st.quizDueCount} dû${st.quizDueCount > 1 ? "s" : ""}`
                : "";
            const quizLink = document.createElement("a");
            quizLink.href =
              `${baseUrl}${st.theme.url}?tab=quiz` +
              (!st.srsPaused && st.quizDueCount > 0 ? "&mode=due" : "");
            quizLink.className = "mastery-action-pill";
            quizLink.textContent = `QCM : ${st.quizPct} %${quizDueSuffix}`;
            const quizSr = document.createElement("span");
            quizSr.className = "sr-only";
            quizSr.textContent = ` — ${st.theme.title}`;
            quizLink.appendChild(quizSr);
            tBadges.appendChild(quizLink);

            if (st.srsPaused) {
              const pausedTag = document.createElement("span");
              pausedTag.className = "paused-pill";
              pausedTag.textContent = "En pause";
              tBadges.appendChild(pausedTag);
            }

            if (st.cardsStudied > 0 || st.quizStudied > 0 || st.srsPaused) {
              const togglePauseBtn = document.createElement("button");
              togglePauseBtn.type = "button";
              togglePauseBtn.className = "btn btn-subtle btn-pause-toggle btn-pause-toggle--inline";
              togglePauseBtn.textContent = st.srsPaused ? "Réactiver" : "Mettre en pause";
              togglePauseBtn.setAttribute(
                "aria-label",
                st.srsPaused
                  ? `Réactiver les rappels pour ${st.theme.title}`
                  : `Mettre en pause les rappels pour ${st.theme.title}`
              );
              togglePauseBtn.addEventListener("click", () => {
                handlePauseToggle(st.theme.key, st.theme.title, !st.srsPaused, false);
              });
              tBadges.appendChild(togglePauseBtn);
            }

            tTop.append(tLink, tBadges);
            tBox.appendChild(tTop);

            // 2 barres segmentées empilées par thème (Cartes puis QCM, miroir du niveau Matière)
            const themeBars = document.createElement("div");
            themeBars.className = "theme-bars-stack";
            if (st.cardsTotal > 0) {
              themeBars.appendChild(
                buildSegmentedBar({
                  labelText: `Cartes mémoire : ${st.cardPct} %`,
                  rightMeta: `${st.cardsStudied} / ${st.cardsTotal} étudiée${st.cardsStudied > 1 ? "s" : ""}`,
                  total: st.cardsTotal,
                  ariaLabel: `Cartes mémoire pour ${st.theme.title} : maîtrise ${st.cardPct} % (${st.buckets.mastered} maîtrisées, ${st.buckets.consolidating} en consolidation, ${st.buckets.learning} en apprentissage, ${st.buckets.new} nouvelles sur ${st.cardsTotal}).`,
                  segments: buildSrsSegments(st.buckets),
                  showLegend: false,
                  compact: true,
                })
              );
            }
            if (st.quizTotal > 0) {
              themeBars.appendChild(
                buildSegmentedBar({
                  labelText: `Quiz QCM : ${st.quizPct} %`,
                  rightMeta: `${st.quizStudied} / ${st.quizTotal} étudié${st.quizStudied > 1 ? "s" : ""}`,
                  total: st.quizTotal,
                  ariaLabel: `Quiz QCM pour ${st.theme.title} : maîtrise ${st.quizPct} % (${st.quizBuckets.mastered} maîtrisées, ${st.quizBuckets.consolidating} en consolidation, ${st.quizBuckets.learning} en apprentissage, ${st.quizBuckets.new} nouvelles sur ${st.quizTotal}).`,
                  segments: buildSrsSegments(st.quizBuckets),
                  showLegend: false,
                  compact: true,
                })
              );
            }
            tBox.appendChild(themeBars);

            if (st.concepts.length > 0) {
              const details = document.createElement("details");
              details.className = "concept-details";
              const summary = document.createElement("summary");
              summary.textContent = `Détail par notion clé (${st.concepts.length})`;
              details.appendChild(summary);

              const ul = document.createElement("ul");
              ul.className = "concept-list";
              for (const cs of st.concepts) {
                const li = document.createElement("li");
                li.className = "concept-row";

                const cHead = document.createElement("div");
                cHead.className = "concept-row-head";

                const cName = document.createElement("span");
                cName.className = "concept-name";
                cName.textContent = cs.label;

                const cTotal = document.createElement("span");
                cTotal.className = "concept-total-badge";
                cTotal.textContent = `Total : ${cs.masteryPct} %`;

                cHead.append(cName, cTotal);

                const cMetrics = document.createElement("span");
                cMetrics.className = "concept-metrics";
                const cardExtraParts = [];
                if (cs.cardsSolid > 0) {
                  cardExtraParts.push(
                    `${cs.cardsSolid} consolidée${cs.cardsSolid > 1 ? "s" : ""}`
                  );
                }
                if (!st.srsPaused && cs.cardsDue > 0) {
                  cardExtraParts.push(`${cs.cardsDue} due${cs.cardsDue > 1 ? "s" : ""}`);
                }
                const cardExtra =
                  cardExtraParts.length > 0 ? ` (${cardExtraParts.join(", ")})` : "";

                const quizExtraParts = [];
                if (cs.quizSolid > 0) {
                  quizExtraParts.push(
                    `${cs.quizSolid} consolidé${cs.quizSolid > 1 ? "s" : ""}`
                  );
                }
                if (!st.srsPaused && cs.quizDue > 0) {
                  quizExtraParts.push(`${cs.quizDue} dû${cs.quizDue > 1 ? "s" : ""}`);
                }
                const quizExtra =
                  quizExtraParts.length > 0 ? ` (${quizExtraParts.join(", ")})` : "";
                cMetrics.textContent =
                  `Cartes : ${cs.cardsStudied}/${cs.cardsTotal} étudiées${cardExtra} · ` +
                  `QCM : ${cs.quizStudied}/${cs.quizTotal} étudiés${quizExtra}`;

                const cBarTotal = cs.cardsTotal + cs.quizTotal;
                const cBar = buildSegmentedBar({
                  segments: buildSrsSegments(cs.buckets),
                  total: cBarTotal,
                  ariaLabel: `Maîtrise de la notion ${cs.label} : ${cs.masteryPct} % (${cs.buckets.mastered} maîtrisés, ${cs.buckets.consolidating} en consolidation, ${cs.buckets.learning} en apprentissage, ${cs.buckets.new} nouveaux sur ${cBarTotal}).`,
                  showLegend: false,
                  compact: true,
                });

                li.append(cHead, cMetrics, cBar);
                ul.appendChild(li);
              }
              details.appendChild(ul);
              tBox.appendChild(details);
            }

            themeListEl.appendChild(tBox);
          }

          card.appendChild(themeListEl);
          subjectsList.appendChild(card);
        }
      }
    }

    // 4. Courbes SVG
    if (activityWrap) renderActivityChart(activityWrap, activity, nowMs);
    if (quizWrap) renderQuizChart(quizWrap, themeStats);

    // 5. Rappel sauvegarde & formulaires de gestion des données
    const hasAnyProgress = Object.keys(allProgress).length > 0;
    const lastExportTs = meta.last_export_at ? Date.parse(meta.last_export_at) : 0;
    const daysSinceExport = lastExportTs ? (nowMs - lastExportTs) / MS_PER_DAY : Infinity;

    if (lastExportMeta) {
      lastExportMeta.textContent = lastExportTs
        ? `Dernière sauvegarde exportée le ${formatFullFrDate(meta.last_export_at)}.`
        : "Aucune sauvegarde exportée depuis cet appareil pour le moment.";
    }
    if (reminderBanner) {
      if (hasAnyProgress && daysSinceExport > BACKUP_REMINDER_DAYS) {
        reminderBanner.hidden = false;
        reminderBanner.textContent = lastExportTs
          ? `Rappel : votre dernière sauvegarde date de plus de ${BACKUP_REMINDER_DAYS} jours. Pensez à exporter un nouveau fichier JSON pour protéger votre progression.`
          : "Conseil sauvegarde : votre progression est stockée uniquement dans ce navigateur. Pensez à exporter une sauvegarde JSON (notamment sur iPad / Safari).";
      } else {
        reminderBanner.hidden = true;
      }
    }

    populateResetDropdowns(allProgress);
    syncResetSelectorsUI();
  }

  // Export JSON v2
  if (exportBtn) {
    exportBtn.addEventListener("click", () => {
      const payload = buildBackupV2Payload();
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = "osarai-backup-v2.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(blobUrl);
      writeMeta({ last_export_at: payload.exported_at });
      renderDashboard();
      const msg = "Sauvegarde osarai-backup-v2.json téléchargée.";
      announce(msg);
      showToast(msg);
    });
  }

  // Import JSON (v1 ou v2) avec aperçu et choix Fusionner / Remplacer
  if (importBtn && importInput) {
    importBtn.addEventListener("click", () => {
      importInput.value = "";
      importInput.click();
    });

    importInput.addEventListener("change", async () => {
      const file = importInput.files && importInput.files[0];
      if (!file) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        const inspection = inspectBackupPayload(parsed);
        if (!inspection.valid) {
          announce(inspection.error);
          showToast(inspection.error);
          return;
        }
        pendingImport = inspection;

        if (importPreview) {
          importPreview.replaceChildren();
          const lines = [
            `Format détecté : ${inspection.schema}`,
            `Date d'exportation : ${formatFullFrDate(inspection.exported_at)}`,
            `Contenu : ${inspection.themesCount} thème(s), ${inspection.cardsCount} carte(s) étudiée(s), ${inspection.quizThemesCount} historique(s) QCM, ${inspection.flagsCount} signalement(s).`,
          ];
          for (const line of lines) {
            const p = document.createElement("p");
            p.textContent = line;
            importPreview.appendChild(p);
          }
        }
        const mergeRadio = document.getElementById("import-mode-merge");
        if (mergeRadio) mergeRadio.checked = true;

        if (importDialog && typeof importDialog.showModal === "function") {
          importDialog.showModal();
        } else if (importDialog) {
          importDialog.setAttribute("open", "");
        }
      } catch {
        const err = "Impossible de lire ce fichier JSON de sauvegarde.";
        announce(err);
        showToast(err);
      }
    });
  }

  if (importDialog) {
    importDialog.addEventListener("close", () => {
      const action = importDialog.returnValue;
      importDialog.returnValue = "";
      if (action !== "confirm" || !pendingImport) {
        pendingImport = null;
        return;
      }
      const mode =
        document.querySelector('input[name="import-mode"]:checked')?.value === "replace"
          ? "replace"
          : "merge";
      applyBackupPayload(pendingImport.normalized, mode);
      if (mode === "replace") {
        const metaScheme = document.querySelector('meta[name="color-scheme"]');
        const nextTheme = getStoredTheme();
        if (metaScheme) {
          metaScheme.content = nextTheme || "light dark";
        }
      }
      if (typeof requestPersist === "function") {
        requestPersist();
      }
      const msg =
        mode === "replace"
          ? "Sauvegarde restaurée (remplacement complet)."
          : "Sauvegarde fusionnée avec votre progression locale.";
      pendingImport = null;
      renderDashboard();
      announce(msg);
      showToast(msg);
    });
  }

  // Réinitialisation granulaire
  for (const radio of resetRadios) {
    radio.addEventListener("change", syncResetSelectorsUI);
  }

  if (openResetBtn && resetDialog) {
    openResetBtn.addEventListener("click", () => {
      const scope =
        document.querySelector('input[name="reset-scope"]:checked')?.value || "theme";

      if (scope === "theme") {
        const key = resetThemeSelect?.value;
        const label = resetThemeSelect?.selectedOptions?.[0]?.textContent || key;
        if (!key) {
          showToast("Aucun thème disponible à réinitialiser.");
          return;
        }
        pendingReset = { scope: "theme", key, label };
        if (resetConfirmMsg) {
          resetConfirmMsg.textContent =
            `Vous allez effacer toutes vos révisions SRS et scores QCM pour le thème « ${label} ». ` +
            "Cette action est irréversible sur cet appareil (pensez à exporter une sauvegarde avant si besoin).";
        }
      } else if (scope === "subject") {
        const val = resetSubjectSelect?.value || "";
        const [cycle, subject] = val.split(":");
        const label = resetSubjectSelect?.selectedOptions?.[0]?.textContent || val;
        if (!cycle || !subject) {
          showToast("Aucune matière disponible à réinitialiser.");
          return;
        }
        pendingReset = { scope: "subject", cycle, subject, label };
        if (resetConfirmMsg) {
          resetConfirmMsg.textContent =
            `Vous allez effacer la progression de tous les thèmes de « ${label} ». ` +
            "Cette action est irréversible sur cet appareil.";
        }
      } else {
        pendingReset = { scope: "all", label: "toute la progression locale" };
        if (resetConfirmMsg) {
          resetConfirmMsg.textContent =
            "Vous allez effacer toute votre progression SRS, votre historique QCM et votre journal d'activité sur cet appareil. " +
            "Cette action est irréversible.";
        }
      }

      if (typeof resetDialog.showModal === "function") {
        resetDialog.showModal();
      } else {
        resetDialog.setAttribute("open", "");
      }
    });

    resetDialog.addEventListener("close", () => {
      const action = resetDialog.returnValue;
      resetDialog.returnValue = "";
      if (action !== "confirm" || !pendingReset) {
        pendingReset = null;
        return;
      }
      if (pendingReset.scope === "theme") {
        resetThemeProgress(pendingReset.key);
      } else if (pendingReset.scope === "subject") {
        resetSubjectProgress(pendingReset.cycle, pendingReset.subject);
      } else {
        resetAllProgress();
      }
      const msg = `Progression réinitialisée : ${pendingReset.label}.`;
      pendingReset = null;
      renderDashboard();
      announce(msg);
      showToast(msg);
    });
  }

  window.addEventListener("osarai:grade-changed", renderDashboard);
  window.addEventListener("osarai:progress-changed", renderDashboard);
  window.addEventListener("osarai:flags-changed", renderDashboard);
  window.addEventListener("storage", renderDashboard);

  fetch(`${baseUrl}/catalog.json`)
    .then((resp) => {
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      return resp.json();
    })
    .then((data) => {
      catalog = data;
      renderDashboard();
    })
    .catch(() => {
      if (dueList) {
        dueList.replaceChildren();
        const err = document.createElement("p");
        err.className = "empty-state";
        err.textContent = "Impossible de charger le catalogue des thèmes (catalog.json).";
        dueList.appendChild(err);
      }
    });
}
