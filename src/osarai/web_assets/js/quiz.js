// Îlot interactif de Quiz QCM (4 choix, filtres, mélange, saut « pas encore vu » et flèches SVG)

import { isItemQuarantined } from "./feedback.js";
import { buildAssetFigure, hasOpenOverlay, scrollStudyTop, shuffleCopy } from "./flashcards.js";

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

export function initQuiz({
  themeData,
  themeKey,
  getGrade,
  readThemeProgress,
  writeThemeProgress,
  recordActivity,
  renderMath,
  openFlagModal,
  requestPersist,
}) {
  const panel = document.getElementById("panel-quiz");
  const stage = document.getElementById("quiz-stage");
  const progressLabel = document.getElementById("quiz-progress-label");
  const difficultyButtons = Array.from(document.querySelectorAll("[data-quiz-difficulty]"));
  const shuffleBtn = document.getElementById("btn-shuffle-quiz");
  const retrySavedBtn = document.getElementById("btn-retry-saved-missed");
  const allLevelsWrap = document.getElementById("quiz-all-levels-wrap");
  const allLevelsToggle = document.getElementById("quiz-all-levels-toggle");
  const gradeBanner = document.getElementById("quiz-grade-banner");

  if (!stage || !themeData || !Array.isArray(themeData.quiz)) return;

  let activeDifficulty = "all";
  let isShuffled = false;
  let shuffledPlan = null;
  let includeAllLevels = true;
  if (allLevelsToggle) {
    allLevelsToggle.checked = true;
  }
  let subsetMode = "none"; // "none" | "missed" | "skipped"
  let subsetIdsSnapshot = [];
  let qIndex = 0;
  let selectedChoice = null;
  let score = 0;
  let sessionMissedIds = [];
  let sessionAnsweredIds = [];
  let sessionSkippedIds = [];
  let pendingSpaceNext = false;

  function rebuildShufflePlan() {
    const order = shuffleCopy(themeData.quiz.map((q) => q.item_id));
    shuffledPlan = new Map(
      order.map((itemId, idx) => [
        itemId,
        {
          rank: idx,
          choiceOrder: shuffleCopy([0, 1, 2, 3]),
        },
      ])
    );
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

  function getSavedActiveMissedIds(gradePool) {
    const saved = readThemeProgress().quiz?.missed_ids;
    if (!Array.isArray(saved) || saved.length === 0) return [];
    const activeIds = new Set(gradePool.map((q) => q.item_id));
    return saved.filter((id) => activeIds.has(id));
  }

  function syncSavedMissedButton(gradePool) {
    if (!retrySavedBtn) return;
    const savedMissed = getSavedActiveMissedIds(gradePool);
    if (subsetMode !== "missed" && savedMissed.length > 0) {
      retrySavedBtn.hidden = false;
      retrySavedBtn.textContent = `Revoir mes erreurs (${savedMissed.length})`;
    } else {
      retrySavedBtn.hidden = true;
    }
  }

  function getPool() {
    const gradePool = getGradePool();
    syncSavedMissedButton(gradePool);

    let filtered = gradePool;
    if (subsetMode !== "none" && subsetIdsSnapshot.length > 0) {
      const targetSet = new Set(subsetIdsSnapshot);
      filtered = gradePool.filter((q) => targetSet.has(q.item_id));
    } else if (activeDifficulty !== "all") {
      filtered = gradePool.filter((q) => q.difficulty === activeDifficulty);
    }

    if (isShuffled && shuffledPlan) {
      return [...filtered].sort(
        (a, b) => (shuffledPlan.get(a.item_id)?.rank ?? 0) - (shuffledPlan.get(b.item_id)?.rank ?? 0)
      );
    }
    return filtered;
  }

  function setDifficultyButtonsUI(nextDiff) {
    activeDifficulty = nextDiff;
    for (const b of difficultyButtons) {
      const selected = (b.dataset.quizDifficulty || "all") === nextDiff;
      b.setAttribute("aria-pressed", selected ? "true" : "false");
    }
  }

  function resetSession(mode = "none", shouldScrollTop = false) {
    subsetMode = mode;
    if (isShuffled) {
      rebuildShufflePlan();
    }
    qIndex = 0;
    selectedChoice = null;
    score = 0;
    sessionMissedIds = [];
    sessionAnsweredIds = [];
    sessionSkippedIds = [];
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
    const prevEntry = items[itemId] || { attempts: 0, correct: 0, last_ok: false, updated_at: nowIso };
    items[itemId] = {
      attempts: prevEntry.attempts + 1,
      correct: prevEntry.correct + (isCorrect ? 1 : 0),
      last_ok: Boolean(isCorrect),
      updated_at: nowIso,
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
    const isFullDifficultyRun = subsetMode === "none" && activeDifficulty === "all";

    let nextMissedIds = [...sessionMissedIds];
    if ((!isFullDifficultyRun || skippedCount > 0) && prevQuiz && Array.isArray(prevQuiz.missed_ids)) {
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
      mode: subsetMode !== "none" ? subsetMode : activeDifficulty,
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

  function renderSummaryScreen(totalCount, shouldScrollTop = false) {
    const skippedCount = sessionSkippedIds.length;
    const answeredCount = Math.max(0, totalCount - skippedCount);

    saveCompletedQuiz(totalCount);
    syncSavedMissedButton(getGradePool());
    stage.replaceChildren();

    if (progressLabel) {
      if (answeredCount > 0) {
        const skipSuffix = skippedCount > 0 ? ` · ${skippedCount} passée(s)` : "";
        progressLabel.textContent = `Séance terminée : ${score} / ${answeredCount} répondue(s)${skipSuffix}`;
      } else {
        progressLabel.textContent = `Séance terminée : ${skippedCount} question(s) passée(s)`;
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
      sub.textContent = `Il reste ${sessionMissedIds.length} question(s) répondue(s) à consolider.`;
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
        subsetIdsSnapshot = [...sessionMissedIds];
        resetSession("missed", true);
      });
      actions.appendChild(retryBtn);
    }

    if (skippedCount > 0) {
      const viewSkippedBtn = document.createElement("button");
      viewSkippedBtn.type = "button";
      viewSkippedBtn.className = "btn btn-subtle";
      viewSkippedBtn.textContent = `Voir les questions passées (${skippedCount})`;
      viewSkippedBtn.addEventListener("click", () => {
        subsetIdsSnapshot = [...sessionSkippedIds];
        resetSession("skipped", true);
      });
      actions.appendChild(viewSkippedBtn);
    }

    const restartBtn = document.createElement("button");
    restartBtn.type = "button";
    restartBtn.className = "btn btn-primary";
    restartBtn.textContent = "Recommencer tout le QCM";
    restartBtn.addEventListener("click", () => {
      subsetIdsSnapshot = [];
      resetSession("none", true);
    });
    actions.appendChild(restartBtn);

    box.appendChild(actions);
    stage.appendChild(box);
    if (shouldScrollTop) {
      scrollStudyTop(box);
    }
  }

  function skipCurrentQuestion() {
    const pool = getPool();
    if (pool.length === 0 || qIndex >= pool.length || selectedChoice !== null) return;
    const q = pool[qIndex];
    if (!sessionSkippedIds.includes(q.item_id)) {
      sessionSkippedIds.push(q.item_id);
    }
    qIndex += 1;
    render(true);
  }

  function render(shouldScrollTop = false) {
    const pool = getPool();
    stage.replaceChildren();

    if (pool.length === 0) {
      if (progressLabel) progressLabel.textContent = "";
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent =
        activeDifficulty !== "all"
          ? `Aucune question QCM de difficulté « ${DIFFICULTY_LABELS[activeDifficulty] || activeDifficulty} » pour ce niveau.`
          : "Aucune question QCM disponible pour ce niveau.";
      stage.appendChild(empty);
      return;
    }

    if (qIndex >= pool.length) {
      renderSummaryScreen(pool.length, shouldScrollTop);
      return;
    }

    const q = pool[qIndex];
    const choiceOrder =
      isShuffled && shuffledPlan?.has(q.item_id)
        ? shuffledPlan.get(q.item_id).choiceOrder
        : [0, 1, 2, 3];
    const effectiveAnswerIndex = choiceOrder.indexOf(q.answer_index);
    const answered = selectedChoice !== null;

    if (progressLabel) {
      const best = readThemeProgress().quiz;
      const bestSuffix = best ? ` · Meilleur score : ${best.best_score}/${best.total}` : "";
      const modePrefix =
        subsetMode === "missed"
          ? "Révision de vos erreurs · "
          : subsetMode === "skipped"
            ? "Questions passées · "
            : "";
      progressLabel.textContent = `${modePrefix}Question ${qIndex + 1} / ${pool.length}${bestSuffix}`;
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
      recordQuestionOutcome(q.item_id, isCorrect);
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

      if (asset && q.asset_role === "explanation_reference") {
        const { figure } = buildAssetFigure(asset, "explanation_reference", [], true);
        box.appendChild(figure);
      }
    }

    // Barre d'action principale du QCM (« Passer » avant réponse, « Question suivante → » après)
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
        qIndex + 1 < pool.length ? "Question suivante →" : "Voir mon score final";
      nextBtn.addEventListener("click", () => {
        selectedChoice = null;
        qIndex += 1;
        render(true);
      });
      actionBar.appendChild(nextBtn);
    }

    // Signalement d'erreur isolé en retrait en bas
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

  for (const btn of difficultyButtons) {
    btn.addEventListener("click", () => {
      setDifficultyButtonsUI(btn.dataset.quizDifficulty || "all");
      subsetIdsSnapshot = [];
      resetSession("none", false);
    });
  }

  if (shuffleBtn) {
    shuffleBtn.addEventListener("click", () => {
      isShuffled = !isShuffled;
      shuffleBtn.setAttribute("aria-pressed", isShuffled ? "true" : "false");
      resetSession(subsetMode, false);
    });
  }

  if (retrySavedBtn) {
    retrySavedBtn.addEventListener("click", () => {
      const savedMissed = getSavedActiveMissedIds(getGradePool());
      if (savedMissed.length === 0) return;
      setDifficultyButtonsUI("all");
      subsetIdsSnapshot = [...savedMissed];
      resetSession("missed", true);
    });
  }

  if (allLevelsToggle) {
    allLevelsToggle.addEventListener("change", () => {
      includeAllLevels = Boolean(allLevelsToggle.checked);
      subsetIdsSnapshot = [];
      resetSession("none", false);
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
    const pool = getPool();
    if (pool.length === 0 || qIndex >= pool.length) return;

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
    qIndex += 1;
    render(true);
  });

  window.addEventListener("osarai:grade-changed", () => {
    subsetIdsSnapshot = [];
    resetSession("none", false);
  });

  window.addEventListener("osarai:flags-changed", () => {
    const activeIds = new Set(getGradePool().map((q) => q.item_id));
    sessionMissedIds = sessionMissedIds.filter((id) => activeIds.has(id));
    sessionAnsweredIds = sessionAnsweredIds.filter((id) => activeIds.has(id));
    sessionSkippedIds = sessionSkippedIds.filter((id) => activeIds.has(id));
    selectedChoice = null;
    render(false);
  });

  render(false);
}
