// Îlot interactif de Quiz QCM (4 choix, filtres de difficulté, mélange, masques et relance d'erreurs)

import { isItemQuarantined } from "./feedback.js";
import { buildAssetFigure, hasOpenOverlay, shuffleCopy } from "./flashcards.js";

const GRADE_ORDER = { "6eme": 0, "5eme": 1, "4eme": 2, "3eme": 3 };
const GRADE_LABELS = { "6eme": "6ème", "5eme": "5ème", "4eme": "4ème", "3eme": "3ème" };
const DIFFICULTY_LABELS = { facile: "Facile", moyen: "Moyen", difficile: "Difficile" };

export function initQuiz({
  themeData,
  getGrade,
  readThemeProgress,
  writeThemeProgress,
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
  let includeAllLevels = false;
  let retryMissedOnly = false;
  let missedIdsSnapshot = [];
  let qIndex = 0;
  let selectedChoice = null;
  let score = 0;
  let sessionMissedIds = [];
  let sessionAnsweredIds = [];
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
    if (!retryMissedOnly && savedMissed.length > 0) {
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
    if (retryMissedOnly && missedIdsSnapshot.length > 0) {
      const missedSet = new Set(missedIdsSnapshot);
      filtered = gradePool.filter((q) => missedSet.has(q.item_id));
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

  function resetSession(onlyMissed = false) {
    retryMissedOnly = onlyMissed;
    if (isShuffled) {
      rebuildShufflePlan();
    }
    qIndex = 0;
    selectedChoice = null;
    score = 0;
    sessionMissedIds = [];
    sessionAnsweredIds = [];
    render();
  }

  function saveCompletedQuiz(totalCount) {
    const progress = readThemeProgress();
    const prevQuiz = progress.quiz || null;
    const isFullDifficultyRun = !retryMissedOnly && activeDifficulty === "all";

    let nextMissedIds = [...sessionMissedIds];
    if (!isFullDifficultyRun && prevQuiz && Array.isArray(prevQuiz.missed_ids)) {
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

    progress.quiz = {
      best_score: isFullDifficultyRun
        ? Math.max(prevQuiz?.best_score ?? 0, score)
        : (prevQuiz?.best_score ?? score),
      total: isFullDifficultyRun ? totalCount : (prevQuiz?.total || totalCount),
      missed_ids: nextMissedIds,
      updated_at: new Date().toISOString(),
    };
    writeThemeProgress(progress);
    if (typeof requestPersist === "function") {
      requestPersist();
    }
  }

  function renderSummaryScreen(totalCount) {
    saveCompletedQuiz(totalCount);
    syncSavedMissedButton(getGradePool());
    stage.replaceChildren();
    if (progressLabel) {
      progressLabel.textContent = `Séance terminée : ${score} / ${totalCount}`;
    }

    const box = document.createElement("div");
    box.className = "quiz-box";

    const heading = document.createElement("h3");
    heading.textContent = `Résultat : ${score} bonne(s) réponse(s) sur ${totalCount}`;
    box.appendChild(heading);

    const sub = document.createElement("p");
    sub.textContent =
      sessionMissedIds.length === 0
        ? "Bravo ! Toutes les questions de cette série ont été réussies."
        : `Il reste ${sessionMissedIds.length} question(s) à consolider.`;
    box.appendChild(sub);

    const actions = document.createElement("div");
    actions.className = "study-actions-group";

    if (sessionMissedIds.length > 0) {
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "btn btn-amber";
      retryBtn.textContent = `Relancer mes erreurs (${sessionMissedIds.length})`;
      retryBtn.addEventListener("click", () => {
        missedIdsSnapshot = [...sessionMissedIds];
        resetSession(true);
      });
      actions.appendChild(retryBtn);
    }

    const restartBtn = document.createElement("button");
    restartBtn.type = "button";
    restartBtn.className = "btn btn-primary";
    restartBtn.textContent = "Recommencer tout le QCM";
    restartBtn.addEventListener("click", () => {
      missedIdsSnapshot = [];
      resetSession(false);
    });
    actions.appendChild(restartBtn);

    box.appendChild(actions);
    stage.appendChild(box);
  }

  function render() {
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
      renderSummaryScreen(pool.length);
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
      const modePrefix = retryMissedOnly ? "Révision de vos erreurs · " : "";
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
    scoreSpan.textContent = `Score en cours : ${score}`;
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
      if (idx === effectiveAnswerIndex) {
        score += 1;
      } else if (!sessionMissedIds.includes(q.item_id)) {
        sessionMissedIds.push(q.item_id);
      }
      render();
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

    const actionsRow = document.createElement("div");
    actionsRow.className = "study-actions-row";

    const leftActions = document.createElement("div");
    leftActions.className = "study-actions-group";
    if (answered) {
      const nextBtn = document.createElement("button");
      nextBtn.type = "button";
      nextBtn.className = "btn btn-primary";
      nextBtn.textContent =
        qIndex + 1 < pool.length ? "Question suivante →" : "Voir mon score final";
      nextBtn.addEventListener("click", () => {
        selectedChoice = null;
        qIndex += 1;
        render();
      });
      leftActions.appendChild(nextBtn);
    }

    const flagBtn = document.createElement("button");
    flagBtn.type = "button";
    flagBtn.className = "btn btn-outline";
    flagBtn.textContent = "Signaler une erreur";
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

    actionsRow.append(leftActions, flagBtn);
    box.appendChild(actionsRow);

    stage.appendChild(box);
    renderMath(box);
  }

  for (const btn of difficultyButtons) {
    btn.addEventListener("click", () => {
      setDifficultyButtonsUI(btn.dataset.quizDifficulty || "all");
      missedIdsSnapshot = [];
      resetSession(false);
    });
  }

  if (shuffleBtn) {
    shuffleBtn.addEventListener("click", () => {
      isShuffled = !isShuffled;
      shuffleBtn.setAttribute("aria-pressed", isShuffled ? "true" : "false");
      resetSession(retryMissedOnly);
    });
  }

  if (retrySavedBtn) {
    retrySavedBtn.addEventListener("click", () => {
      const savedMissed = getSavedActiveMissedIds(getGradePool());
      if (savedMissed.length === 0) return;
      setDifficultyButtonsUI("all");
      missedIdsSnapshot = [...savedMissed];
      resetSession(true);
    });
  }

  if (allLevelsToggle) {
    allLevelsToggle.addEventListener("change", () => {
      includeAllLevels = Boolean(allLevelsToggle.checked);
      resetSession(false);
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

    if (selectedChoice !== null && event.key === "Enter" && !onNativeInteractive) {
      event.preventDefault();
      selectedChoice = null;
      qIndex += 1;
      render();
    }
  });

  document.addEventListener("keyup", (event) => {
    if (event.key !== " " || !pendingSpaceNext) return;
    pendingSpaceNext = false;
    if (!canHandleQuizKey(event) || selectedChoice === null) return;
    event.preventDefault();
    selectedChoice = null;
    qIndex += 1;
    render();
  });

  window.addEventListener("osarai:grade-changed", () => {
    resetSession(false);
  });

  window.addEventListener("osarai:flags-changed", () => {
    selectedChoice = null;
    render();
  });

  render();
}
