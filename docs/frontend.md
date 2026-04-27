# Frontend et design system

## Stack

- React + TypeScript + Vite.
- Tailwind CSS pour les tokens et layouts.
- React Router pour les routes et redirections simples.
- TanStack Query pour les appels API.
- lucide-react pour les icones.

## Direction produit

L'interface est recentree sur une seule page principale avec quatre zones:

1. Documents
2. Analyse
3. Resultats
4. Export

Les resultats affichent les rapports et cartes d'analyse:

- Essentiel
- Detail
- Cartes d'analyse

Les anciens ecrans separes de conformite, soumission et exports ne sont plus des destinations autonomes. Aucune carte ne promet une soumission generee.

## Direction visuelle

L'interface conserve la reference premium sombre: sidebar sobre, surfaces a faible contraste, typographie serif pour les titres, accent cuivre discret et pictogramme eolienne minimaliste.

Palette:

- Fond: `#181817`
- Surface: `#24231f`, `#2d2c28`
- Texte principal: `#f0ede4`
- Texte secondaire: `#a9a49a`
- Accent cuivre: `#d98555`
- Accent confiance: `#9ab6a2`

## Composants

- `Shell`: navigation minimale avec statut de l'API locale.
- `WorkbenchPage`: page centrale Documents, Analyse, Resultats, Export.
- `Windmark`: logo officiel Julien.IA en PNG, source unique pour le shell, la carte Analyse, le favicon et le splash screen.
- `SplashScreen`: animation d'ouverture front end; joue une fois par session avec `sessionStorage` (`julien.splash.v2.seen`) et peut etre rejouee avec `?splash=1` pour QA/demo.
- `Button`: variantes primary, secondary, ghost, danger.
- `Panel`: surface de contenu premium.
- `StatusPill`: statut de dossier.
- `EmptyState`: etats vides sobres.

## Animation d'ouverture

- Le splash screen est rendu au-dessus du `Shell`, pendant que l'application reste montee derriere.
- La sequence normale dure `4600ms`.
- Etapes ciblees: pied horizontal, tige verticale, rotor central, pales en forme de J, pousse florale, rotation douce, transition vers l'application.
- La version `prefers-reduced-motion` conserve la duree cible pour eviter une disparition trop rapide.
- L'animation reste CSS-first via `transform` et `opacity`, sans librairie motion ajoutee.
- QA locale: lancer `npm run dev`, ouvrir `http://127.0.0.1:5173/?splash=1`, puis verifier affichage du logo PNG, rotation douce, et ouverture propre vers l'application.

## Contrat API

Le frontend utilise `VITE_API_BASE_URL` ou `VITE_API_URL`, par defaut `http://127.0.0.1:8000`.
Le backend autorise par defaut les origines locales `localhost` et `127.0.0.1`, y compris si Vite choisit un port de secours.

Les appels sont centralises dans `frontend/src/services/api/client.ts`.
La page `Parametres IA` permet de saisir une cle API pour tester la connexion. La cle n'est persistee localement que si l'utilisateur coche explicitement `Memoriser cette cle localement`; sinon elle n'est pas envoyee avec l'option de persistance.

## Cartes de resultats

Le frontend privilegie les blocs prets a afficher fournis par `display_blocks`:

- `executive_summary_card`
- `identification_card`
- `mandate_object_card`
- `important_dates_card`
- `mandatory_requirements_card`
- `technical_requirements_card`
- `administrative_requirements_card`
- `required_documents_card`
- `evaluation_criteria_card`
- `deliverables_card`
- `risks_card`
- `missing_information_card`
- `questions_card`
- `detailed_analysis_card`

Chaque carte affiche un apercu court. Si le contenu est long, la carte reste compacte et propose `Ouvrir le detail`, qui affiche le texte complet dans une modale lisible. Les sections sans donnees explicites affichent `Non trouve dans les documents soumis.`

Le frontend consomme d'abord `display_blocks` afin d'eviter l'affichage de JSON brut. Les anciens resultats dont `display_blocks` est absent ou incomplet sont backfilles cote API avant affichage, sans remonter de proposition commerciale.

## Exports

La zone Export propose les livrables generes par le backend. Les fichiers TXT, DOCX et PDF doivent rester lisibles sans l'interface: ils reprennent les memes cartes normalisees que `display_blocks`, dans le meme esprit que l'onglet Resultats et la modale de detail.

- TXT: rendu lineaire des cartes.
- DOCX: document de lecture base sur les memes titres, textes et listes.
- PDF: rendu optionnel si `reportlab` est installe, aligne sur le contenu TXT.
- JSON: schema complet conserve pour audit, reprise ou integration; il inclut notamment `tender_analysis`, `generated_outputs` et `display_blocks`.

Pour un document non pertinent, les exports disponibles gardent le message d'arret, le type detecte, la raison et le document attendu. Aucun export de soumission n'est propose.
