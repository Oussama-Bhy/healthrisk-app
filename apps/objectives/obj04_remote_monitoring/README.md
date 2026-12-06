# Objectif 4 : Suivi à distance des patients diabétiques

Plateforme de télésurveillance pour le suivi régulier des patients diabétiques avec génération d'alertes automatiques.

## Fonctionnalités

### Espace Patient
- **Tableau de bord** : Vue d'ensemble avec dernières mesures et alertes récentes
- **Ajouter une mesure** : Saisie de glycémie, tension, IMC, cholestérol et notes
- **Historique complet** : Toutes les mesures avec comparaisons entre chacune et la précédente
- **Messages** : Lecture des messages du médecin

### Espace Médecin
- **Tableau de bord** : Alertes des patients suivis avec statistiques
- **Filtrage** : Par statut (nouvelles, accusées, traitées)
- **Détails alerte** : Comparaison des risques et mesures qui ont déclenché l'alerte
- **Envoyer message** : Communication personnalisée avec le patient
- **Marquer comme traité** : Clôture de l'alerte

## Logique des alertes

Une alerte est créée quand :
1. Patient rentre une nouvelle mesure
2. App calcule le risque ML avec le modèle IA
3. App compare avec la mesure juste avant
4. Si risque augmente de plus de 10% → Alerte générée

L'alerte affiche : "Risque passe de X% à Y% (+Z%)"

## Modèles

### DiabeticMeasurement
- glucose, blood_pressure, bmi, cholesterol
- date_measured (avec heure pour permettre plusieurs mesures par jour)
- risk (risque ML calculé)
- notes

### RiskAlert
- previous_risk, current_risk, risk_increase
- status (new, acknowledged, addressed)
- measurement (FK)
- Timestamps pour tracking

### DoctorMessage
- message (du médecin au patient)
- is_read, read_at
- Lié à une alerte optionnellement

## URLs

```
/objectives/remote-monitoring/
├── patient/dashboard/
├── patient/add-measurement/
├── patient/history/
├── patient/messages/
├── doctor/dashboard/
├── doctor/alert/<id>/
├── doctor/alert/<id>/mark-addressed/
└── doctor/alert/<id>/send-message/
```

## Tests

5 tests de smoke couvrent les principaux flux :
- Accès authentifié
- Tableau de bord patient et doctor
- Création de mesure
- Affichage alerte
