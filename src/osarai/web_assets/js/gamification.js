// Moteur de gamification locale bienveillante (zéro XP) :
// Étoiles de maîtrise (par contenu) + 15 badges multi-niveaux (57 paliers globaux) + régularité hebdomadaire

export const TIER_META = Object.freeze({
  0: Object.freeze({
    tier: 0,
    label: "Non démarré",
    stars: "☆☆☆",
    className: "tier-pill--0",
  }),
  1: Object.freeze({
    tier: 1,
    label: "Découvert",
    stars: "★☆☆",
    className: "tier-pill--1",
  }),
  2: Object.freeze({
    tier: 2,
    label: "Solide",
    stars: "★★☆",
    className: "tier-pill--2",
  }),
  3: Object.freeze({
    tier: 3,
    label: "Maîtrisé",
    stars: "★★★",
    className: "tier-pill--3",
  }),
});

export const BADGE_RANK_META = Object.freeze({
  0: Object.freeze({
    level: 0,
    roman: "",
    name: "Verrouillé",
    pillLabel: "Verrouillé",
    className: "badge-rank--0",
  }),
  1: Object.freeze({
    level: 1,
    roman: "I",
    name: "Bronze",
    pillLabel: "I · Bronze",
    className: "badge-rank--1",
  }),
  2: Object.freeze({
    level: 2,
    roman: "II",
    name: "Argent",
    pillLabel: "II · Argent",
    className: "badge-rank--2",
  }),
  3: Object.freeze({
    level: 3,
    roman: "III",
    name: "Or",
    pillLabel: "III · Or",
    className: "badge-rank--3",
  }),
  4: Object.freeze({
    level: 4,
    roman: "IV",
    name: "Platine",
    pillLabel: "IV · Platine",
    className: "badge-rank--4",
  }),
  unique: Object.freeze({
    level: 1,
    roman: "",
    name: "Obtenu",
    pillLabel: "Obtenu ✓",
    className: "badge-rank--unique",
  }),
});

export const BADGE_FAMILIES = Object.freeze([
  Object.freeze({ id: "launch", label: "Premiers pas & volume" }),
  Object.freeze({ id: "mastery", label: "Étoiles & mémoire durable" }),
  Object.freeze({ id: "regularity", label: "Régularité & persévérance" }),
  Object.freeze({ id: "curiosity", label: "Curiosité & méthode" }),
]);

const WEEKDAY_SHORT_FR = Object.freeze(["L", "M", "M", "J", "V", "S", "D"]);
const WEEKDAY_FULL_FR = Object.freeze([
  "Lundi",
  "Mardi",
  "Mercredi",
  "Jeudi",
  "Vendredi",
  "Samedi",
  "Dimanche",
]);
const DATE_KEY_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

function hasTemporalPlainDate() {
  return (
    typeof globalThis.Temporal !== "undefined" &&
    typeof globalThis.Temporal.PlainDate?.from === "function"
  );
}

function pad2(n) {
  return String(n).padStart(2, "0");
}

function formatYmd(year, month, day) {
  return `${year}-${pad2(month)}-${pad2(day)}`;
}

function toPlainDateKeyFromMs(nowMs = Date.now()) {
  const d = nowMs instanceof Date ? nowMs : new Date(nowMs);
  return formatYmd(d.getFullYear(), d.getMonth() + 1, d.getDate());
}

/**
 * Retourne la clé `YYYY-MM-DD` du lundi de la semaine contenant `dateKey`.
 * Utilise `Temporal.PlainDate` en amélioration progressive, avec repli local à midi
 * (immunisé contre les changements d'heure d'été/hiver).
 */
export function getMondayKeyForDateKey(dateKey) {
  const match = DATE_KEY_RE.exec(String(dateKey || ""));
  if (!match) return null;
  if (hasTemporalPlainDate()) {
    try {
      const pd = globalThis.Temporal.PlainDate.from(dateKey);
      return pd.subtract({ days: pd.dayOfWeek - 1 }).toString();
    } catch {
      return null;
    }
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const dt = new Date(year, month - 1, day, 12, 0, 0);
  if (Number.isNaN(dt.getTime())) return null;
  const offsetFromMonday = (dt.getDay() + 6) % 7;
  dt.setDate(dt.getDate() - offsetFromMonday);
  return formatYmd(dt.getFullYear(), dt.getMonth() + 1, dt.getDate());
}

function addDaysToDateKey(dateKey, deltaDays) {
  const match = DATE_KEY_RE.exec(String(dateKey || ""));
  if (!match) return dateKey;
  if (hasTemporalPlainDate()) {
    try {
      return globalThis.Temporal.PlainDate.from(dateKey)
        .add({ days: deltaDays })
        .toString();
    } catch {
      // Poursuivre avec le repli local
    }
  }
  const dt = new Date(
    Number(match[1]),
    Number(match[2]) - 1,
    Number(match[3]) + deltaDays,
    12,
    0,
    0
  );
  return formatYmd(dt.getFullYear(), dt.getMonth() + 1, dt.getDate());
}

/**
 * Calcule le palier d'étoiles (`0..3`) d'une notion clé ou d'un thème à partir
 * des effectifs SRS (`buckets`) et du nombre total d'items actifs (`Cartes + QCM`).
 */
export function computeTierFromBuckets(buckets, totalItems) {
  if (!buckets || !Number.isFinite(totalItems) || totalItems <= 0) return 0;
  const mastered = Math.max(0, Number(buckets.mastered) || 0);
  const consolidating = Math.max(0, Number(buckets.consolidating) || 0);
  const learning = Math.max(0, Number(buckets.learning) || 0);
  const consolidated = mastered + consolidating;
  const validated = consolidated + learning;

  if (mastered / totalItems >= 0.85) return 3;
  if (validated / totalItems >= 0.75 && consolidated / totalItems >= 0.5) return 2;
  if (validated / totalItems >= 0.5) return 1;
  return 0;
}

/**
 * Calcule la régularité hebdomadaire bienveillante (semaines lundi–dimanche,
 * 0 pénalité lors des vacances ou absences).
 */
export function computeWeeklyRegularity(activity, goalDays = 3, nowMs = Date.now()) {
  const safeGoal = Math.min(5, Math.max(2, Math.floor(Number(goalDays) || 3)));
  const daysObj = activity && typeof activity.days === "object" ? activity.days : {};

  const activeDaySet = new Set();
  const weekCounts = new Map();

  for (const [dayKey, entry] of Object.entries(daysObj)) {
    if (!DATE_KEY_RE.test(dayKey) || !entry || typeof entry !== "object") continue;
    const total =
      Math.max(0, Math.floor(Number(entry.cards_reviewed) || 0)) +
      Math.max(0, Math.floor(Number(entry.quiz_answered) || 0));
    if (total < 1) continue;
    activeDaySet.add(dayKey);
    const mondayKey = getMondayKeyForDateKey(dayKey);
    if (mondayKey) {
      weekCounts.set(mondayKey, (weekCounts.get(mondayKey) || 0) + 1);
    }
  }

  const todayKey = toPlainDateKeyFromMs(nowMs);
  const currentMondayKey = getMondayKeyForDateKey(todayKey) || todayKey;
  const currentWeekDays = [];
  for (let i = 0; i < 7; i += 1) {
    const dateKey = addDaysToDateKey(currentMondayKey, i);
    currentWeekDays.push({
      shortLabel: WEEKDAY_SHORT_FR[i],
      fullLabel: WEEKDAY_FULL_FR[i],
      dateKey,
      active: activeDaySet.has(dateKey),
      isToday: dateKey === todayKey,
    });
  }

  const currentWeekActiveCount = currentWeekDays.filter((d) => d.active).length;
  const currentWeekDone = currentWeekActiveCount >= safeGoal;
  let completedWeeksCount = 0;
  for (const count of weekCounts.values()) {
    if (count >= safeGoal) completedWeeksCount += 1;
  }

  return {
    goalDays: safeGoal,
    currentWeekDays,
    currentWeekActiveCount,
    currentWeekDone,
    completedWeeksCount,
    totalActiveDays: activeDaySet.size,
  };
}

function formatPipsString(level, maxLevel) {
  let out = "";
  for (let i = 1; i <= maxLevel; i += 1) {
    out += i <= level ? "●" : "○";
  }
  return out;
}

function buildBadgeRecord(spec, current, detailNote = "") {
  const safeCurrent = Math.max(0, Math.floor(Number(current) || 0));
  const isUnique = Boolean(spec.isUnique);
  const thresholds = spec.thresholds;
  const maxLevel = isUnique ? 1 : thresholds.length;

  let level = 0;
  for (const t of thresholds) {
    if (safeCurrent >= t) level += 1;
  }

  const rankMeta = isUnique
    ? level >= 1
      ? BADGE_RANK_META.unique
      : BADGE_RANK_META[0]
    : BADGE_RANK_META[level];
  const nextRankMeta =
    level < maxLevel
      ? isUnique
        ? BADGE_RANK_META.unique
        : BADGE_RANK_META[level + 1]
      : null;
  const nextTarget =
    level < maxLevel ? thresholds[level] : thresholds[thresholds.length - 1];

  const unlockedKeys = [];
  for (let lvl = 1; lvl <= level; lvl += 1) {
    unlockedKeys.push(`${spec.id}:${lvl}`);
  }

  const unitLabel = safeCurrent > 1 ? spec.unitPlural : spec.unitSingular;
  let progressText = "";
  if (isUnique) {
    progressText =
      level >= 1 ? "Acquis ✓" : `${safeCurrent} / ${nextTarget} ${spec.unitSingular}`;
  } else if (level >= maxLevel) {
    progressText = `Niveau maximal atteint ✓ (${safeCurrent} ${unitLabel})`;
  } else {
    progressText = `Prochain palier ${nextRankMeta.name} : ${safeCurrent} / ${nextTarget}`;
  }

  return {
    id: spec.id,
    family: spec.family,
    icon: spec.icon,
    title: spec.title,
    description: spec.description,
    isUnique,
    thresholds,
    level,
    maxLevel,
    unlocked: level > 0,
    rankMeta,
    nextRankMeta,
    current: safeCurrent,
    nextTarget,
    progressValue: Math.min(safeCurrent, nextTarget),
    pipsText: isUnique ? "" : formatPipsString(level, maxLevel),
    progressText,
    detailNote,
    unlockedKeys,
  };
}

/**
 * Calcule l'ensemble des étoiles (sur le niveau actif) et la collection globale
 * des 15 badges multi-niveaux (57 paliers débloquables sur tout le profil local).
 */
export function computeGamificationSummary({
  allThemeStats = [],
  scopedThemeStats = [],
  activity = { days: {} },
  goalDays = 3,
  nowMs = Date.now(),
}) {
  const weekly = computeWeeklyRegularity(activity, goalDays, nowMs);

  // 1. Étoiles sur le niveau actif (sélectionné dans l'en-tête)
  let scopedStarsEarned = 0;
  const scopedStarsPossible = scopedThemeStats.length * 3;
  let scopedTier1 = 0;
  let scopedTier2 = 0;
  let scopedTier3 = 0;
  let scopedStarredConcepts = 0;
  let scopedTotalConcepts = 0;

  for (const st of scopedThemeStats) {
    const t = st.tier || 0;
    scopedStarsEarned += t;
    if (t === 1) scopedTier1 += 1;
    else if (t === 2) scopedTier2 += 1;
    else if (t === 3) scopedTier3 += 1;

    for (const cs of st.concepts || []) {
      scopedTotalConcepts += 1;
      if ((cs.tier || 0) >= 1) scopedStarredConcepts += 1;
    }
  }

  // 2. Agrégats globaux (toutes classes & matières confondues) pour le carnet de badges
  let cardsValidatedAll = 0;
  let quizValidatedAll = 0;
  let consolidatedAll = 0;
  let masteredAll = 0;
  let starredConceptsAll = 0;
  let perfectQuizzesAll = 0;
  let themesTier1PlusAll = 0;
  let themesTier2PlusAll = 0;
  let themesTier3All = 0;
  let perseveranceAll = 0;

  const subjectValidatedMap = new Map();
  const subjectStarredThemesMap = new Map();

  for (const st of allThemeStats) {
    const subjectSlug = st.theme?.subject || "unknown";
    const t = st.tier || 0;
    cardsValidatedAll += st.cardsValidated || 0;
    quizValidatedAll += st.quizValidated || 0;
    consolidatedAll +=
      (st.buckets?.consolidating || 0) +
      (st.buckets?.mastered || 0) +
      (st.quizBuckets?.consolidating || 0) +
      (st.quizBuckets?.mastered || 0);
    masteredAll += (st.buckets?.mastered || 0) + (st.quizBuckets?.mastered || 0);
    perseveranceAll += st.perseveranceCount || 0;
    perfectQuizzesAll += st.perfectQuizCount || 0;

    if (t >= 1) {
      themesTier1PlusAll += 1;
      subjectStarredThemesMap.set(
        subjectSlug,
        (subjectStarredThemesMap.get(subjectSlug) || 0) + 1
      );
    }
    if (t >= 2) themesTier2PlusAll += 1;
    if (t >= 3) themesTier3All += 1;

    for (const cs of st.concepts || []) {
      if ((cs.tier || 0) >= 1) starredConceptsAll += 1;
    }

    subjectValidatedMap.set(
      subjectSlug,
      (subjectValidatedMap.get(subjectSlug) || 0) + (st.totalValidated || 0)
    );
  }

  const totalValidatedAll = cardsValidatedAll + quizValidatedAll;
  const balancedCount = Math.min(cardsValidatedAll, quizValidatedAll);

  let subjectsExploredCount = 0;
  for (const val of subjectValidatedMap.values()) {
    if (val >= 5) subjectsExploredCount += 1;
  }

  let specialistMaxThemes = 0;
  for (const count of subjectStarredThemesMap.values()) {
    if (count > specialistMaxThemes) specialistMaxThemes = count;
  }

  const badges = [
    // Famille 1 — Premiers pas & volume (4 badges · 13 paliers)
    buildBadgeRecord(
      {
        id: "first_spark",
        family: "launch",
        icon: "🌱",
        title: "Premier déclic",
        description: "Valider une première carte mémoire ou question QCM.",
        isUnique: true,
        thresholds: [1],
        unitSingular: "item validé",
        unitPlural: "items validés",
      },
      totalValidatedAll
    ),
    buildBadgeRecord(
      {
        id: "items_validated",
        family: "launch",
        icon: "🎯",
        title: "Items validés",
        description: "Cumuler des cartes mémoire et questions QCM validées.",
        thresholds: [10, 50, 200, 500],
        unitSingular: "item",
        unitPlural: "items",
      },
      totalValidatedAll
    ),
    buildBadgeRecord(
      {
        id: "starred_concepts",
        family: "launch",
        icon: "🧭",
        title: "Notions étoilées",
        description: "Allumer au moins ★☆☆ sur des notions clés du programme.",
        thresholds: [3, 15, 40, 100],
        unitSingular: "notion",
        unitPlural: "notions",
      },
      starredConceptsAll
    ),
    buildBadgeRecord(
      {
        id: "perfect_quizzes",
        family: "launch",
        icon: "💯",
        title: "Sans-faute QCM",
        description: "Réussir 100 % sur une série QCM d'au moins 8 questions répondues.",
        thresholds: [1, 5, 15, 30],
        unitSingular: "série",
        unitPlural: "séries",
      },
      perfectQuizzesAll
    ),

    // Famille 2 — Étoiles & mémoire durable (5 badges · 20 paliers)
    buildBadgeRecord(
      {
        id: "themes_tier1",
        family: "mastery",
        icon: "⭐",
        title: "Chapitres découverts",
        description: "Obtenir au moins ★☆☆ (Découvert) sur des chapitres.",
        thresholds: [1, 5, 12, 25],
        unitSingular: "chapitre",
        unitPlural: "chapitres",
      },
      themesTier1PlusAll
    ),
    buildBadgeRecord(
      {
        id: "items_consolidating",
        family: "mastery",
        icon: "🔷",
        title: "Consolidations",
        description: "Faire passer des items en consolidation ou maîtrisés (≥ 7 j).",
        thresholds: [10, 50, 150, 400],
        unitSingular: "item",
        unitPlural: "items",
      },
      consolidatedAll
    ),
    buildBadgeRecord(
      {
        id: "themes_tier2",
        family: "mastery",
        icon: "🌟",
        title: "Chapitres solides",
        description: "Obtenir au moins ★★☆ (Solide) sur des chapitres.",
        thresholds: [1, 3, 10, 20],
        unitSingular: "chapitre",
        unitPlural: "chapitres",
      },
      themesTier2PlusAll
    ),
    buildBadgeRecord(
      {
        id: "items_mastered",
        family: "mastery",
        icon: "💎",
        title: "Mémoire longue",
        description: "Ancrer durablement des items au palier Maîtrisé (≥ 21 j).",
        thresholds: [10, 50, 150, 400],
        unitSingular: "item",
        unitPlural: "items",
      },
      masteredAll
    ),
    buildBadgeRecord(
      {
        id: "themes_tier3",
        family: "mastery",
        icon: "🏆",
        title: "Chapitres maîtrisés",
        description: "Obtenir ★★★ (Maîtrisé) sur des chapitres entiers.",
        thresholds: [1, 3, 8, 16],
        unitSingular: "chapitre",
        unitPlural: "chapitres",
      },
      themesTier3All
    ),

    // Famille 3 — Régularité & persévérance (3 badges · 12 paliers)
    buildBadgeRecord(
      {
        id: "weeks_completed",
        family: "regularity",
        icon: "📅",
        title: "Semaines réussies",
        description: "Atteindre son objectif hebdomadaire (même non consécutives).",
        thresholds: [1, 4, 12, 25],
        unitSingular: "semaine",
        unitPlural: "semaines",
      },
      weekly.completedWeeksCount
    ),
    buildBadgeRecord(
      {
        id: "active_days",
        family: "regularity",
        icon: "📆",
        title: "Jours de révision",
        description: "Cumuler des journées avec au moins une révision effectuée.",
        thresholds: [5, 20, 60, 120],
        unitSingular: "jour",
        unitPlural: "jours",
      },
      weekly.totalActiveDays
    ),
    buildBadgeRecord(
      {
        id: "perseverance",
        family: "regularity",
        icon: "🔁",
        title: "Persévérance",
        description: "Corriger et valider des cartes ou QCM précédemment ratés.",
        thresholds: [5, 20, 50, 100],
        unitSingular: "erreur corrigée",
        unitPlural: "erreurs corrigées",
      },
      perseveranceAll
    ),

    // Famille 4 — Curiosité & méthode (3 badges · 12 paliers)
    buildBadgeRecord(
      {
        id: "balanced_practice",
        family: "curiosity",
        icon: "⚖️",
        title: "Équilibre Cartes & QCM",
        description: "Valider autant de cartes mémoire que de questions QCM.",
        thresholds: [10, 50, 150, 300],
        unitSingular: "paire",
        unitPlural: "paires",
      },
      balancedCount,
      `Cartes : ${cardsValidatedAll} · QCM : ${quizValidatedAll}`
    ),
    buildBadgeRecord(
      {
        id: "subjects_explored",
        family: "curiosity",
        icon: "🌍",
        title: "Polyvalent",
        description: "Valider au moins 5 items dans plusieurs disciplines différentes.",
        thresholds: [2, 3, 5, 8],
        unitSingular: "discipline",
        unitPlural: "disciplines",
      },
      subjectsExploredCount
    ),
    buildBadgeRecord(
      {
        id: "subject_specialist",
        family: "curiosity",
        icon: "📚",
        title: "Spécialiste",
        description: "Allumer ★☆☆ (ou mieux) sur plusieurs chapitres d'une même discipline.",
        thresholds: [3, 6, 12, 16],
        unitSingular: "chapitre",
        unitPlural: "chapitres",
      },
      specialistMaxThemes
    ),
  ];

  const unlockedTiersCount = badges.reduce((acc, b) => acc + b.level, 0);
  const totalTiersCount = badges.reduce((acc, b) => acc + b.maxLevel, 0);
  const activeBadgesCount = badges.filter((b) => b.unlocked).length;

  return {
    stars: {
      earned: scopedStarsEarned,
      possible: scopedStarsPossible,
      tier1Count: scopedTier1,
      tier2Count: scopedTier2,
      tier3Count: scopedTier3,
      starredConceptsCount: scopedStarredConcepts,
      totalConceptsCount: scopedTotalConcepts,
    },
    weekly,
    badges,
    families: BADGE_FAMILIES,
    unlockedTiersCount,
    totalTiersCount,
    activeBadgesCount,
    totalBadgesCount: badges.length,
  };
}

/**
 * Identifie les paliers nouvellement atteints par rapport à `seenKeys`.
 * Si un badge saute plusieurs paliers d'un coup, seul son palier atteint le plus élevé
 * est retenu pour l'annonce visuelle, tandis que toutes les clés acquises sont retournées.
 */
export function detectNewlyUnlockedBadgeTiers(badges, seenKeys) {
  const seenSet = new Set(Array.isArray(seenKeys) ? seenKeys : []);
  const allUnlockedKeys = [];
  const newlyUnlocked = [];

  for (const badge of badges || []) {
    for (const key of badge.unlockedKeys || []) {
      allUnlockedKeys.push(key);
    }
    const freshKeys = (badge.unlockedKeys || []).filter((k) => !seenSet.has(k));
    if (freshKeys.length > 0) {
      newlyUnlocked.push({
        badge,
        highestKey: freshKeys[freshKeys.length - 1],
        rankMeta: badge.rankMeta,
      });
    }
  }

  return { allUnlockedKeys, newlyUnlocked };
}
