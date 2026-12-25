// Tableau de bord local `/progression/` : file SRS, maîtrise par notion, courbes SVG et gestion des données

import { isItemQuarantined } from "./feedback.js";
import { getMasteryBucket, isCardDue } from "./srs.js";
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
  let dueCount = 0;
  let cardWeightSum = 0;

  const conceptStatsMap = new Map();
  for (const c of theme.concepts || []) {
    conceptStatsMap.set(c.concept_id, {
      concept_id: c.concept_id,
      label: c.label,
      reperes_level: c.reperes_level,
      cardsTotal: 0,
      cardsStudied: 0,
      cardsMastered: 0,
      cardsDue: 0,
      cardWeightSum: 0,
      quizTotal: 0,
      quizAnswered: 0,
      quizCorrect: 0,
    });
  }

  for (const card of activeCards) {
    const st = cardsMap[card.item_id] || null;
    const b = getMasteryBucket(st, nowMs);
    buckets[b] += 1;
    const isDue = isCardDue(st, nowMs);
    if (isDue) dueCount += 1;

    const w = b === "mastered" ? 1 : b === "consolidating" ? 0.7 : b === "learning" ? 0.35 : 0;
    cardWeightSum += w;

    const cs = conceptStatsMap.get(card.concept_id);
    if (cs) {
      cs.cardsTotal += 1;
      if (b !== "new") cs.cardsStudied += 1;
      if (b === "mastered" || b === "consolidating") cs.cardsMastered += 1;
      if (isDue) cs.cardsDue += 1;
      cs.cardWeightSum += w;
    }
  }

  let quizAnsweredItems = 0;
  let quizCorrectAttempts = 0;
  let quizTotalAttempts = 0;
  const quizItemsMap = quizEntry?.items || {};

  for (const q of activeQuizzes) {
    const qRec = quizItemsMap[q.item_id];
    const cs = conceptStatsMap.get(q.concept_id);
    if (cs) cs.quizTotal += 1;
    if (qRec && qRec.attempts > 0) {
      quizAnsweredItems += 1;
      quizTotalAttempts += qRec.attempts;
      quizCorrectAttempts += qRec.correct;
      if (cs) {
        cs.quizAnswered += 1;
        cs.quizCorrect += qRec.last_ok ? 1 : 0;
      }
    }
  }

  let quizPct = null;
  if (quizTotalAttempts > 0) {
    quizPct = Math.round((quizCorrectAttempts / quizTotalAttempts) * 100);
  } else if (quizEntry && quizEntry.total > 0) {
    quizPct = Math.round((quizEntry.best_score / quizEntry.total) * 100);
  }

  const cardsTotal = activeCards.length;
  const cardsStudied = cardsTotal - buckets.new;
  const cardPct = cardsTotal > 0 ? Math.round((cardWeightSum / cardsTotal) * 100) : 0;

  let masteryPct = 0;
  if (cardsStudied > 0 && quizPct !== null) {
    masteryPct = Math.round(cardPct * 0.6 + quizPct * 0.4);
  } else if (cardsStudied > 0) {
    masteryPct = cardPct;
  } else if (quizPct !== null) {
    masteryPct = quizPct;
  }

  const concepts = [...conceptStatsMap.values()].map((cs) => {
    const cCardPct = cs.cardsTotal > 0 ? (cs.cardWeightSum / cs.cardsTotal) * 100 : 0;
    const cQuizPct = cs.quizAnswered > 0 ? (cs.quizCorrect / cs.quizAnswered) * 100 : null;
    let cMastery = 0;
    if (cs.cardsStudied > 0 && cQuizPct !== null) {
      cMastery = Math.round(cCardPct * 0.6 + cQuizPct * 0.4);
    } else if (cs.cardsStudied > 0) {
      cMastery = Math.round(cCardPct);
    } else if (cQuizPct !== null) {
      cMastery = Math.round(cQuizPct);
    }
    return { ...cs, masteryPct: cMastery };
  });

  return {
    theme,
    cardsTotal,
    cardsStudied,
    buckets,
    dueCount,
    quizTotal: activeQuizzes.length,
    quizAnsweredItems,
    quizCorrectAttempts,
    quizTotalAttempts,
    quizPct,
    bestScore: quizEntry?.best_score ?? null,
    bestTotal: quizEntry?.total ?? null,
    attempts: Array.isArray(quizEntry?.attempts) ? quizEntry.attempts : [],
    masteryPct,
    concepts,
  };
}

function buildSegmentedBar(buckets, total, ariaLabel) {
  const wrap = document.createElement("div");
  wrap.className = "mastery-bar-wrap";

  const bar = document.createElement("div");
  bar.className = "mastery-bar";
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", ariaLabel);

  const safeTotal = Math.max(1, total);
  const segs = [
    { key: "mastered", count: buckets.mastered },
    { key: "consolidating", count: buckets.consolidating },
    { key: "learning", count: buckets.learning },
    { key: "new", count: buckets.new },
  ];

  for (const s of segs) {
    if (s.count <= 0) continue;
    const el = document.createElement("span");
    el.className = `mastery-seg mastery-seg--${s.key}`;
    el.style.width = `${(s.count / safeTotal) * 100}%`;
    bar.appendChild(el);
  }

  const legend = document.createElement("ul");
  legend.className = "mastery-legend";
  const labels = [
    { key: "mastered", text: `Maîtrisées : ${buckets.mastered}` },
    { key: "consolidating", text: `En consolidation : ${buckets.consolidating}` },
    { key: "learning", text: `En apprentissage : ${buckets.learning}` },
    { key: "new", text: `Nouvelles : ${buckets.new}` },
  ];
  for (const item of labels) {
    const li = document.createElement("li");
    li.className = `mastery-legend-item mastery-legend-item--${item.key}`;
    const dot = document.createElement("span");
    dot.className = `mastery-dot mastery-dot--${item.key}`;
    dot.setAttribute("aria-hidden", "true");
    const txt = document.createElement("span");
    txt.textContent = item.text;
    li.append(dot, txt);
    legend.appendChild(li);
  }

  wrap.append(bar, legend);
  return wrap;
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
    const totalDueAllGrades = allThemeStats.reduce((acc, s) => acc + s.dueCount, 0);

    // 1. File « À réviser aujourd'hui »
    const dueStats = themeStats
      .filter((s) => s.dueCount > 0)
      .sort((a, b) => b.dueCount - a.dueCount);
    const scopedDueTotal = dueStats.reduce((acc, s) => acc + s.dueCount, 0);

    if (duePill) {
      duePill.textContent =
        scopedDueTotal > 1 ? `${scopedDueTotal} cartes dues` : `${scopedDueTotal} carte due`;
    }

    if (dueList) {
      dueList.replaceChildren();
      if (dueStats.length === 0) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        const p = document.createElement("p");
        p.textContent =
          totalDueAllGrades > 0
            ? `Aucune carte due pour ce niveau (${totalDueAllGrades} carte(s) due(s) dans d'autres niveaux — changez le sélecteur Niveau en haut).`
            : "Aucune carte due pour aujourd'hui ! Ouvrez un chapitre pour démarrer une séance de cartes mémoire en répétition espacée.";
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

          const sub = document.createElement("p");
          sub.className = "due-row-meta";
          sub.textContent =
            `${st.dueCount} carte${st.dueCount > 1 ? "s" : ""} à réviser · ` +
            `Maîtrise du chapitre : ${st.masteryPct} %`;

          info.append(tag, title, sub);

          const cta = document.createElement("a");
          cta.href = `${baseUrl}${st.theme.url}?tab=flashcards&filter=due`;
          cta.className = "btn btn-primary";
          cta.textContent = `Réviser (${st.dueCount})`;

          row.append(info, cta);
          dueList.appendChild(row);
        }
      }
    }

    // 2. KPI Grid
    const totalCards = themeStats.reduce((a, s) => a + s.cardsTotal, 0);
    const totalMastered = themeStats.reduce((a, s) => a + s.buckets.mastered, 0);
    const totalSolid = themeStats.reduce(
      (a, s) => a + s.buckets.mastered + s.buckets.consolidating,
      0
    );
    const totalStudied = themeStats.reduce((a, s) => a + s.cardsStudied, 0);

    const quizCorrectSum = themeStats.reduce((a, s) => a + s.quizCorrectAttempts, 0);
    const quizAttemptsSum = themeStats.reduce((a, s) => a + s.quizTotalAttempts, 0);
    let globalQuizText = "—";
    let globalQuizSub = "Aucun QCM répondu";
    if (quizAttemptsSum > 0) {
      globalQuizText = `${Math.round((quizCorrectSum / quizAttemptsSum) * 100)} %`;
      globalQuizSub = `${quizCorrectSum} / ${quizAttemptsSum} bonne(s) réponse(s)`;
    } else {
      const migratedQuizzes = themeStats.filter((s) => s.quizPct !== null);
      if (migratedQuizzes.length > 0) {
        const avg = Math.round(
          migratedQuizzes.reduce((a, s) => a + s.quizPct, 0) / migratedQuizzes.length
        );
        globalQuizText = `${avg} %`;
        globalQuizSub = `Moyenne sur ${migratedQuizzes.length} thème(s)`;
      }
    }

    let actions7d = 0;
    let activeDays7d = 0;
    for (let offset = 0; offset < 7; offset += 1) {
      const key = toLocalDateKey(nowMs - offset * MS_PER_DAY);
      const dayEntry = activity.days[key];
      const count = dayEntry ? dayEntry.cards_reviewed + dayEntry.quiz_answered : 0;
      if (count > 0) {
        actions7d += count;
        activeDays7d += 1;
      }
    }

    if (kpiGrid) {
      kpiGrid.replaceChildren();
      const kpis = [
        {
          label: "À réviser aujourd'hui",
          value: String(scopedDueTotal),
          sub: `${dueStats.length} thème(s) concerné(s)`,
        },
        {
          label: "Cartes consolidées",
          value: `${totalSolid} / ${totalCards}`,
          sub: `${totalMastered} maîtrisée(s) · ${totalStudied} étudiée(s)`,
        },
        {
          label: "Réussite moyenne QCM",
          value: globalQuizText,
          sub: globalQuizSub,
        },
        {
          label: "Activité (7 derniers jours)",
          value: `${actions7d}`,
          sub: `${activeDays7d} jour(s) actif(s) cette semaine`,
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

        const sub = document.createElement("p");
        sub.className = "kpi-sub";
        sub.textContent = kpi.sub;

        card.append(lbl, val, sub);
        kpiGrid.appendChild(card);
      }
    }

    // 3. Maîtrise par matière, thème et notion clé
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
          const aStarted = aThemes.some((s) => s.cardsStudied > 0 || s.quizPct !== null) ? 1 : 0;
          const bStarted = bThemes.some((s) => s.cardsStudied > 0 || s.quizPct !== null) ? 1 : 0;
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
          let subjCardsTotal = 0;
          let subjDueTotal = 0;
          for (const st of subjThemes) {
            subjCardsTotal += st.cardsTotal;
            subjDueTotal += st.dueCount;
            subjBuckets.new += st.buckets.new;
            subjBuckets.learning += st.buckets.learning;
            subjBuckets.consolidating += st.buckets.consolidating;
            subjBuckets.mastered += st.buckets.mastered;
          }

          const subjMasteryPct =
            subjThemes.length > 0
              ? Math.round(
                  subjThemes.reduce((acc, s) => acc + s.masteryPct, 0) / subjThemes.length
                )
              : 0;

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
            subjDueTotal > 0 ? ` · ${subjDueTotal} due(s)` : ""
          }`;

          head.append(h3, metaSpan);
          card.appendChild(head);

          if (subjThemes.length === 0) {
            const note = document.createElement("p");
            note.className = "section-note";
            note.textContent = "Aucun chapitre publié pour cette matière dans ce niveau pour l'instant.";
            card.appendChild(note);
            subjectsList.appendChild(card);
            continue;
          }

          const progId = `prog-${subj.cycle}-${subj.subject}`;
          const progWrap = document.createElement("div");
          progWrap.className = "native-progress-row";
          const progLabel = document.createElement("label");
          progLabel.setAttribute("for", progId);
          progLabel.textContent = `Maîtrise globale ${subj.subject_label} : ${subjMasteryPct} %`;
          const progEl = document.createElement("progress");
          progEl.id = progId;
          progEl.className = "mastery-progress";
          progEl.max = 100;
          progEl.value = subjMasteryPct;
          progWrap.append(progLabel, progEl);
          card.appendChild(progWrap);

          card.appendChild(
            buildSegmentedBar(
              subjBuckets,
              subjCardsTotal,
              `Répartition des ${subjCardsTotal} cartes en ${subj.subject_label} : ${subjBuckets.mastered} maîtrisées, ${subjBuckets.consolidating} en consolidation, ${subjBuckets.learning} en apprentissage, ${subjBuckets.new} nouvelles.`
            )
          );

          const themeListEl = document.createElement("div");
          themeListEl.className = "mastery-theme-list";

          for (const st of subjThemes) {
            const tBox = document.createElement("div");
            tBox.className = "mastery-theme-row";

            const tTop = document.createElement("div");
            tTop.className = "mastery-theme-top";

            const tLink = document.createElement("a");
            tLink.href = `${baseUrl}${st.theme.url}`;
            tLink.className = "mastery-theme-link";
            tLink.textContent = st.theme.title;

            const tBadges = document.createElement("div");
            tBadges.className = "mastery-theme-badges";

            const scoreTag = document.createElement("span");
            scoreTag.className = "mastery-pct-tag";
            scoreTag.textContent = `Maîtrise : ${st.masteryPct} %`;
            tBadges.appendChild(scoreTag);

            if (st.quizPct !== null) {
              const qTag = document.createElement("span");
              qTag.className = "mastery-quiz-tag";
              qTag.textContent = `QCM : ${st.quizPct} %`;
              tBadges.appendChild(qTag);
            }

            if (st.dueCount > 0) {
              const dueLink = document.createElement("a");
              dueLink.href = `${baseUrl}${st.theme.url}?tab=flashcards&filter=due`;
              dueLink.className = "due-inline-link";
              dueLink.textContent = `${st.dueCount} à réviser`;
              tBadges.appendChild(dueLink);
            }

            tTop.append(tLink, tBadges);
            tBox.appendChild(tTop);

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

                const cName = document.createElement("span");
                cName.className = "concept-name";
                cName.textContent = cs.label;

                const cMetrics = document.createElement("span");
                cMetrics.className = "concept-metrics";
                const quizTxt =
                  cs.quizAnswered > 0
                    ? ` · QCM ${cs.quizCorrect}/${cs.quizAnswered}`
                    : "";
                const dueTxt = cs.cardsDue > 0 ? ` · ${cs.cardsDue} due(s)` : "";
                cMetrics.textContent =
                  `Cartes ${cs.cardsMastered}/${cs.cardsTotal} consolidées${quizTxt}${dueTxt} (${cs.masteryPct} %)`;

                const cProg = document.createElement("progress");
                cProg.className = "mastery-progress mastery-progress--sm";
                cProg.max = 100;
                cProg.value = cs.masteryPct;
                cProg.setAttribute("aria-label", `Maîtrise de la notion ${cs.label} : ${cs.masteryPct} %`);

                li.append(cName, cMetrics, cProg);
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
