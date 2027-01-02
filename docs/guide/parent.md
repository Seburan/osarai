# Guide Parent — Vie privée, sauvegarde et suivi des révisions

Ce guide est destiné aux parents souhaitant accompagner un collégien dans ses révisions sur Osarai, en comprenant comment les données sont protégées et conservées.

## 1. Zéro compte, zéro cookie, zéro publicité

Osarai a été conçu dès l'origine pour des mineurs de 11 à 15 ans :
- **Aucune inscription** : pas d'adresse e-mail, pas de mot de passe, pas de profil enfant stocké sur un serveur distant.
- **Aucun traceur publicitaire ni réseau social intégré** : aucune donnée de navigation n'est vendue ni transmise à des services tiers.
- **Tout reste sur l'appareil** : les planifications de répétition espacée (FSRS), l'historique des QCM, l'activité quotidienne, le niveau choisi et les signalements sont enregistrés uniquement dans la mémoire locale du navigateur (`localStorage`).

## 2. Suivre la progression, sauvegarder et réinitialiser

La page dédiée **Progression** (accessible directement depuis la barre du haut ou via **Outils → Sauvegarder / Gérer mes données**) regroupe le suivi et la gestion des données locales :
- **Suivi pédagogique clair** : consultez en un coup d'œil les cartes et QCM dus aujourd'hui, les compteurs exacts **Cartes mémoire** et **Quiz QCM** (`validés / total`) strictement alignés sur les barres de répartition à `4` couleurs (*Maîtrisées*, *En consolidation*, *En apprentissage*, *Restantes*) au niveau de chaque matière, de chaque chapitre et de chaque **notion clé**, ainsi que le détail de l'activité (cartes + QCM) et l'évolution des scores.
- **Motivation bienveillante sans classement ni pénalité** : les **étoiles de maîtrise** (`★☆☆ Découvert` / `★★☆ Solide` / `★★★ Maîtrisé`) suivent chaque notion clé, chapitre et matière ; un **objectif hebdomadaire réglable** (`2` à `5` jours actifs par semaine, sans perte de compteur pendant les vacances scolaires) et un carnet personnel de **`15` badges multi-niveaux (`57` paliers : `I · Bronze` → `II · Argent` → `III · Or` → `IV · Platine`)** encouragent la régularité et le droit à l'erreur sur toute la durée du collège.
- **Mettre en pause un chapitre après un contrôle** : si un devoir est passé et que votre enfant veut concentrer ses rappels sur les nouveaux chapitres, le bouton **Mettre en pause** masque ses notifications tout en conservant 100 % de l'historique (réactivable en 1 clic dans *Chapitres en pause* avant un bilan ou le Brevet).
- **Exporter une sauvegarde (`osarai-backup-v2.json`)** : dans la section *Gérer mes données locales*, cliquez sur **Exporter ma sauvegarde** pour enregistrer un petit fichier `.json` sur votre appareil (progression SRS, QCM, activité, objectif hebdomadaire, badges déjà annoncés et signalements ; ordinateur, iCloud Drive, Google Drive, clé USB…). Un rappel discret apparaît si aucune sauvegarde n'a été exportée depuis plus de 14 jours.
- **Importer et fusionner (ou remplacer)** : cliquez sur **Importer une sauvegarde** et choisissez un fichier `osarai-backup-v2.json` (les anciennes sauvegardes `osarai-backup-v1.json` restent également compatibles !). Avant d'appliquer l'import, Osarai affiche un aperçu et vous laisse choisir entre **Fusionner** (recommandé : conserve les révisions les plus récentes de chaque appareil) ou **Remplacer** toutes les données locales.
- **Réinitialisation granulaire** : vous pouvez remettre à zéro uniquement **un thème précis**, **une matière complète** ou **toute la progression** après confirmation explicite (utile si deux enfants partagent un appareil ou à la rentrée scolaire).

> **Attention particulière sur iPad et iPhone (Safari / iPadOS)** :
> - Dans un simple onglet Safari, Apple efface automatiquement le stockage local d'un site qui n'a pas été visité pendant **7 jours** (et immédiatement en navigation privée).
> - **Deux bons réflexes** : (1) ajoutez Osarai **Sur l'écran d'accueil** depuis Safari pour bénéficier d'une meilleure persistance, et (2) téléchargez une sauvegarde `osarai-backup-v2.json` avant de passer de l'onglet Safari à l'icône d'écran d'accueil, car iPadOS sépare la mémoire des deux espaces.

## 3. Accompagner une séance de révision efficace

Quelques repères pratiques pour des séances courtes et productives (15 à 20 minutes) :
- **Commencer par la Fiche de Synthèse** : lisez ensemble *L'essentiel à retenir*, les *Méthodes et exercices-types résolus* et les *Pièges fréquents au contrôle*.
- **Enchaîner avec les Cartes Mémoire** : encouragez votre enfant à dire la réponse à voix haute avant de retourner la carte, et à choisir honnêtement parmi les 4 boutons (**À revoir**, **Difficile**, **Bien**, **Facile**). Le mode **À réviser (SRS)** est activé par défaut pour des séances régulières ; la veille d'un devoir, le mode **Toutes (libre)** (avec choix **Par notion** ou **Aléatoire**) permet de tout revoir sans perturber la mémorisation long terme.
- **Terminer par le Quiz QCM** : le mode **À réviser (SRS)** est aussi activé par défaut en séries courtes de 10 questions (les questions déjà réussies s'espacent automatiquement et ne se répètent plus au début de chaque visite). Si une notion du chapitre n'a pas encore été traitée par le professeur, le bouton **Passer (pas encore vu)** évite toute frustration inutile.
- **Matières scientifiques en Cycle 4** : en *SVT*, *Physique-Chimie* et *Technologie*, les professeurs disposent d'une liberté de progression sur les 3 années (`5ème`–`3ème`). Si un chapitre étudié en classe n'apparaît pas sous l'année exacte, basculez le sélecteur **Niveau** en haut sur **Cycle 4 (5e–3e)**.

## 4. Transmettre un signalement d'erreur

Votre enfant n'a pas besoin de compte pour signaler une coquille, une ambiguïté ou un schéma décalé :
1. Pendant la séance, il touche **Signaler une erreur** sur la carte ou la question concernée (elle est aussitôt mise en quarantaine locale pour ne pas perturber sa révision).
2. En fin de séance, ouvrez **Outils → Signalements** en haut à droite (une pastille sur **Outils** rappelle les signalements en attente) :
   - Sur tablette ou smartphone, utilisez **Copier / Partager le signalement** pour vous l'envoyer par message ou e-mail.
   - Depuis un ordinateur disposant d'un compte GitHub, cliquez sur **Ouvrir une Issue GitHub** pour transmettre directement le rapport pré-rempli aux mainteneurs.
3. Dès que l'erreur est corrigée et publiée sur le site, la carte corrigée réapparaît automatiquement dans les révisions de votre enfant.

## 5. Contribuer au projet et réutiliser les ressources

Osarai est un projet libre et participatif hébergé sur **[GitHub (`Seburan/osarai`)](https://github.com/Seburan/osarai)** :
- **Suggérer un chapitre ou une fonctionnalité** : si vous souhaitez voir un chapitre précis ajouté en priorité, proposer une amélioration ergonomique ou contribuer au contenu ou au code, vous pouvez ouvrir une suggestion sur les **[Issues GitHub](https://github.com/Seburan/osarai/issues)** ou consulter le **[Guide de contribution (`CONTRIBUTING.md`)](https://github.com/Seburan/osarai/blob/main/CONTRIBUTING.md)**.
- **Ressources libres en formats ouverts** : tous les cours, cartes mémoire et QCM sont mis à disposition en fichiers texte **Markdown** et **YAML** sous licence `CC BY-SA 4.0`, librement réutilisables pour tout projet éducatif ou associatif.
