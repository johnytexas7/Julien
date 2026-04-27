# Architecture Julien.IA

## Structure

Le coeur applicatif vit dans `src/julien_ia`. Le dossier `app/` fournit une facade d'execution locale compatible avec:

```powershell
python app/cli.py analyze --input ".\input_docs" --output ".\output" --provider mock
```

## Pipeline

1. `DocumentIngestionService` detecte les fichiers, decompresse les ZIP et ignore les formats non supportes avec avertissement.
2. `ExtractorRegistry` appelle l'extracteur PDF, DOCX, XLSX, CSV ou TXT.
3. `DocumentNormalizer` produit une structure commune avec texte, donnees structurees, statut, avertissements, erreurs et confiance.
4. `TenderPromptBuilder` construit le contexte IA centre sur l'extraction et l'explication d'un appel d'offres.
5. `AIProviderFactory` charge `MockProvider` ou `OpenAIProvider`.
6. `AIResponseParser` recupere un JSON valide meme si la reponse contient du texte autour.
7. `TenderAnalysisService` valide l'analyse avec Pydantic.
8. `ComplianceService` et `RiskService` enrichissent l'analyse.
9. `OutputCompositionService` compose les rapports d'analyse: essentiel et detail.
10. `ExportService` ecrit le dossier de sortie.

## Sortie

Le dossier de sortie contient au minimum:

- `analyse_complete.json`
- `rapport_analyse.txt`
- `rapport_analyse.docx` si `python-docx` est disponible
- `journal_traitement.txt`
- `livrables_julien_ia.zip`

Des exports additionnels peuvent etre produits: `grille_conformite.csv`, `tableaux_julien_ia.xlsx`, `rapport_julien_ia.pdf`. Si un export optionnel n'est pas disponible, Julien.IA ajoute un avertissement au journal et continue.

## Contrat JSON

`JulienAnalysis` contient `tender_analysis`, `display_blocks` et `generated_outputs` avec:

- `essential_report`: rapport court lisible en moins de deux minutes.
- `detailed_report`: analyse complete incluant exigences, risques, manques, recommandations et grille de conformite.

La generation de soumission, proposition commerciale, lettre de presentation et prix propose est desactivee. Julien.IA explique ce que l'appel d'offres demande et signale les elements a chiffrer par un humain.

## Limites connues

- OCR non implemente: les PDF sans texte sont detectes et marques `requires_ocr`.
- Anthropic, Gemini et Mistral sont declares mais retournent une erreur explicite.
- La recherche web controlee expose une option, mais n'appelle pas encore de moteur externe.
- Aucune memoire longue duree et aucune base vectorielle permanente.
