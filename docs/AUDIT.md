# Audit Julien.IA

## Resume executif

Julien.IA dispose d'un backend local credible et testable. Le recentrage produit transforme l'application en analyseur local d'appels d'offres: depot de documents, analyse, lecture des cartes, export.

## Points forts

- Structure Python claire: `ai`, `extractors`, `models`, `services`, `exporters`.
- Modeles Pydantic utiles pour stabiliser le contrat d'analyse.
- Ingestion multi-format fonctionnelle: TXT, CSV, XLSX, DOCX, PDF, ZIP.
- Detection des PDF sans texte avec statut `requires_ocr`.
- Exports principaux: JSON, TXT, DOCX, ZIP et PDF optionnel.
- Provider `mock` local pour tests et demonstrations hors reseau.
- Tests backend reels: pipeline, extraction, normalisation, IA, exports, API.

## Problemes corriges

- Le UI etait trop fragmente; il est recentre sur une page principale unique.
- Les resultats etaient disperses; ils sont maintenant organises en rapports et cartes d'analyse.
- Le JSON ne portait pas de contrat produit clair; `tender_analysis` et `display_blocks` exposent un contrat stable.
- La progression expose maintenant documents lus / total.
- La generation de soumission est supprimee du produit.
- Les providers non fonctionnels ne sont plus proposes dans le UI principal.

## Lacunes restantes

- OCR non implemente pour PDF scannes.
- Providers Anthropic, Gemini et Mistral declares mais non fonctionnels.
- Recherche web controlee presente comme option, mais non branchee a un moteur externe.
- Packaging desktop installable a finaliser; un lanceur Electron local est prepare.

## Risques critiques

- Les providers externes peuvent echouer pour quotas, modeles invalides ou schemas incomplets; les erreurs doivent rester visibles dans l'UI.
- Les gros ZIP peuvent consommer beaucoup de ressources; une limite totale est appliquee, mais il faut tester sur corpus reel.
- Les fichiers PDF scannes peuvent donner une analyse incomplete tant que l'OCR n'existe pas.

## Priorites

1. Tester sur de vrais dossiers d'appels d'offres.
2. Ajouter OCR optionnel injectable.
3. Finaliser les providers externes utiles.
4. Brancher la recherche web controlee avec sources et confiance.
