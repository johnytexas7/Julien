# Julien.IA

Julien.IA est une application locale d’analyse d’appels d’offres. Elle lit des documents contractuels, extrait les informations importantes, les classe dans des cartes lisibles et exporte un rapport d’analyse.

Julien.IA ne génère plus de soumission, de proposition commerciale, de lettre de présentation, de prix proposé, de contre-prix ou de réponse commerciale automatique.

## Mission Produit

L’application sert à comprendre ce que demande un appel d’offres:

- lire des fichiers PDF, DOCX, XLSX, CSV, TXT et ZIP
- accepter du texte brut collé
- détecter si les documents sont pertinents
- extraire les dates, exigences, documents requis, critères, risques et questions à poser
- afficher chaque section dans une carte dédiée
- ouvrir le détail complet des textes longs
- exporter un rapport d’analyse

Les éléments financiers peuvent être signalés comme éléments à chiffrer par un humain, mais Julien.IA ne propose pas de prix.

## Installation Locale

Prérequis:

- Python 3.11+
- Node.js 20+
- `uv`

Installation backend:

```powershell
uv sync --extra dev --extra api --extra export
```

Installation frontend:

```powershell
cd frontend
npm install
```

## Lancement Sans Navigateur

Option recommandée pour l’état actuel du projet: Electron + React/Vite + backend Python FastAPI local.

```powershell
cd frontend
npm run desktop
```

Cette commande lance automatiquement:

- le backend local Python sur `127.0.0.1:8000`
- l’interface React dans une fenêtre Electron
- un statut visible de l’API locale dans l’interface

L’application n’est pas hébergée et ne dépend pas de Vercel, Chrome, Edge ou Firefox pour être utilisée.

## Lancement Développement

Backend:

```powershell
uv run --extra api julien-ia-api
```

Frontend:

```powershell
cd frontend
npm run dev
```

## Configuration Clé API

La clé API n’est jamais codée en dur.

Dans l’onglet Paramètres IA, l’utilisateur peut:

- choisir le fournisseur
- saisir une clé API
- tester la configuration
- décider ou non de persister la clé localement

Le backend ne renvoie jamais la clé API au frontend. Il indique seulement si une clé est configurée.

Le stockage local se fait dans le dossier d’application local de Julien.IA, configurable par `JULIEN_IA_LOCAL_APP_DIR`. Si aucune clé n’est configurée pour un fournisseur externe, un message d’erreur clair est affiché.

## Formats Supportés

- PDF
- DOCX
- XLSX
- CSV
- TXT
- ZIP contenant plusieurs fichiers supportés
- texte brut collé manuellement

Les fichiers illisibles sont signalés sans interrompre toute l’analyse lorsque les autres fichiers restent exploitables. Les accents français sont conservés en UTF-8.

## Cartes D’analyse

Les cartes principales sont:

- Résumé exécutif
- Identification de l’appel d’offres
- Objet du mandat
- Dates importantes
- Exigences obligatoires
- Exigences techniques
- Exigences administratives
- Documents requis
- Critères d’évaluation
- Livrables attendus
- Risques
- Informations manquantes
- Questions à poser
- Analyse détaillée

Si une information n’est pas trouvée, la carte affiche: `Non trouvé dans les documents soumis.`

Si un document n’est pas pertinent, Julien.IA affiche le type détecté, un résumé du contenu, la raison de classification et le type de document attendu.

## Détails Longs

Les cartes longues affichent un aperçu et proposent `Ouvrir le détail`. Le contenu complet s’ouvre dans une fenêtre de détail.

## Exports

Les exports sont des rapports d’analyse:

- `analyse_complete.json`
- `rapport_analyse.txt`
- `rapport_analyse.docx`
- `rapport_julien_ia.pdf` si l’extra export est disponible
- `grille_conformite.csv`
- `tableaux_julien_ia.xlsx`
- `livrables_julien_ia.zip`
- `journal_traitement.txt`

Aucun export ne contient de section de soumission générée.

## Splash Screen

Au démarrage, le splash screen joue environ 4,6 secondes:

1. fond sombre
2. apparition du pied horizontal
3. montée de la tige verticale
4. apparition du rotor central
5. déploiement des trois pales en J
6. croissance des pales
7. rotation douce du logo
8. ouverture de l’application

En développement, `?splash=1` force la relecture et `?nosplash=1` permet de le désactiver pour les tests.

## Limites Connues

- Le PDF scanné est détecté, mais l’OCR n’est pas inclus.
- Le packaging installable final reste à formaliser avec Electron Builder ou une solution équivalente.
- Les fournisseurs Anthropic, Gemini et Mistral sont déclarés côté factory mais non implémentés comme fournisseurs complets.
- Le test de configuration IA valide la présence du fournisseur et de la clé, mais ne garantit pas toujours un appel réseau complet selon le fournisseur.

## Dépannage

Si le splash n’apparaît pas:

- vérifier que l’application n’est pas ouverte avec `?nosplash=1`
- lancer avec `?splash=1` en développement
- vérifier que `frontend/src/components/SplashScreen.tsx` est monté depuis `App.tsx`
- vérifier les styles `.splash-screen` dans `frontend/src/styles/index.css`

Si le backend est indisponible:

- vérifier le statut `API locale` dans le haut de l’interface
- lancer `uv run --extra api julien-ia-api`
- vérifier que le port `8000` est libre ou définir `JULIEN_IA_BACKEND_PORT`

