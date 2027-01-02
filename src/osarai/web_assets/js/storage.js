// Couche de stockage local unifiée v2, migration sans perte v1 -> v2 et sauvegarde portable

import { readFlags, writeFlags } from "./feedback.js";
import { computeTierFromBuckets } from "./gamification.js";
import { getProgressBucket, isCardDueNowOrLearnAhead, normalizeCardState } from "./srs.js";

export const GRADE_STORAGE_KEY = "osarai:v1:grade";
export const THEME_STORAGE_KEY = "osarai:v1:theme";
export const V1_PROGRESS_PREFIX = "osarai:v1:progress:";
export const V2_PROGRESS_PREFIX = "osarai:v2:progress:";
export const ACTIVITY_STORAGE_KEY = "osarai:v2:activity";
export const META_STORAGE_KEY = "osarai:v2:meta";

export const VALID_GRADES = new Set(["6eme", "5eme", "4eme", "3eme", "cycle-4", "all"]);
export const PROGRESS_KEY_RE = /^(cycle-3|cycle-4):([a-z-]+):([a-z0-9]+(?:-[a-z0-9]+)*)$/;
export const DEFAULT_WEEKLY_GOAL_DAYS = 3;

const FORBIDDEN_KEYS = new Set(["__proto__", "constructor", "prototype"]);
const BADGE_KEY_RE = /^[a-z0-9_]+:[1-4]$/;
const MAX_QUIZ_ATTEMPTS = 50;
const MAX_ACTIVITY_DAYS = 365;
const MS_PER_DAY = 24 * 60 * 60 * 1000;

function isPlainObject(val) {
  return Boolean(val) && typeof val === "object" && !Array.isArray(val);
}

function safeKey(key) {
  return typeof key === "string" && key.length > 0 && !FORBIDDEN_KEYS.has(key);
}

export function toLocalDateKey(input = Date.now()) {
  const d = input instanceof Date ? input : new Date(input);
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function getGrade() {
  try {
    const stored = window.localStorage.getItem(GRADE_STORAGE_KEY);
    if (stored && VALID_GRADES.has(stored)) {
      return stored;
    }
  } catch {
    // Repli silencieux sur 5ème
  }
  return "5eme";
}

export function setGrade(grade) {
  const safeGrade = VALID_GRADES.has(grade) ? grade : "5eme";
  try {
    window.localStorage.setItem(GRADE_STORAGE_KEY, safeGrade);
  } catch {
    // Stockage local indisponible
  }
  window.dispatchEvent(new CustomEvent("osarai:grade-changed", { detail: { grade: safeGrade } }));
}

export function getStoredTheme() {
  try {
    const val = window.localStorage.getItem(THEME_STORAGE_KEY);
    return val === "light" || val === "dark" ? val : null;
  } catch {
    return null;
  }
}

export function setStoredTheme(theme) {
  try {
    if (theme === "light" || theme === "dark") {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } else {
      window.localStorage.removeItem(THEME_STORAGE_KEY);
    }
  } catch {
    // Stockage local indisponible
  }
}

export function readMeta() {
  try {
    const raw = window.localStorage.getItem(META_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return isPlainObject(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

export function writeMeta(patch) {
  const next = { ...readMeta(), ...patch };
  try {
    window.localStorage.setItem(META_STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Stockage local indisponible
  }
  return next;
}

function clampWeeklyGoalDays(value) {
  const n = Math.floor(Number(value));
  if (!Number.isFinite(n)) return DEFAULT_WEEKLY_GOAL_DAYS;
  return Math.min(5, Math.max(2, n));
}

function sanitizeBadgeKeys(rawList) {
  if (!Array.isArray(rawList)) return [];
  const seen = new Set();
  for (const item of rawList) {
    if (typeof item === "string" && BADGE_KEY_RE.test(item)) {
      seen.add(item);
    }
  }
  return [...seen];
}

export function getWeeklyGoalDays() {
  const meta = readMeta();
  if (meta.weekly_goal_days === undefined) return DEFAULT_WEEKLY_GOAL_DAYS;
  return clampWeeklyGoalDays(meta.weekly_goal_days);
}

export function setWeeklyGoalDays(days) {
  const safe = clampWeeklyGoalDays(days);
  writeMeta({ weekly_goal_days: safe });
  window.dispatchEvent(
    new CustomEvent("osarai:progress-changed", { detail: { weekly_goal_days: safe } })
  );
  return safe;
}

/**
 * Retourne `null` si `seen_badges` n'a jamais été initialisé (première ouverture après
 * migration depuis v0.10.x), ou le tableau validé des clés `"<badge_id>:<tier>"` vues.
 */
export function getSeenBadges() {
  const meta = readMeta();
  if (!Array.isArray(meta.seen_badges)) return null;
  return sanitizeBadgeKeys(meta.seen_badges);
}

export function markBadgesSeen(keys) {
  const current = getSeenBadges() || [];
  const merged = sanitizeBadgeKeys([...current, ...(Array.isArray(keys) ? keys : [])]);
  writeMeta({ seen_badges: merged });
  return merged;
}

function normalizeQuizObject(rawQuiz) {
  if (!isPlainObject(rawQuiz)) return null;
  const best_score = Number.isFinite(Number(rawQuiz.best_score))
    ? Math.max(0, Math.floor(Number(rawQuiz.best_score)))
    : 0;
  const total = Number.isFinite(Number(rawQuiz.total))
    ? Math.max(0, Math.floor(Number(rawQuiz.total)))
    : 0;
  const missed_ids = Array.isArray(rawQuiz.missed_ids)
    ? rawQuiz.missed_ids.filter((id) => typeof id === "string" && id.length > 0)
    : [];
  const updated_at =
    typeof rawQuiz.updated_at === "string" && Number.isFinite(Date.parse(rawQuiz.updated_at))
      ? rawQuiz.updated_at
      : new Date().toISOString();

  const items = {};
  if (isPlainObject(rawQuiz.items)) {
    for (const [id, entry] of Object.entries(rawQuiz.items)) {
      if (!safeKey(id) || !isPlainObject(entry)) continue;
      const attempts = Math.max(0, Math.floor(Number(entry.attempts) || 0));
      const correct = Math.min(attempts, Math.max(0, Math.floor(Number(entry.correct) || 0)));
      const itemUpdatedAt =
        typeof entry.updated_at === "string" && Number.isFinite(Date.parse(entry.updated_at))
          ? entry.updated_at
          : updated_at;
      let srs = null;
      if (isPlainObject(entry.srs)) {
        const normSrs = normalizeCardState(entry.srs);
        if (normSrs.reps > 0 || normSrs.state !== "new") {
          srs = normSrs;
        }
      } else if (attempts > 0) {
        const ts = Date.parse(itemUpdatedAt) || Date.now();
        srs = entry.last_ok
          ? {
              state: "review",
              s: 3.17,
              d: 5.28,
              reps: attempts,
              lapses: Math.max(0, attempts - correct),
              last_rating: 3,
              last_review: itemUpdatedAt,
              due: new Date(ts + 3 * MS_PER_DAY).toISOString(),
            }
          : {
              state: "relearning",
              s: 0.5,
              d: 6.5,
              reps: attempts,
              lapses: Math.max(1, attempts - correct),
              last_rating: 1,
              last_review: itemUpdatedAt,
              due: itemUpdatedAt,
            };
      }
      items[id] = {
        attempts,
        correct,
        last_ok: Boolean(entry.last_ok),
        updated_at: itemUpdatedAt,
        srs,
      };
    }
  }

  const attempts = [];
  if (Array.isArray(rawQuiz.attempts)) {
    for (const att of rawQuiz.attempts) {
      if (!isPlainObject(att)) continue;
      const dateStr =
        typeof att.date === "string" && Number.isFinite(Date.parse(att.date))
          ? att.date
          : updated_at;
      const attTotal = Math.max(0, Math.floor(Number(att.total) || 0));
      const attAnswered = Math.max(0, Math.floor(Number(att.answered ?? attTotal) || 0));
      const attScore = Math.max(0, Math.floor(Number(att.score) || 0));
      attempts.push({
        date: dateStr,
        score: attScore,
        answered: attAnswered,
        total: attTotal,
        mode: typeof att.mode === "string" ? att.mode.slice(0, 24) : "all",
      });
    }
  }

  return {
    best_score,
    total,
    missed_ids,
    updated_at,
    items,
    attempts: attempts.slice(-MAX_QUIZ_ATTEMPTS),
  };
}

function convertV1CardToV2(v1Card, nowMs) {
  if (!isPlainObject(v1Card)) return null;
  const updatedMs =
    typeof v1Card.updated_at === "string" && Number.isFinite(Date.parse(v1Card.updated_at))
      ? Date.parse(v1Card.updated_at)
      : nowMs;
  const updatedIso = new Date(updatedMs).toISOString();

  if (v1Card.state === "connu") {
    return {
      state: "review",
      s: 4,
      d: 5,
      reps: 1,
      lapses: 0,
      last_rating: 3,
      last_review: updatedIso,
      due: new Date(updatedMs + 4 * MS_PER_DAY).toISOString(),
    };
  }
  if (v1Card.state === "a_revoir") {
    return {
      state: "relearning",
      s: 0.5,
      d: 6.5,
      reps: 1,
      lapses: 1,
      last_rating: 1,
      last_review: updatedIso,
      due: updatedIso,
    };
  }
  return null;
}

export function convertV1ThemeToV2(v1Obj, nowMs = Date.now()) {
  const cards = {};
  if (isPlainObject(v1Obj?.cards)) {
    for (const [itemId, val] of Object.entries(v1Obj.cards)) {
      if (!safeKey(itemId)) continue;
      const converted = convertV1CardToV2(val, nowMs);
      if (converted) {
        cards[itemId] = converted;
      }
    }
  }

  let quiz = null;
  if (isPlainObject(v1Obj?.quiz)) {
    quiz = normalizeQuizObject(v1Obj.quiz);
    if (quiz && quiz.attempts.length === 0 && quiz.total > 0) {
      quiz.attempts.push({
        date: quiz.updated_at,
        score: quiz.best_score,
        answered: quiz.total,
        total: quiz.total,
        mode: "migrated",
      });
    }
  }

  return { cards, quiz, srs_paused: false };
}

function normalizeV2ThemeProgress(rawObj) {
  const cards = {};
  if (isPlainObject(rawObj?.cards)) {
    for (const [itemId, val] of Object.entries(rawObj.cards)) {
      if (!safeKey(itemId) || !isPlainObject(val)) continue;
      if (val.state === "connu" || val.state === "a_revoir") {
        const converted = convertV1CardToV2(val, Date.now());
        if (converted) cards[itemId] = converted;
      } else {
        const norm = normalizeCardState(val);
        if (norm.reps > 0 || norm.state !== "new") {
          cards[itemId] = norm;
        }
      }
    }
  }
  const quiz = normalizeQuizObject(rawObj?.quiz);
  return { cards, quiz, srs_paused: Boolean(rawObj?.srs_paused) };
}

export function migrateV1ToV2IfNeeded(nowMs = Date.now()) {
  let migratedCount = 0;
  try {
    const keys = [];
    for (let i = 0; i < window.localStorage.length; i += 1) {
      const k = window.localStorage.key(i);
      if (k && k.startsWith(V1_PROGRESS_PREFIX)) {
        keys.push(k);
      }
    }
    for (const v1Key of keys) {
      const shortKey = v1Key.slice(V1_PROGRESS_PREFIX.length);
      if (!PROGRESS_KEY_RE.test(shortKey)) continue;
      const v2Key = `${V2_PROGRESS_PREFIX}${shortKey}`;
      if (window.localStorage.getItem(v2Key) !== null) continue;
      const raw = window.localStorage.getItem(v1Key);
      if (!raw) continue;
      try {
        const parsed = JSON.parse(raw);
        const migrated = convertV1ThemeToV2(parsed, nowMs);
        window.localStorage.setItem(v2Key, JSON.stringify(migrated));
        migratedCount += 1;
      } catch {
        // Ignorer les entrées v1 corrompues
      }
    }
    if (migratedCount > 0) {
      writeMeta({ migrated_v1_at: new Date(nowMs).toISOString() });
    }
  } catch {
    // Stockage local indisponible
  }
  return migratedCount;
}

export function readThemeProgress(themeKey) {
  if (!PROGRESS_KEY_RE.test(themeKey)) {
    return { cards: {}, quiz: null, srs_paused: false };
  }
  try {
    const raw = window.localStorage.getItem(`${V2_PROGRESS_PREFIX}${themeKey}`);
    if (!raw) return { cards: {}, quiz: null, srs_paused: false };
    return normalizeV2ThemeProgress(JSON.parse(raw));
  } catch {
    return { cards: {}, quiz: null, srs_paused: false };
  }
}

export function writeThemeProgress(themeKey, nextObj) {
  if (!PROGRESS_KEY_RE.test(themeKey)) return;
  const normalized = normalizeV2ThemeProgress(nextObj);
  try {
    window.localStorage.setItem(`${V2_PROGRESS_PREFIX}${themeKey}`, JSON.stringify(normalized));
  } catch {
    // Stockage local indisponible
  }
  window.dispatchEvent(
    new CustomEvent("osarai:progress-changed", { detail: { themeKey } })
  );
}

export function setThemeSrsPaused(themeKey, paused) {
  if (!PROGRESS_KEY_RE.test(themeKey)) return;
  const current = readThemeProgress(themeKey);
  writeThemeProgress(themeKey, { ...current, srs_paused: Boolean(paused) });
}

export function readAllProgress() {
  const result = {};
  try {
    for (let i = 0; i < window.localStorage.length; i += 1) {
      const k = window.localStorage.key(i);
      if (!k || !k.startsWith(V2_PROGRESS_PREFIX)) continue;
      const shortKey = k.slice(V2_PROGRESS_PREFIX.length);
      if (!PROGRESS_KEY_RE.test(shortKey)) continue;
      const raw = window.localStorage.getItem(k);
      if (!raw) continue;
      try {
        result[shortKey] = normalizeV2ThemeProgress(JSON.parse(raw));
      } catch {
        // Ignorer les entrées corrompues
      }
    }
  } catch {
    // Stockage local indisponible
  }
  return result;
}

export function readActivity() {
  try {
    const raw = window.localStorage.getItem(ACTIVITY_STORAGE_KEY);
    if (!raw) return { days: {} };
    const parsed = JSON.parse(raw);
    const days = {};
    if (isPlainObject(parsed?.days)) {
      for (const [dayKey, entry] of Object.entries(parsed.days)) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(dayKey) || !isPlainObject(entry)) continue;
        days[dayKey] = {
          cards_reviewed: Math.max(0, Math.floor(Number(entry.cards_reviewed) || 0)),
          quiz_answered: Math.max(0, Math.floor(Number(entry.quiz_answered) || 0)),
          themes_touched: Array.isArray(entry.themes_touched)
            ? entry.themes_touched.filter((t) => typeof t === "string" && PROGRESS_KEY_RE.test(t))
            : [],
        };
      }
    }
    return { days };
  } catch {
    return { days: {} };
  }
}

function pruneActivityDays(daysObj) {
  const sortedKeys = Object.keys(daysObj).sort();
  if (sortedKeys.length <= MAX_ACTIVITY_DAYS) return daysObj;
  const kept = {};
  for (const key of sortedKeys.slice(-MAX_ACTIVITY_DAYS)) {
    kept[key] = daysObj[key];
  }
  return kept;
}

export function writeActivity(activityObj) {
  const days = pruneActivityDays(isPlainObject(activityObj?.days) ? activityObj.days : {});
  try {
    window.localStorage.setItem(ACTIVITY_STORAGE_KEY, JSON.stringify({ days }));
  } catch {
    // Stockage local indisponible
  }
}

export function recordDailyActivity(
  { cardsDelta = 0, quizDelta = 0, themeKey = null },
  now = Date.now()
) {
  const activity = readActivity();
  const dayKey = toLocalDateKey(now);
  const current = activity.days[dayKey] || {
    cards_reviewed: 0,
    quiz_answered: 0,
    themes_touched: [],
  };
  current.cards_reviewed += Math.max(0, Math.floor(cardsDelta));
  current.quiz_answered += Math.max(0, Math.floor(quizDelta));
  if (themeKey && PROGRESS_KEY_RE.test(themeKey) && !current.themes_touched.includes(themeKey)) {
    current.themes_touched.push(themeKey);
  }
  activity.days[dayKey] = current;
  writeActivity(activity);
}

export function getOpenFlaggedItemIds() {
  const set = new Set();
  for (const entry of readFlags()) {
    if (entry && entry.status === "open" && typeof entry.item_id === "string") {
      set.add(entry.item_id);
    }
  }
  return set;
}

/**
 * Comptage synchrone (< 1 ms, zéro requête réseau) des cartes dues et thèmes actifs
 * pour la pastille de l'en-tête et le bandeau de reprise sur l'accueil.
 */
export function summarizeLocalProgressSync(now = Date.now()) {
  const all = readAllProgress();
  const flaggedIds = getOpenFlaggedItemIds();
  let dueCards = 0;
  let dueQuizzes = 0;
  let dueThemes = 0;
  let pausedThemes = 0;
  let studiedThemes = 0;
  let studiedCards = 0;
  let studiedQuizzes = 0;
  let firstDueThemeKey = null;

  for (const [themeKey, entry] of Object.entries(all)) {
    const cardEntries = Object.entries(entry.cards || {});
    const quizEntries = Object.entries(entry.quiz?.items || {});
    const isPaused = Boolean(entry.srs_paused);
    if (isPaused) pausedThemes += 1;

    let themeDueCards = 0;
    for (const [itemId, cardState] of cardEntries) {
      if (flaggedIds.has(itemId)) continue;
      studiedCards += 1;
      if (!isPaused && isCardDueNowOrLearnAhead(cardState, now)) {
        dueCards += 1;
        themeDueCards += 1;
      }
    }

    let themeDueQuizzes = 0;
    for (const [itemId, qRec] of quizEntries) {
      if (flaggedIds.has(itemId) || !qRec || qRec.attempts <= 0) continue;
      studiedQuizzes += 1;
      if (!isPaused && qRec.srs && isCardDueNowOrLearnAhead(qRec.srs, now)) {
        dueQuizzes += 1;
        themeDueQuizzes += 1;
      }
    }

    if (themeDueCards > 0 || themeDueQuizzes > 0) {
      dueThemes += 1;
      if (!firstDueThemeKey) firstDueThemeKey = themeKey;
    }
    if (cardEntries.length > 0 || entry.quiz) {
      studiedThemes += 1;
    }
  }

  return {
    dueCards,
    dueQuizzes,
    totalDue: dueCards + dueQuizzes,
    dueThemes,
    pausedThemes,
    studiedThemes,
    studiedCards,
    studiedQuizzes,
    firstDueThemeKey,
  };
}

/**
 * Calcule de façon synchrone (< 1 ms, zéro requête réseau) le palier d'étoiles (`0..3`)
 * d'un thème pour l'affichage sur les pages matière (`subject.html`), en excluant les items
 * en quarantaine et en gérant le repli rétrocompatible v1.
 */
export function computeStoredThemeTierSync(themeKey, totalItems, now = Date.now()) {
  if (!PROGRESS_KEY_RE.test(themeKey) || !Number.isFinite(totalItems) || totalItems <= 0) {
    return 0;
  }
  const entry = readThemeProgress(themeKey);
  const flaggedIds = getOpenFlaggedItemIds();

  let openFlagsForTheme = 0;
  for (const flag of readFlags()) {
    if (
      flag &&
      flag.status === "open" &&
      `${flag.cycle}:${flag.subject}:${flag.theme_slug}` === themeKey
    ) {
      openFlagsForTheme += 1;
    }
  }
  const activeTotal = Math.max(0, Math.floor(totalItems) - openFlagsForTheme);
  if (activeTotal <= 0) return 0;

  const buckets = { new: 0, learning: 0, consolidating: 0, mastered: 0 };
  for (const [itemId, cardState] of Object.entries(entry.cards || {})) {
    if (flaggedIds.has(itemId)) continue;
    const b = getProgressBucket(cardState, now);
    if (b !== "new") buckets[b] += 1;
  }

  let quizAnsweredCount = 0;
  for (const [itemId, qRec] of Object.entries(entry.quiz?.items || {})) {
    if (flaggedIds.has(itemId) || !qRec || qRec.attempts <= 0) continue;
    quizAnsweredCount += 1;
    const b = getProgressBucket(qRec.srs, now);
    if (b !== "new") buckets[b] += 1;
  }

  if (quizAnsweredCount === 0 && entry.quiz && entry.quiz.total > 0) {
    const fallbackPassed = Math.max(0, entry.quiz.best_score || 0);
    const alreadyValidated = buckets.mastered + buckets.consolidating + buckets.learning;
    buckets.learning += Math.min(Math.max(0, activeTotal - alreadyValidated), fallbackPassed);
  }

  return computeTierFromBuckets(buckets, activeTotal);
}

export function buildBackupV2Payload() {
  const seenBadges = getSeenBadges();
  return {
    schema: "osarai-backup-v2",
    exported_at: new Date().toISOString(),
    grade: getGrade(),
    theme: getStoredTheme(),
    weekly_goal_days: getWeeklyGoalDays(),
    seen_badges: Array.isArray(seenBadges) ? seenBadges : [],
    progress: readAllProgress(),
    activity: readActivity(),
    flags: readFlags(),
  };
}

export function inspectBackupPayload(rawObj) {
  if (!isPlainObject(rawObj)) {
    return { valid: false, error: "Le fichier JSON ne contient pas un objet valide." };
  }
  const schema = rawObj.schema;
  if (schema !== "osarai-backup-v1" && schema !== "osarai-backup-v2") {
    return {
      valid: false,
      error: "Format non reconnu (attendu : osarai-backup-v1 ou osarai-backup-v2).",
    };
  }
  if (!VALID_GRADES.has(rawObj.grade)) {
    return { valid: false, error: "Champ `grade` absent ou invalide dans la sauvegarde." };
  }
  if (typeof rawObj.exported_at !== "string" || !Number.isFinite(Date.parse(rawObj.exported_at))) {
    return { valid: false, error: "Date d'exportation (`exported_at`) absente ou invalide." };
  }
  if (!isPlainObject(rawObj.progress)) {
    return { valid: false, error: "Champ `progress` absent ou invalide." };
  }
  if (!Array.isArray(rawObj.flags)) {
    return { valid: false, error: "Champ `flags` absent ou invalide." };
  }

  const normalizedProgress = {};
  let cardsCount = 0;
  let quizThemesCount = 0;

  for (const [key, val] of Object.entries(rawObj.progress)) {
    if (!PROGRESS_KEY_RE.test(key) || !isPlainObject(val)) {
      return { valid: false, error: `Clé de progression invalide détectée : ${key}` };
    }
    const normTheme =
      schema === "osarai-backup-v1" ? convertV1ThemeToV2(val) : normalizeV2ThemeProgress(val);
    normalizedProgress[key] = normTheme;
    cardsCount += Object.keys(normTheme.cards).length;
    if (normTheme.quiz) quizThemesCount += 1;
  }

  const normalizedDays = {};
  if (schema === "osarai-backup-v2" && isPlainObject(rawObj.activity?.days)) {
    for (const [dayKey, entry] of Object.entries(rawObj.activity.days)) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(dayKey) || !isPlainObject(entry)) continue;
      normalizedDays[dayKey] = {
        cards_reviewed: Math.max(0, Math.floor(Number(entry.cards_reviewed) || 0)),
        quiz_answered: Math.max(0, Math.floor(Number(entry.quiz_answered) || 0)),
        themes_touched: Array.isArray(entry.themes_touched)
          ? entry.themes_touched.filter((t) => typeof t === "string" && PROGRESS_KEY_RE.test(t))
          : [],
      };
    }
  }

  const safeTheme = rawObj.theme === "light" || rawObj.theme === "dark" ? rawObj.theme : null;
  const safeFlags = rawObj.flags.filter((f) => isPlainObject(f) && typeof f.item_id === "string");
  const safeWeeklyGoal =
    rawObj.weekly_goal_days !== undefined && Number.isFinite(Number(rawObj.weekly_goal_days))
      ? clampWeeklyGoalDays(rawObj.weekly_goal_days)
      : null;
  const safeSeenBadges = Array.isArray(rawObj.seen_badges)
    ? sanitizeBadgeKeys(rawObj.seen_badges)
    : null;

  return {
    valid: true,
    schema,
    exported_at: rawObj.exported_at,
    themesCount: Object.keys(normalizedProgress).length,
    cardsCount,
    quizThemesCount,
    flagsCount: safeFlags.length,
    normalized: {
      grade: rawObj.grade,
      theme: safeTheme,
      weekly_goal_days: safeWeeklyGoal,
      seen_badges: safeSeenBadges,
      progress: normalizedProgress,
      activity: { days: pruneActivityDays(normalizedDays) },
      flags: safeFlags,
    },
  };
}

function mergeCardRecords(localCard, incomingCard) {
  if (!localCard) return incomingCard;
  if (!incomingCard) return localCard;
  const localTs = localCard.last_review ? Date.parse(localCard.last_review) : 0;
  const inTs = incomingCard.last_review ? Date.parse(incomingCard.last_review) : 0;
  const hadAgain = Boolean(
    localCard.had_again ||
      incomingCard.had_again ||
      localCard.lapses > 0 ||
      incomingCard.lapses > 0
  );
  if (inTs > localTs) return { ...incomingCard, had_again: hadAgain };
  if (localTs > inTs) return { ...localCard, had_again: hadAgain };
  const winner = incomingCard.reps > localCard.reps ? incomingCard : localCard;
  return { ...winner, had_again: hadAgain };
}

function mergeQuizRecords(localQuiz, incomingQuiz) {
  if (!localQuiz) return incomingQuiz;
  if (!incomingQuiz) return localQuiz;
  const localTs = Date.parse(localQuiz.updated_at || "") || 0;
  const inTs = Date.parse(incomingQuiz.updated_at || "") || 0;
  const newest = inTs >= localTs ? incomingQuiz : localQuiz;

  const mergedItems = { ...(localQuiz.items || {}) };
  for (const [id, inItem] of Object.entries(incomingQuiz.items || {})) {
    const loc = mergedItems[id];
    if (!loc) {
      mergedItems[id] = inItem;
    } else {
      const locItemTs = Date.parse(loc.updated_at || "") || 0;
      const inItemTs = Date.parse(inItem.updated_at || "") || 0;
      mergedItems[id] = {
        attempts: Math.max(loc.attempts, inItem.attempts),
        correct: Math.max(loc.correct, inItem.correct),
        last_ok: inItemTs >= locItemTs ? inItem.last_ok : loc.last_ok,
        updated_at: inItemTs >= locItemTs ? inItem.updated_at : loc.updated_at,
        srs: mergeCardRecords(loc.srs, inItem.srs),
      };
    }
  }

  const seenAttemptKeys = new Set();
  const combinedAttempts = [];
  for (const att of [...(localQuiz.attempts || []), ...(incomingQuiz.attempts || [])]) {
    const k = `${att.date}|${att.score}|${att.answered}|${att.total}`;
    if (seenAttemptKeys.has(k)) continue;
    seenAttemptKeys.add(k);
    combinedAttempts.push(att);
  }
  combinedAttempts.sort((a, b) => (Date.parse(a.date) || 0) - (Date.parse(b.date) || 0));

  return {
    best_score: Math.max(localQuiz.best_score || 0, incomingQuiz.best_score || 0),
    total: Math.max(localQuiz.total || 0, incomingQuiz.total || 0),
    missed_ids: [...(newest.missed_ids || [])],
    updated_at: newest.updated_at,
    items: mergedItems,
    attempts: combinedAttempts.slice(-MAX_QUIZ_ATTEMPTS),
  };
}

function clearProgressKeysByPredicate(predicate) {
  try {
    const toRemove = [];
    for (let i = 0; i < window.localStorage.length; i += 1) {
      const k = window.localStorage.key(i);
      if (!k) continue;
      if (k.startsWith(V2_PROGRESS_PREFIX)) {
        const shortKey = k.slice(V2_PROGRESS_PREFIX.length);
        if (predicate(shortKey)) toRemove.push(k);
      } else if (k.startsWith(V1_PROGRESS_PREFIX)) {
        const shortKey = k.slice(V1_PROGRESS_PREFIX.length);
        if (predicate(shortKey)) toRemove.push(k);
      }
    }
    for (const k of toRemove) {
      window.localStorage.removeItem(k);
    }
    return toRemove.length;
  } catch {
    return 0;
  }
}

export function applyBackupPayload(normalized, mode = "merge") {
  const safeMode = mode === "replace" ? "replace" : "merge";

  if (safeMode === "replace") {
    clearProgressKeysByPredicate(() => true);
    for (const [shortKey, val] of Object.entries(normalized.progress)) {
      try {
        window.localStorage.setItem(`${V2_PROGRESS_PREFIX}${shortKey}`, JSON.stringify(val));
      } catch {
        // Ignorer si quota plein
      }
    }
    writeActivity(normalized.activity);
    writeFlags(normalized.flags);
  } else {
    const localAll = readAllProgress();
    for (const [shortKey, incoming] of Object.entries(normalized.progress)) {
      const local = localAll[shortKey] || { cards: {}, quiz: null, srs_paused: false };
      const mergedCards = { ...local.cards };
      for (const [itemId, card] of Object.entries(incoming.cards || {})) {
        mergedCards[itemId] = mergeCardRecords(mergedCards[itemId], card);
      }
      const mergedQuiz = mergeQuizRecords(local.quiz, incoming.quiz);
      try {
        window.localStorage.setItem(
          `${V2_PROGRESS_PREFIX}${shortKey}`,
          JSON.stringify({
            cards: mergedCards,
            quiz: mergedQuiz,
            srs_paused: Boolean(local.srs_paused || incoming.srs_paused),
          })
        );
      } catch {
        // Ignorer si quota plein
      }
    }

    const localAct = readActivity();
    for (const [dayKey, inDay] of Object.entries(normalized.activity?.days || {})) {
      const locDay = localAct.days[dayKey];
      if (!locDay) {
        localAct.days[dayKey] = inDay;
      } else {
        const touched = new Set([...locDay.themes_touched, ...inDay.themes_touched]);
        localAct.days[dayKey] = {
          cards_reviewed: Math.max(locDay.cards_reviewed, inDay.cards_reviewed),
          quiz_answered: Math.max(locDay.quiz_answered, inDay.quiz_answered),
          themes_touched: [...touched],
        };
      }
    }
    writeActivity(localAct);

    const mergedFlagsMap = new Map();
    for (const entry of [...readFlags(), ...normalized.flags]) {
      const fKey = `${entry.item_id}|${entry.content_hash || ""}`;
      const existing = mergedFlagsMap.get(fKey);
      if (
        !existing ||
        (Date.parse(entry.flagged_at || "") || 0) >= (Date.parse(existing.flagged_at || "") || 0)
      ) {
        mergedFlagsMap.set(fKey, entry);
      }
    }
    writeFlags([...mergedFlagsMap.values()]);
  }

  if (normalized.grade) {
    setGrade(normalized.grade);
  }
  if (safeMode === "replace" && normalized.theme !== undefined) {
    setStoredTheme(normalized.theme);
  }

  const nextMeta = { ...readMeta() };
  if (safeMode === "replace") {
    if (normalized.weekly_goal_days !== null && normalized.weekly_goal_days !== undefined) {
      nextMeta.weekly_goal_days = clampWeeklyGoalDays(normalized.weekly_goal_days);
    }
    if (Array.isArray(normalized.seen_badges)) {
      nextMeta.seen_badges = sanitizeBadgeKeys(normalized.seen_badges);
    } else {
      delete nextMeta.seen_badges;
    }
  } else {
    if (
      nextMeta.weekly_goal_days === undefined &&
      normalized.weekly_goal_days !== null &&
      normalized.weekly_goal_days !== undefined
    ) {
      nextMeta.weekly_goal_days = clampWeeklyGoalDays(normalized.weekly_goal_days);
    }
    if (Array.isArray(normalized.seen_badges) || Array.isArray(nextMeta.seen_badges)) {
      nextMeta.seen_badges = sanitizeBadgeKeys([
        ...(Array.isArray(nextMeta.seen_badges) ? nextMeta.seen_badges : []),
        ...(Array.isArray(normalized.seen_badges) ? normalized.seen_badges : []),
      ]);
    }
  }
  try {
    window.localStorage.setItem(META_STORAGE_KEY, JSON.stringify(nextMeta));
  } catch {
    // Stockage local indisponible
  }

  window.dispatchEvent(new CustomEvent("osarai:progress-changed", { detail: { mode: safeMode } }));
}

export function resetThemeProgress(themeKey) {
  if (!PROGRESS_KEY_RE.test(themeKey)) return;
  clearProgressKeysByPredicate((shortKey) => shortKey === themeKey);
  window.dispatchEvent(new CustomEvent("osarai:progress-changed", { detail: { reset: themeKey } }));
}

export function resetSubjectProgress(cycle, subject) {
  const prefix = `${cycle}:${subject}:`;
  clearProgressKeysByPredicate((shortKey) => shortKey.startsWith(prefix));
  window.dispatchEvent(
    new CustomEvent("osarai:progress-changed", { detail: { reset: `${cycle}:${subject}` } })
  );
}

export function resetAllProgress() {
  clearProgressKeysByPredicate(() => true);
  try {
    window.localStorage.removeItem(ACTIVITY_STORAGE_KEY);
    const meta = readMeta();
    if ("seen_badges" in meta) {
      const nextMeta = { ...meta };
      delete nextMeta.seen_badges;
      window.localStorage.setItem(META_STORAGE_KEY, JSON.stringify(nextMeta));
    }
  } catch {
    // Stockage local indisponible
  }
  window.dispatchEvent(new CustomEvent("osarai:progress-changed", { detail: { reset: "all" } }));
}
