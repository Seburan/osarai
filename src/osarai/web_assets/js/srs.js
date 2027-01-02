// Moteur de répétition espacée FSRS-5 pur (zéro dépendance, déterministe)

export const MS_PER_MINUTE = 60 * 1000;
export const MS_PER_DAY = 24 * 60 * 60 * 1000;
export const AGAIN_DELAY_MINUTES = 10;
export const LEARN_AHEAD_MINUTES = 20;
export const LEARN_AHEAD_MS = LEARN_AHEAD_MINUTES * MS_PER_MINUTE;
export const REQUEST_RETENTION = 0.9;
export const MAX_INTERVAL_DAYS = 365;

// Paramètres par défaut FSRS-5 (licence ouverte MIT / FSRS)
const W = Object.freeze([
  0.40255, 1.18385, 3.173, 15.69105,
  7.1949, 0.5345, 1.4604, 0.0046,
  1.54575, 0.1192, 1.01925,
  1.9395, 0.11, 0.29605, 2.2698,
  0.2315, 2.9898,
  0.51655, 0.6621,
]);

const DECAY = -0.5;
const FACTOR = 19 / 81;

export const RATING_LABELS = Object.freeze({
  1: "À revoir",
  2: "Difficile",
  3: "Bien",
  4: "Facile",
});

export const MASTERY_LABELS = Object.freeze({
  new: "Nouvelle",
  learning: "En apprentissage",
  consolidating: "En consolidation",
  mastered: "Maîtrisée",
});

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function round2(value) {
  return Math.round(value * 100) / 100;
}

function toTimestamp(input) {
  if (typeof input === "number" && Number.isFinite(input)) return input;
  if (input instanceof Date) return input.getTime();
  if (typeof input === "string") {
    const parsed = Date.parse(input);
    if (Number.isFinite(parsed)) return parsed;
  }
  return Date.now();
}

function initDifficulty(rating) {
  return clamp(W[4] - Math.exp(W[5] * (rating - 1)) + 1, 1, 10);
}

function nextDifficulty(currentD, rating) {
  const deltaD = -W[6] * (rating - 3);
  const damped = currentD + deltaD * ((10 - currentD) / 9);
  return clamp(W[7] * initDifficulty(4) + (1 - W[7]) * damped, 1, 10);
}

function forgetStability(d, s, r) {
  const raw =
    W[11] *
    Math.pow(d, -W[12]) *
    (Math.pow(s + 1, W[13]) - 1) *
    Math.exp(W[14] * (1 - r));
  return clamp(Math.min(s, raw), 0.1, MAX_INTERVAL_DAYS);
}

function recallStability(d, s, r, rating) {
  const hardPenalty = rating === 2 ? W[15] : 1;
  const easyBonus = rating === 4 ? W[16] : 1;
  const growth =
    Math.exp(W[8]) *
    (11 - d) *
    Math.pow(s, -W[9]) *
    (Math.exp(W[10] * (1 - r)) - 1) *
    hardPenalty *
    easyBonus;
  return clamp(s * (1 + growth), 0.1, MAX_INTERVAL_DAYS);
}

function shortTermStability(s, rating) {
  return clamp(s * Math.exp(W[17] * (rating - 3 + W[18])), 0.1, MAX_INTERVAL_DAYS);
}

function stabilityToIntervalDays(stability) {
  const raw = (stability / FACTOR) * (Math.pow(REQUEST_RETENTION, 1 / DECAY) - 1);
  return clamp(Math.round(raw), 1, MAX_INTERVAL_DAYS);
}

export function createEmptyCard() {
  return {
    state: "new",
    s: 0,
    d: 5,
    reps: 0,
    lapses: 0,
    last_rating: null,
    had_again: false,
    due: null,
    last_review: null,
  };
}

export function normalizeCardState(raw) {
  if (!raw || typeof raw !== "object") return createEmptyCard();
  const validStates = new Set(["new", "learning", "review", "relearning"]);
  const state = validStates.has(raw.state) ? raw.state : "new";
  const s = Number.isFinite(Number(raw.s)) ? clamp(Number(raw.s), 0, MAX_INTERVAL_DAYS) : 0;
  const d = Number.isFinite(Number(raw.d)) ? clamp(Number(raw.d), 1, 10) : 5;
  const reps = Number.isFinite(Number(raw.reps)) ? Math.max(0, Math.floor(Number(raw.reps))) : 0;
  const lapses = Number.isFinite(Number(raw.lapses))
    ? Math.max(0, Math.floor(Number(raw.lapses)))
    : 0;
  const ratingNum = Number(raw.last_rating);
  const last_rating = [1, 2, 3, 4].includes(ratingNum) ? ratingNum : null;
  const had_again = Boolean(raw.had_again || lapses > 0 || (reps > 0 && last_rating === 1));
  const due = typeof raw.due === "string" && Number.isFinite(Date.parse(raw.due)) ? raw.due : null;
  const last_review =
    typeof raw.last_review === "string" && Number.isFinite(Date.parse(raw.last_review))
      ? raw.last_review
      : null;

  return { state, s, d, reps, lapses, last_rating, had_again, due, last_review };
}

export function retrievability(card, now = Date.now()) {
  const norm = normalizeCardState(card);
  if (norm.state === "new" || norm.reps === 0 || norm.s <= 0 || !norm.last_review) {
    return 0;
  }
  const nowMs = toTimestamp(now);
  const lastMs = toTimestamp(norm.last_review);
  const elapsedDays = Math.max(0, (nowMs - lastMs) / MS_PER_DAY);
  return clamp(Math.pow(1 + (FACTOR * elapsedDays) / Math.max(0.1, norm.s), DECAY), 0, 1);
}

export function isCardDue(card, now = Date.now()) {
  const norm = normalizeCardState(card);
  if (norm.state === "new" || norm.reps === 0 || !norm.due) return false;
  return toTimestamp(norm.due) <= toTimestamp(now);
}

/**
 * Retourne vrai si la carte (ou question QCM) est échue, ou en rattrapage court-terme
 * (`learning`/`relearning` notée « À revoir » dans la fenêtre learn-ahead de 20 min).
 */
export function isCardDueNowOrLearnAhead(card, now = Date.now(), learnAheadMs = LEARN_AHEAD_MS) {
  const norm = normalizeCardState(card);
  if (norm.state === "new" || norm.reps === 0 || !norm.due) return false;
  const nowMs = toTimestamp(now);
  const dueMs = toTimestamp(norm.due);
  if (dueMs <= nowMs) return true;
  return (
    (norm.state === "learning" || norm.state === "relearning") &&
    norm.last_rating === 1 &&
    dueMs <= nowMs + learnAheadMs
  );
}

export function isCardNew(card) {
  const norm = normalizeCardState(card);
  return norm.state === "new" || norm.reps === 0;
}

export function getMasteryBucket(card, now = Date.now()) {
  const norm = normalizeCardState(card);
  if (norm.state === "new" || norm.reps === 0) return "new";
  if (norm.state === "relearning" || norm.s < 7) return "learning";
  const r = retrievability(norm, now);
  if (norm.s >= 21 && r >= 0.7) return "mastered";
  return "consolidating";
}

/**
 * Retourne vrai si la carte ou question QCM est en échec actif à retravailler
 * (`relearning` ou dernière évaluation « À revoir »).
 */
export function isItemToReview(card) {
  const norm = normalizeCardState(card);
  return norm.reps > 0 && (norm.state === "relearning" || norm.last_rating === 1);
}

/**
 * Retourne le palier exact d'affichage sur les barres de répartition 4 états :
 * - `"mastered"` : S >= 21 j et R >= 0,7 (réussie)
 * - `"consolidating"` : 7 <= S < 21 j (réussie)
 * - `"learning"` : S < 7 j et réussie (`last_rating >= 2`, hors `relearning`)
 * - `"new"` : restante (jamais vue ou erreur en attente de rattrapage)
 */
export function getProgressBucket(card, now = Date.now()) {
  const norm = normalizeCardState(card);
  if (norm.state === "new" || norm.reps === 0 || isItemToReview(norm)) {
    return "new";
  }
  return getMasteryBucket(norm, now);
}

function computeGoodIntervalReference(norm, nowMs) {
  if (norm.state === "new" || norm.reps === 0) {
    return stabilityToIntervalDays(W[2]);
  }
  const lastMs = norm.last_review ? toTimestamp(norm.last_review) : nowMs;
  const elapsedDays = Math.max(0, (nowMs - lastMs) / MS_PER_DAY);
  const nextD = nextDifficulty(norm.d, 3);
  const sGood =
    elapsedDays < 1
      ? shortTermStability(Math.max(0.1, norm.s), 3)
      : recallStability(nextD, Math.max(0.1, norm.s), retrievability(norm, nowMs), 3);
  return stabilityToIntervalDays(sGood);
}

/**
 * Calcule le nouvel état FSRS-5 après une évaluation (1: À revoir, 2: Difficile, 3: Bien, 4: Facile).
 * En mode révision anticipée (`now < due` sur une carte `review`), une réponse Bien/Facile
 * ne raccourcit jamais la stabilité ni la date d'échéance long terme.
 */
export function reviewCard(rawCard, rating, now = Date.now()) {
  const safeRating = [1, 2, 3, 4].includes(Number(rating)) ? Number(rating) : 3;
  const nowMs = toTimestamp(now);
  const nowIso = new Date(nowMs).toISOString();
  const prev = normalizeCardState(rawCard);

  if (prev.state === "new" || prev.reps === 0) {
    const s0 = clamp(W[safeRating - 1], 0.1, MAX_INTERVAL_DAYS);
    const d0 = initDifficulty(safeRating);
    if (safeRating === 1) {
      return {
        state: "learning",
        s: round2(s0),
        d: round2(d0),
        reps: 1,
        lapses: 0,
        last_rating: 1,
        had_again: true,
        last_review: nowIso,
        due: new Date(nowMs + AGAIN_DELAY_MINUTES * MS_PER_MINUTE).toISOString(),
        interval_days: AGAIN_DELAY_MINUTES / (24 * 60),
      };
    }
    const intervalDays = stabilityToIntervalDays(s0);
    return {
      state: safeRating === 2 ? "learning" : "review",
      s: round2(s0),
      d: round2(d0),
      reps: 1,
      lapses: 0,
      last_rating: safeRating,
      had_again: false,
      last_review: nowIso,
      due: new Date(nowMs + intervalDays * MS_PER_DAY).toISOString(),
      interval_days: intervalDays,
    };
  }

  const lastMs = prev.last_review ? toTimestamp(prev.last_review) : nowMs;
  const prevDueMs = prev.due ? toTimestamp(prev.due) : nowMs;
  const elapsedDays = Math.max(0, (nowMs - lastMs) / MS_PER_DAY);
  const isEarlyReview = prev.state === "review" && prevDueMs > nowMs;
  const r = retrievability(prev, nowMs);
  const nextD = nextDifficulty(prev.d, safeRating);

  if (safeRating === 1) {
    const nextS = forgetStability(nextD, Math.max(0.1, prev.s), r);
    return {
      state: "relearning",
      s: round2(nextS),
      d: round2(nextD),
      reps: prev.reps + 1,
      lapses: prev.lapses + 1,
      last_rating: 1,
      had_again: true,
      last_review: nowIso,
      due: new Date(nowMs + AGAIN_DELAY_MINUTES * MS_PER_MINUTE).toISOString(),
      interval_days: AGAIN_DELAY_MINUTES / (24 * 60),
    };
  }

  let nextS =
    elapsedDays < 1
      ? shortTermStability(Math.max(0.1, prev.s), safeRating)
      : recallStability(nextD, Math.max(0.1, prev.s), r, safeRating);

  const goodRefDays = computeGoodIntervalReference(prev, nowMs);
  let intervalDays = stabilityToIntervalDays(nextS);

  if (safeRating === 2) {
    intervalDays = Math.min(intervalDays, goodRefDays);
  } else if (safeRating === 4) {
    intervalDays = clamp(Math.max(intervalDays, goodRefDays + 1), 2, MAX_INTERVAL_DAYS);
  }

  let nextDueMs = nowMs + intervalDays * MS_PER_DAY;
  if (isEarlyReview && (safeRating === 3 || safeRating === 4)) {
    nextS = Math.max(prev.s, nextS);
    if (nextDueMs < prevDueMs) {
      nextDueMs = prevDueMs;
      intervalDays = Math.max(1, Math.round((nextDueMs - nowMs) / MS_PER_DAY));
    }
  } else if (isEarlyReview && safeRating === 2) {
    nextS = Math.max(prev.s * 0.85, nextS);
  }

  return {
    state: "review",
    s: round2(clamp(nextS, 0.1, MAX_INTERVAL_DAYS)),
    d: round2(nextD),
    reps: prev.reps + 1,
    lapses: prev.lapses,
    last_rating: safeRating,
    had_again: Boolean(prev.had_again || prev.lapses > 0),
    last_review: nowIso,
    due: new Date(nextDueMs).toISOString(),
    interval_days: intervalDays,
  };
}

export function formatIntervalFr(intervalDays) {
  if (!Number.isFinite(intervalDays) || intervalDays <= 0) return "10 min";
  if (intervalDays < 1) {
    const minutes = Math.max(1, Math.round(intervalDays * 24 * 60));
    return `${minutes} min`;
  }
  const days = Math.round(intervalDays);
  if (days < 30) return `${days} j`;
  if (days < 365) {
    const months = Math.round(days / 30);
    return `${months} mois`;
  }
  return "1 an";
}

export function previewIntervals(rawCard, now = Date.now()) {
  const result = {};
  for (const rating of [1, 2, 3, 4]) {
    const next = reviewCard(rawCard, rating, now);
    result[rating] = {
      days: next.interval_days,
      label: formatIntervalFr(next.interval_days),
      due: next.due,
    };
  }
  return result;
}
