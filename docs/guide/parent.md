# Guide Parent — Vie privée, sauvegarde et suivi des révisions

Ce guide est destiné aux parents souhaitant accompagner un collégien dans ses révisions sur Osarai, en comprenant comment les données sont protégées et conservées.

## 1. Zéro compte, zéro cookie, zéro publicité

Osarai a été conçu dès l'origine pour des mineurs de 11 à 15 ans :
- **Aucune inscription** : pas d'adresse e-mail, pas de mot de passe, pas de profil enfant stocké sur un serveur distant.
- **Aucun traceur publicitaire ni réseau social intégré** : aucune donnée de navigation n'est vendue ni transmise à des services tiers.
- **Tout reste sur l'appareil** : les cartes marquées *À revoir*, les meilleurs scores de QCM, les erreurs à retravailler, le niveau choisi et les signalements sont enregistrés uniquement dans la mémoire locale du navigateur (`localStorage`).

## 2. Sauvegarder et transférer la progression

Comme aucun serveur ne stocke les données de votre enfant, il est utile de faire une **sauvegarde régulière** (par exemple avant les grandes vacances ou lors d'un changement d'appareil) :

1. Cliquez sur le menu **Outils** en haut à droite de la page.
2. Cliquez sur **Sauvegarder ma progression** : un petit fichier `osarai-backup-v1.json` est téléchargé sur votre appareil (ordinateur, iCloud Drive, Google Drive, clé USB…).
3. Pour restaurer cette progression sur le même appareil ou sur un autre (par exemple de l'ordinateur familial vers une tablette), ouvrez **Outils → Importer une sauvegarde** et sélectionnez le fichier `.json`.

> **Attention particulière sur iPad et iPhone (Safari / iPadOS)** :
> - Dans un simple onglet Safari, Apple efface automatiquement le stockage local d'un site qui n'a pas été visité pendant **7 jours** (et immédiatement en navigation privée).
> - **Deux bons réflexes** : (1) ajoutez Osarai **Sur l'écran d'accueil** depuis Safari pour bénéficier d'une meilleure persistance, et (2) téléchargez une sauvegarde `osarai-backup-v1.json` avant de passer de l'onglet Safari à l'icône d'écran d'accueil, car iPadOS sépare la mémoire des deux espaces.

## 3. Accompagner une séance de révision efficace

Quelques repères pratiques pour des séances courtes et productives (15 à 20 minutes) :
- **Commencer par la Fiche de Synthèse** : lisez ensemble *L'essentiel à retenir*, les *Méthodes et exercices-types résolus* et les *Pièges fréquents au contrôle*.
- **Enchaîner avec les Cartes Mémoire** : encouragez votre enfant à dire la réponse à voix haute avant de retourner la carte, et à utiliser franchement le bouton **À revoir** dès qu'il hésite. Le filtre **À revoir uniquement** permet ensuite un second passage rapide sur les points fragiles.
- **Terminer par le Quiz QCM** : si une notion du chapitre n'a pas encore été traitée par le professeur, le bouton **Passer (pas encore vu)** évite toute frustration inutile.
- **Matières scientifiques en Cycle 4** : en *SVT*, *Physique-Chimie* et *Technologie*, les professeurs disposent d'une liberté de progression sur les 3 années (`5ème`–`3ème`). Si un chapitre étudié en classe n'apparaît pas sous l'année exacte, basculez le sélecteur **Niveau** en haut sur **Cycle 4 (5e–3e)**.

## 4. Transmettre un signalement d'erreur

Votre enfant n'a pas besoin de compte pour signaler une coquille, une ambiguïté ou un schéma décalé :
1. Pendant la séance, il touche **Signaler une erreur** sur la carte ou la question concernée (elle est aussitôt mise en quarantaine locale pour ne pas perturber sa révision).
2. En fin de séance, ouvrez le bouton **Signalements** en haut de l'écran :
   - Sur tablette ou smartphone, utilisez **Copier / Partager le signalement** pour vous l'envoyer par message ou e-mail.
   - Depuis un ordinateur disposant d'un compte GitHub, cliquez sur **Ouvrir une Issue GitHub** pour transmettre directement le rapport pré-rempli aux mainteneurs.
3. Dès que l'erreur est corrigée et publiée sur le site, la carte corrigée réapparaît automatiquement dans les révisions de votre enfant.
