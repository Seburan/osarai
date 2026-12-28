// Îlot interactif de Quiz QCM (FSRS-5 automatique, séries courtes de 10, Par notion / Aléatoire, saut S et flèches SVG)

import { isItemQuarantined } from "./feedback.js";
import {
  buildAssetFigure,
  buildConceptRankMap,
  hasOpenOverlay,
  scrollStudyTop,
  shuffleCopy,
  sortByConceptOrder,
} from "./flashcards.js";
import { formatIntervalFr, isCardDueNowOrLearnAhead, reviewCard } from "./srs.js";

const GRADE_ORDER = { "6eme": 0, "5eme": 1, "4eme": 2, "3eme": 3, "cycle-4": 3, all: 3 };
const GRADE_LABELS = {
  "6eme": "6ème",
  "5eme": "5ème",
  "4eme": "4ème",
  "3eme": "3ème",
  "cycle-4": "3ème (Cycle 4)",
  all: "3ème (Collège)",
};
const DIFFICULTY_LABELS = { facile: "Facile", moyen: "Moyen", difficile: "Difficile" };
const SRS_BATCH_SIZE = 10;

export function initQuiz({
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
  const panel = document.getElementById("panel-quiz");
  const stage = document.getElementById("quiz-stage");
  const modeBanner = document.getElementById("quiz-mode-banner");
  const progressLabel = document.getElementById("quiz-progress-label");
  const modeButtons = Array.from(document.querySelectorAll("[data-quiz-mode]"));
  const dueCountEl = document.getElementById("quiz-due-count");
  const difficultyGroup = document.getElementById("quiz-difficulty-group");
  const difficultyButtons = Array.from(document.querySelectorAll("[data-quiz-difficulty]"));
  const orderGroup = document.getElementById("quiz-order-group");
  const orderButtons = Array.from(document.querySelectorAll("[data-quiz-order]"));
  const allLevelsWrap = document.getElementById("quiz-all-levels-wrap");
  const allLevelsToggle = document.getElementById("quiz-all-levels-toggle");
  const gradeBanner = document.getElementById("quiz-grade-banner");

  if (!stage || !themeData || !Array.isArray(themeData.quiz)) return;

  const conceptRankMap = buildConceptRankMap(themeData.concepts);
  const urlMode = new URLSearchParams(window.location.search).get("mode");
  let activeMode = urlMode === "all" ? "all" : "due";
  let activeDifficulty = "all";
  let freeOrder = "concept"; // "concept" | "random"
  let includeAllLevels = true;
  if (allLevelsToggle) {
    allLevelsToggle.checked = true;
  }

  let subsetMode = "none"; // "none" | "missed" | "skipped"
  let sessionQuestions = [];
  let choiceOrders = new Map();
  let qIndex = 0;
  let selectedChoice = null;
  let lastSrsFeedback = "";
  let score = 0;
  let sessionMissedIds = [];
  let sessionAnsweredIds = [];
  let sessionSkippedIds = [];
  let pendingSpaceNext = false;

  function syncToolbarUI() {
    for (const b of modeButtons) {
      const selected = (b.dataset.quizMode || "due") === activeMode;
      b.setAttribute("aria-pressed", selected ? "true" : "false");
    }
    const isFree = activeMode === "all";
    if (difficultyGroup) difficultyGroup.hidden = !isFree;
    if (orderGroup) orderGroup.hidden = !isFree;

    for (const b of difficultyButtons) {
      const selected = (b.dataset.quizDifficulty || "all") === activeDifficulty;
      b.setAttribute("aria-pressed", selected ? "true" : "false");
    }
    for (const b of orderButtons) {
      const selected = (b.dataset.quizOrder || "concept") === freeOrder;
      b.setAttribute("aria-pressed", selected ? "true" : "false");
    }
  }

  function getGradePool() {
    const grade = getGrade();
    const maxOrder = GRADE_ORDER[grade] ?? 1;
    const available = themeData.quiz.filter(
      (q) => !isItemQuarantined(q.item_id, q.content_hash)
    );

    const higherCount = available.filter(
      (q) => (GRADE_ORDER[q.reperes_level] ?? 1) > maxOrder
    ).length;

    if (allLevelsWrap) {
      allLevelsWrap.hidden = higherCount === 0;
    }
    if (gradeBanner) {
      if (higherCount > 0 && !includeAllLevels) {
        gradeBanner.hidden = false;
        gradeBanner.textContent =
          `QCM filtré cumulativement jusqu'en ${GRADE_LABELS[grade] || grade} ` +
          `(${higherCount} question(s) de niveau supérieur masquée(s)).`;
      } else {
        gradeBanner.hidden = true;
      }
    }

    return includeAllLevels
      ? available
      : available.filter((q) => (GRADE_ORDER[q.reperes_level] ?? 1) <= maxOrder);
  }

  function getDueAndUnseen(gradePool, nowMs = Date.now()) {
    const itemsMap = readThemeProgress().quiz?.items || {};
    const dueList = gradePool
      .filter((q) => {
        const rec = itemsMap[q.item_id];
        return Boolean(rec && rec.attempts > 0 && rec.srs && isCardDueNowOrLearnAhead(rec.srs, nowMs));
      })
      .sort((a, b) => {
        const sa = itemsMap[a.item_id]?.srs;
        const sb = itemsMap[b.item_id]?.srs;
        return (Date.parse(sa?.due || "") || 0) - (Date.parse(sb?.due || "") || 0);
      });
    const unseenList = gradePool.filter((q) => {
      const rec = itemsMap[q.item_id];
      return !rec || rec.attempts === 0;
    });
    if (dueCountEl) {
      dueCountEl.textContent = `(${dueList.length})`;
    }
    return { dueList, unseenList };
  }

  function assignChoiceOrders(questions, shuffleChoices) {
    choiceOrders = new Map();
    for (const q of questions) {
      choiceOrders.set(q.item_id, shuffleChoices ? shuffleCopy([0, 1, 2, 3]) : [0, 1, 2, 3]);
    }
  }

  function startSession({ mode = "none", subsetIds = null, shouldScrollTop = false } = {}) {
    subsetMode = mode;
    const gradePool = getGradePool();
    const { dueList, unseenList } = getDueAndUnseen(gradePool);

    if (mode !== "none" && Array.isArray(subsetIds) && subsetIds.length > 0) {
      const targetSet = new Set(subsetIds);
      const subset = gradePool.filter((q) => targetSet.has(q.item_id));
      sessionQuestions = activeMode === "due" || freeOrder === "random" ? shuffleCopy(subset) : subset;
      assignChoiceOrders(sessionQuestions, true);
    } else if (activeMode === "due") {
      const picked = dueList.slice(0, SRS_BATCH_SIZE);
      if (picked.length < SRS_BATCH_SIZE && unseenList.length > 0) {
        const remainingSlots = SRS_BATCH_SIZE - picked.length;
        picked.push(...shuffleCopy(unseenList).slice(0, remainingSlots));
      }
      sessionQuestions = picked;
      assignChoiceOrders(sessionQuestions, true);
    } else {
      let filtered = gradePool;
      if (activeDifficulty !== "all") {
        filtered = gradePool.filter((q) => q.difficulty === activeDifficulty);
      }
      if (freeOrder === "random") {
        sessionQuestions = shuffleCopy(filtered);
      } else {
        sessionQuestions = sortByConceptOrder(filtered, conceptRankMap);
      }
      // Toujours mélanger uniformément les 4 choix de réponse dans tous les modes QCM
      assignChoiceOrders(sessionQuestions, true);
    }

    qIndex = 0;
    selectedChoice = null;
    lastSrsFeedback = "";
    score = 0;
    sessionMissedIds = [];
    sessionAnsweredIds = [];
    sessionSkippedIds = [];
    syncToolbarUI();
    render(shouldScrollTop);
  }

  function recordQuestionOutcome(itemId, isCorrect) {
    const nowMs = Date.now();
    const nowIso = new Date(nowMs).toISOString();
    const progress = readThemeProgress();
    const prevQuiz = progress.quiz || {
      best_score: 0,
      total: 0,
      missed_ids: [],
      updated_at: nowIso,
      items: {},
      attempts: [],
    };
    const items = { ...(prevQuiz.items || {}) };
    const prevEntry = items[itemId] || {
      attempts: 0,
      correct: 0,
      last_ok: false,
      updated_at: nowIso,
      srs: null,
    };

    const rating = isCorrect ? 3 : 1;
    const nextSrsFull = reviewCard(prevEntry.srs, rating, nowMs);
    const intervalLabel = formatIntervalFr(nextSrsFull.interval_days);
    const { interval_days: _ignored, ...persistedSrs } = nextSrsFull;

    items[itemId] = {
      attempts: prevEntry.attempts + 1,
      correct: prevEntry.correct + (isCorrect ? 1 : 0),
      last_ok: Boolean(isCorrect),
      updated_at: nowIso,
      srs: persistedSrs,
    };

    const nextMissed = Array.isArray(prevQuiz.missed_ids) ? [...prevQuiz.missed_ids] : [];
    const missIdx = nextMissed.indexOf(itemId);
    if (!isCorrect && missIdx === -1) {
      nextMissed.push(itemId);
    } else if (isCorrect && missIdx !== -1) {
      nextMissed.splice(missIdx, 1);
    }

    progress.quiz = {
      ...prevQuiz,
      missed_ids: nextMissed,
      updated_at: nowIso,
      items,
      attempts: Array.isArray(prevQuiz.attempts) ? prevQuiz.attempts : [],
    };
    writeThemeProgress(progress);
    if (typeof recordActivity === "function") {
      recordActivity({ quizDelta: 1, themeKey }, nowMs);
    }
    if (typeof requestPersist === "function") {
      requestPersist();
    }

    return {
      isCorrect,
      intervalLabel,
    };
  }

  function saveCompletedQuiz(totalCount) {
    const skippedCount = sessionSkippedIds.length;
    const answeredCount = totalCount - skippedCount;
    if (answeredCount <= 0) {
      return;
    }

    const nowIso = new Date().toISOString();
    const progress = readThemeProgress();
    const prevQuiz = progress.quiz || null;
    const isFullDifficultyRun =
      activeMode === "all" && subsetMode === "none" && activeDifficulty === "all";

    let nextMissedIds = [...sessionMissedIds];
    if (
      (!isFullDifficultyRun || skippedCount > 0) &&
      prevQuiz &&
      Array.isArray(prevQuiz.missed_ids)
    ) {
      const answeredSet = new Set(sessionAnsweredIds);
      const missedNowSet = new Set(sessionMissedIds);
      const keptPrevious = prevQuiz.missed_ids.filter(
        (id) => !answeredSet.has(id) || missedNowSet.has(id)
      );
      for (const id of sessionMissedIds) {
        if (!keptPrevious.includes(id)) {
          keptPrevious.push(id);
        }
      }
      nextMissedIds = keptPrevious;
    }

    const prevAttempts = Array.isArray(prevQuiz?.attempts) ? [...prevQuiz.attempts] : [];
    prevAttempts.push({
      date: nowIso,
      score,
      answered: answeredCount,
      total: totalCount,
      mode:
        subsetMode !== "none"
          ? subsetMode
          : activeMode === "due"
            ? "srs"
            : activeDifficulty,
    });

    progress.quiz = {
      best_score: isFullDifficultyRun
        ? Math.max(prevQuiz?.best_score ?? 0, score)
        : (prevQuiz?.best_score ?? score),
      total: isFullDifficultyRun ? totalCount : (prevQuiz?.total || totalCount),
      missed_ids: nextMissedIds,
      updated_at: nowIso,
      items: prevQuiz?.items && typeof prevQuiz.items === "object" ? prevQuiz.items : {},
      attempts: prevAttempts.slice(-20),
    };
    writeThemeProgress(progress);
    if (typeof requestPersist === "function") {
      requestPersist();
    }
  }

  function appendPausedBannerIfNeeded() {
    if (!readThemeProgress().srs_paused) return;
    const pauseBar = document.createElement("div");
    pauseBar.className = "paused-theme-banner";
    const txt = document.createElement("span");
    txt.textContent =
      "Les rappels SRS de ce chapitre sont en pause (contrôle passé). Vous pouvez vous entraîner librement ou réactiver les rappels.";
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

  function renderSummaryScreen(totalCount, shouldScrollTop = false) {
    const skippedCount = sessionSkippedIds.length;
    const answeredCount = Math.max(0, totalCount - skippedCount);

    saveCompletedQuiz(totalCount);
    const gradePool = getGradePool();
    const { dueList, unseenList } = getDueAndUnseen(gradePool);
    stage.replaceChildren();
    appendPausedBannerIfNeeded();

    if (progressLabel) {
      if (answeredCount > 0) {
        const skipSuffix = skippedCount > 0 ? ` · ${skippedCount} passée(s)` : "";
        progressLabel.textContent = `Série terminée : ${score} / ${answeredCount} répondue(s)${skipSuffix}`;
      } else {
        progressLabel.textContent = `Série terminée : ${skippedCount} question(s) passée(s)`;
      }
    }

    const box = document.createElement("div");
    box.className = "quiz-box";

    const heading = document.createElement("h3");
    heading.textContent =
      answeredCount > 0
        ? `Résultat : ${score} bonne(s) réponse(s) sur ${answeredCount} question(s) répondue(s)`
        : `Aucune question répondue (${skippedCount} question(s) passée(s))`;
    box.appendChild(heading);

    const sub = document.createElement("p");
    if (answeredCount === 0) {
      sub.textContent =
        "Toutes les questions de cette série ont été passées car non encore vues en cours.";
    } else if (sessionMissedIds.length === 0) {
      sub.textContent =
        skippedCount > 0
          ? "Bravo ! Toutes les questions auxquelles vous avez répondu sont réussies."
          : "Bravo ! Toutes les questions de cette série ont été réussies.";
    } else {
      sub.textContent = `Il reste ${sessionMissedIds.length} question(s) à consolider (elles reviendront en priorité dans « À réviser (SRS) »).`;
    }
    box.appendChild(sub);

    if (skippedCount > 0 && answeredCount > 0) {
      const skippedNote = document.createElement("p");
      skippedNote.className = "quiz-skipped-note";
      skippedNote.textContent =
        `${skippedCount} question(s) passée(s) (non vues en cours — non comptabilisées comme erreurs).`;
      box.appendChild(skippedNote);
    }

    const actions = document.createElement("div");
    actions.className = "study-actions-group";

    if (sessionMissedIds.length > 0) {
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "btn btn-amber";
      retryBtn.textContent = `Relancer mes erreurs (${sessionMissedIds.length})`;
      retryBtn.addEventListener("click", () => {
        startSession({ mode: "missed", subsetIds: [...sessionMissedIds], shouldScrollTop: true });
      });
      actions.appendChild(retryBtn);
    }

    if (activeMode === "due") {
      const remainingTotal = dueList.length + unseenList.length;
      if (remainingTotal > 0) {
        const nextCount = Math.min(SRS_BATCH_SIZE, remainingTotal);
        const nextSeriesBtn = document.createElement("button");
        nextSeriesBtn.type = "button";
        nextSeriesBtn.className = "btn btn-primary";
        nextSeriesBtn.textContent = `Série suivante (${nextCount} question${nextCount > 1 ? "s" : ""})`;
        nextSeriesBtn.addEventListener("click", () => {
          startSession({ mode: "none", shouldScrollTop: true });
        });
        actions.appendChild(nextSeriesBtn);
      }

      const freeBtn = document.createElement("button");
      freeBtn.type = "button";
      freeBtn.className = "btn btn-outline";
      freeBtn.textContent = "Entraînement libre (toutes)";
      freeBtn.addEventListener("click", () => {
        activeMode = "all";
        startSession({ mode: "none", shouldScrollTop: true });
      });
      actions.appendChild(freeBtn);

      const progLink = document.createElement("a");
      progLink.href = `${baseUrl}/progression/`;
      progLink.className = "btn btn-subtle";
      progLink.textContent = "Voir ma progression";
      actions.appendChild(progLink);
    } else {
      if (skippedCount > 0) {
        const viewSkippedBtn = document.createElement("button");
        viewSkippedBtn.type = "button";
        viewSkippedBtn.className = "btn btn-subtle";
        viewSkippedBtn.textContent = `Voir les questions passées (${skippedCount})`;
        viewSkippedBtn.addEventListener("click", () => {
          startSession({ mode: "skipped", subsetIds: [...sessionSkippedIds], shouldScrollTop: true });
        });
        actions.appendChild(viewSkippedBtn);
      }

      const restartBtn = document.createElement("button");
      restartBtn.type = "button";
      restartBtn.className = "btn btn-primary";
      restartBtn.textContent = "Recommencer tout le QCM";
      restartBtn.addEventListener("click", () => {
        startSession({ mode: "none", shouldScrollTop: true });
      });
      actions.appendChild(restartBtn);
    }

    box.appendChild(actions);
    stage.appendChild(box);
    if (shouldScrollTop) {
      scrollStudyTop(box);
    }
  }

  function skipCurrentQuestion() {
    if (sessionQuestions.length === 0 || qIndex >= sessionQuestions.length || selectedChoice !== null) {
      return;
    }
    const q = sessionQuestions[qIndex];
    if (!sessionSkippedIds.includes(q.item_id)) {
      sessionSkippedIds.push(q.item_id);
    }
    qIndex += 1;
    render(true);
  }

  function render(shouldScrollTop = false) {
    const gradePool = getGradePool();
    getDueAndUnseen(gradePool);
    stage.replaceChildren();
    appendPausedBannerIfNeeded();

    if (modeBanner) {
      modeBanner.hidden = false;
      if (activeMode === "due") {
        modeBanner.textContent =
          "Mode Révision espacée (SRS) : séries de 10 questions max — priorité aux erreurs et questions dues, puis questions non encore testées (choix mélangés).";
      } else {
        modeBanner.textContent =
          freeOrder === "random"
            ? "Mode Entraînement libre (veille de contrôle · ordre aléatoire, choix mélangés) : réussir une question en avance ne raccourcit jamais votre planning long terme."
            : "Mode Entraînement libre (veille de contrôle · par notion, choix mélangés) : réussir une question en avance ne raccourcit jamais votre planning long terme.";
      }
    }

    if (sessionQuestions.length === 0) {
      if (progressLabel) progressLabel.textContent = "";
      const emptyBox = document.createElement("div");
      emptyBox.className = "empty-state";

      const p = document.createElement("p");
      if (activeMode === "due") {
        p.textContent =
          "Bravo ! Toutes les questions QCM de ce chapitre sont à jour pour aujourd'hui.";
      } else if (activeDifficulty !== "all") {
        p.textContent = `Aucune question QCM de difficulté « ${DIFFICULTY_LABELS[activeDifficulty] || activeDifficulty} » pour ce niveau.`;
      } else {
        p.textContent = "Aucune question QCM disponible pour ce niveau.";
      }
      emptyBox.appendChild(p);

      if (activeMode === "due") {
        const actions = document.createElement("div");
        actions.className = "study-actions-group";

        const freeBtn = document.createElement("button");
        freeBtn.type = "button";
        freeBtn.className = "btn btn-primary";
        freeBtn.textContent = "Entraînement libre (toutes les questions)";
        freeBtn.addEventListener("click", () => {
          activeMode = "all";
          startSession({ mode: "none", shouldScrollTop: true });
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
      return;
    }

    if (qIndex >= sessionQuestions.length) {
      renderSummaryScreen(sessionQuestions.length, shouldScrollTop);
      return;
    }

    const q = sessionQuestions[qIndex];
    const choiceOrder = choiceOrders.get(q.item_id) || [0, 1, 2, 3];
    const effectiveAnswerIndex = choiceOrder.indexOf(q.answer_index);
    const answered = selectedChoice !== null;

    if (progressLabel) {
      const modePrefix =
        subsetMode === "missed"
          ? "Révision de vos erreurs · "
          : subsetMode === "skipped"
            ? "Questions passées · "
            : activeMode === "due"
              ? "Série SRS · "
              : "";
      progressLabel.textContent = `${modePrefix}Question ${qIndex + 1} / ${sessionQuestions.length}`;
    }

    const box = document.createElement("div");
    box.className = "quiz-box";

    const metaBar = document.createElement("div");
    metaBar.className = "study-meta-bar";
    const diffSpan = document.createElement("span");
    const diffLabel = DIFFICULTY_LABELS[q.difficulty] || q.difficulty;
    diffSpan.textContent =
      `Difficulté : ${diffLabel} · ${GRADE_LABELS[q.reperes_level] || q.reperes_level}`;
    const scoreSpan = document.createElement("span");
    const skipBadge =
      sessionSkippedIds.length > 0 ? ` · Passées : ${sessionSkippedIds.length}` : "";
    scoreSpan.textContent = `Score en cours : ${score}${skipBadge}`;
    metaBar.append(diffSpan, scoreSpan);
    box.appendChild(metaBar);

    const asset = q.asset_id ? themeData.assets?.[q.asset_id] : null;
    if (asset && q.asset_role === "front_occluded") {
      const { figure } = buildAssetFigure(asset, "front_occluded", q.occlusions, answered);
      box.appendChild(figure);
    }

    const promptDiv = document.createElement("div");
    promptDiv.className = "quiz-prompt";
    promptDiv.innerHTML = q.question_html;
    box.appendChild(promptDiv);

    const choicesGrid = document.createElement("div");
    choicesGrid.className = "choices-grid";

    function selectChoice(idx) {
      if (selectedChoice !== null) return;
      selectedChoice = idx;
      if (!sessionAnsweredIds.includes(q.item_id)) {
        sessionAnsweredIds.push(q.item_id);
      }
      const isCorrect = idx === effectiveAnswerIndex;
      if (isCorrect) {
        score += 1;
      } else if (!sessionMissedIds.includes(q.item_id)) {
        sessionMissedIds.push(q.item_id);
      }
      const { intervalLabel } = recordQuestionOutcome(q.item_id, isCorrect);
      lastSrsFeedback = isCorrect
        ? `Bien retenu — prochaine révision QCM planifiée dans ${intervalLabel}.`
        : `À retravailler — cette question reviendra en priorité (${intervalLabel}).`;
      render(false);
    }

    choiceOrder.forEach((origIdx, idx) => {
      const choiceHtml = q.choices_html[origIdx];
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "choice-btn";
      btn.disabled = answered;

      const keySpan = document.createElement("span");
      keySpan.className = "choice-key";
      keySpan.setAttribute("aria-hidden", "true");
      keySpan.textContent = `${idx + 1}.`;

      const textSpan = document.createElement("span");
      textSpan.className = "choice-text";
      // Contenu pré-rendu au build par markdown-it-py (html=False)
      textSpan.innerHTML = choiceHtml;

      if (answered && idx === effectiveAnswerIndex) {
        btn.classList.add("is-correct");
        const iconSpan = document.createElement("span");
        iconSpan.className = "choice-verdict";
        iconSpan.setAttribute("aria-hidden", "true");
        iconSpan.textContent = "✓";
        const srSpan = document.createElement("span");
        srSpan.className = "sr-only";
        srSpan.textContent = " — Bonne réponse";
        btn.append(iconSpan, textSpan, srSpan);
      } else if (answered && idx === selectedChoice) {
        btn.classList.add("is-wrong");
        const iconSpan = document.createElement("span");
        iconSpan.className = "choice-verdict";
        iconSpan.setAttribute("aria-hidden", "true");
        iconSpan.textContent = "✗";
        const srSpan = document.createElement("span");
        srSpan.className = "sr-only";
        srSpan.textContent = " — Réponse choisie (incorrecte)";
        btn.append(iconSpan, textSpan, srSpan);
      } else {
        btn.append(keySpan, textSpan);
      }

      btn.addEventListener("click", () => selectChoice(idx));
      choicesGrid.appendChild(btn);
    });
    box.appendChild(choicesGrid);

    if (answered) {
      const expDiv = document.createElement("div");
      expDiv.className = "quiz-explanation";
      expDiv.innerHTML = q.explanation_html;
      box.appendChild(expDiv);

      if (lastSrsFeedback) {
        const srsNote = document.createElement("p");
        srsNote.className = "quiz-srs-note";
        srsNote.textContent = lastSrsFeedback;
        box.appendChild(srsNote);
      }

      if (asset && q.asset_role === "explanation_reference") {
        const { figure } = buildAssetFigure(asset, "explanation_reference", [], true);
        box.appendChild(figure);
      }
    }

    const actionBar = document.createElement("div");
    actionBar.className = "quiz-action-bar";

    if (!answered) {
      const skipBtn = document.createElement("button");
      skipBtn.type = "button";
      skipBtn.className = "btn btn-subtle";
      skipBtn.textContent = "Passer (pas encore vu)";
      skipBtn.addEventListener("click", skipCurrentQuestion);
      actionBar.appendChild(skipBtn);
    } else {
      const nextBtn = document.createElement("button");
      nextBtn.type = "button";
      nextBtn.className = "btn btn-primary";
      nextBtn.textContent =
        qIndex + 1 < sessionQuestions.length ? "Question suivante →" : "Voir mon score final";
      nextBtn.addEventListener("click", () => {
        selectedChoice = null;
        lastSrsFeedback = "";
        qIndex += 1;
        render(true);
      });
      actionBar.appendChild(nextBtn);
    }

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
        item_id: q.item_id,
        item_type: "quiz",
        content_hash: q.content_hash,
        build_sha: themeData.build_sha,
      });
    });

    flagRow.appendChild(flagBtn);
    box.append(actionBar, flagRow);

    stage.appendChild(box);
    renderMath(box);
    if (shouldScrollTop) {
      scrollStudyTop(box);
    }
  }

  for (const btn of modeButtons) {
    btn.addEventListener("click", () => {
      activeMode = btn.dataset.quizMode === "all" ? "all" : "due";
      startSession({ mode: "none", shouldScrollTop: false });
    });
  }

  for (const btn of difficultyButtons) {
    btn.addEventListener("click", () => {
      activeDifficulty = btn.dataset.quizDifficulty || "all";
      startSession({ mode: "none", shouldScrollTop: false });
    });
  }

  for (const btn of orderButtons) {
    btn.addEventListener("click", () => {
      freeOrder = btn.dataset.quizOrder === "random" ? "random" : "concept";
      startSession({ mode: "none", shouldScrollTop: false });
    });
  }

  if (allLevelsToggle) {
    allLevelsToggle.addEventListener("change", () => {
      includeAllLevels = Boolean(allLevelsToggle.checked);
      startSession({ mode: "none", shouldScrollTop: false });
    });
  }

  function canHandleQuizKey(event) {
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
    if (!canHandleQuizKey(event)) return;
    if (sessionQuestions.length === 0 || qIndex >= sessionQuestions.length) return;

    const tgt = event.target instanceof Element ? event.target : null;
    const onNativeInteractive = Boolean(tgt && tgt.closest("button, a[href], summary"));

    if (selectedChoice !== null && event.key === " " && !onNativeInteractive) {
      event.preventDefault();
      if (!event.repeat) {
        pendingSpaceNext = true;
      }
      return;
    }

    if (event.repeat) return;

    if (selectedChoice === null && ["1", "2", "3", "4"].includes(event.key)) {
      const idx = Number(event.key) - 1;
      const choiceBtns = stage.querySelectorAll(".choice-btn");
      if (choiceBtns[idx] && !choiceBtns[idx].disabled) {
        event.preventDefault();
        choiceBtns[idx].click();
      }
      return;
    }

    if (
      selectedChoice === null &&
      !onNativeInteractive &&
      (event.key === "s" || event.key === "S")
    ) {
      event.preventDefault();
      skipCurrentQuestion();
      return;
    }

    if (selectedChoice !== null && event.key === "Enter" && !onNativeInteractive) {
      event.preventDefault();
      selectedChoice = null;
      lastSrsFeedback = "";
      qIndex += 1;
      render(true);
    }
  });

  document.addEventListener("keyup", (event) => {
    if (event.key !== " " || !pendingSpaceNext) return;
    pendingSpaceNext = false;
    if (!canHandleQuizKey(event) || selectedChoice === null) return;
    event.preventDefault();
    selectedChoice = null;
    lastSrsFeedback = "";
    qIndex += 1;
    render(true);
  });

  window.addEventListener("osarai:grade-changed", () => {
    startSession({ mode: "none", shouldScrollTop: false });
  });

  window.addEventListener("osarai:flags-changed", () => {
    const activeIds = new Set(getGradePool().map((q) => q.item_id));
    sessionQuestions = sessionQuestions.filter((q) => activeIds.has(q.item_id));
    sessionMissedIds = sessionMissedIds.filter((id) => activeIds.has(id));
    sessionAnsweredIds = sessionAnsweredIds.filter((id) => activeIds.has(id));
    sessionSkippedIds = sessionSkippedIds.filter((id) => activeIds.has(id));
    selectedChoice = null;
    lastSrsFeedback = "";
    render(false);
  });

  startSession({ mode: "none", shouldScrollTop: false });
}
