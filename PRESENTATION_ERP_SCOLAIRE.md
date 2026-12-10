# Présentation de la Solution — ERP Scolaire Intégré

## 1. Vue d'ensemble
L'ERP Scolaire est une plateforme de gestion complète conçue pour centraliser l'administration, la pédagogie, les finances, le suivi des présences par pointeuse et l'archivage numérique d'un établissement scolaire.

Chaque utilisateur (Direction, Administration, Enseignants, Personnel, Élèves et Parents) dispose d'un accès sécurisé et personnalisé selon son rôle et sa position dans l'organigramme de l'école.

---

## 2. Gestion des Rôles et Hiérarchie du Personnel
- **Organigramme structuré** : définition des postes et niveaux hiérarchiques (Direction Générale, Direction Adjointe / Censeur, Surveillance Générale, Administration / Comptabilité, Corps Enseignant, Personnel de soutien).
- **Rattachement hiérarchique** : chaque membre du personnel peut être rattaché à un supérieur direct.
- **Permissions granulaires** :
  - Validation des congés et absences (`can_validate_leaves`)
  - Accès global aux présences (`can_view_all_attendance`)
  - Gestion des archives (`can_manage_archives`)
- **Tableaux de bord adaptés** : chaque profil ne voit que les données et actions qui lui sont attribuées.

---

## 3. Pointeuse & Suivi des Présences (Élèves, Professeurs, Personnel)
Le module **Pointeuse & Présences** (`/pointeuse/`) s'intègre avec la pointeuse existante de l'établissement grâce à **4 modes de connexion** :
1. **Réseau direct (TCP/IP)** : synchronisation directe avec les pointeuses biométriques/RFID (ex. ZKTeco).
2. **API / Webhook HTTP (Temps réel)** : réception instantanée des pointages envoyés par une pointeuse connectée ou son logiciel.
3. **Import de fichiers (CSV / clé USB)** : importation simple des exports de pointeuse.
4. **Pointage manuel de secours** : saisie directe par un responsable autorisé.

**Fonctionnalités automatiques :**
- Association automatique de chaque badge/empreinte (`badge_id`) à l'élève, professeur ou membre du personnel.
- Détection automatique des **retards** selon les règles d'horaires définies par rôle.
- **Notifications automatiques** : alerte envoyée au parent en cas de retard d'un élève, ou au supérieur hiérarchique pour le personnel.
- **Export CSV** des présences pour le suivi disciplinaire et la paie.

---

## 4. Archives Numériques & Dossiers des Anciens Élèves
Le module **Archives** (`/archives/`) garantit la conservation et la recherche rapide de l'historique de l'école :
- **Dossiers des anciens élèves** : recherche multi-critères (nom, matricule, classe, année de sortie) et consultation de l'historique complet (bulletins archivés, moyennes, rangs, décisions).
- **Clôture d'année en 1 clic** : archivage en lot des élèves d'une classe en fin d'année scolaire.
- **Attestations imprimables & Vérification publique** : génération d'attestations officielles dotées d'un code de vérification unique, contrôlable en ligne via `/archives/verifier/<code>/`.
- **Archives documentaires** : classement des documents administratifs, pédagogiques, financiers et juridiques avec référence unique (`ARC-...`).

---

## 5. Gestion Pédagogique & Vie Scolaire
- Gestion des classes, matières, coefficients et emplois du temps.
- Saisie des notes, calcul des moyennes, classements et génération des bulletins imprimables.
- Gestion des congés enseignants, événements scolaires, messagerie interne et notifications.

---

## 6. Finances, Dépenses & Paie
- **Frais de scolarité** : suivi des paiements par élève/trimestre et génération de reçus.
- **Gestion des dépenses** : enregistrement des charges de l'établissement (fournitures, entretien, eau/électricité, salaires).
- **Paie connectée à la pointeuse** : configuration salariale du personnel et génération des bulletins de paie mensuels intégrant les jours pointés et les retenues pour retards.

---

## 7. Sécurité, Traçabilité & Sauvegardes
- **Protection contre les intrusions** : limitation des tentatives de connexion (`django-axes`).
- **Journal d'audit** : traçabilité des actions sensibles.
- **Sauvegardes automatisées** : commande dédiée (`python manage.py backup_db`) pour archiver la base de données en toute sécurité.


---

## 8. Guide d'utilisation par profil

### 1. Directeur / Proviseur (Administration Générale)
- **Connexion** : accède au tableau de bord global avec vue complète sur l'établissement.
- **Hiérarchie & Badges** : configure les postes (`StaffPosition`), rattache les supérieurs hiérarchiques (`supervisor`) et attribue les `badge_id` dans `/admin/`.
- **Pointeuse & Présences** (`/pointeuse/`) : consulte tous les pointages (élèves, professeurs, personnel), gère les pointeuses (TCP/IP, Webhook, CSV), effectue des pointages manuels et exporte les rapports CSV.
- **Archives** (`/archives/`) : consulte et ajoute les documents de l'école, archive les anciens élèves, lance la clôture d'année (`/archives/cloture/`) et imprime les attestations officielles.
- **Finances & Paie** : suit les frais de scolarité, les dépenses (`SchoolExpense`) et les bulletins de paie (`PayrollRecord`).

### 2. Censeur / Surveillant / Responsable Hiérarchique
- **Suivi de son équipe** : dans `/pointeuse/`, voit automatiquement ses propres pointages ainsi que ceux de ses subordonnés directs.
- **Alertes** : reçoit une notification automatique dès qu'un membre de son équipe pointe en retard.
- **Validation** : valide les congés/absences selon les droits de son poste (`can_validate_leaves`).
- **Archives** : accède aux archives si son poste dispose de la permission `can_manage_archives`.

### 3. Professeur / Responsable de Classe
- **Tableau de bord** : consulte son emploi du temps, ses classes et ses matières.
- **Notes & Bulletins** : saisit les notes de ses élèves et consulte les bulletins/classements de sa classe.
- **Pointeuse** (`/pointeuse/`) : consulte uniquement son propre historique de pointages et retards.
- **Congés** : soumet ses demandes de congé à son supérieur hiérarchique.

### 4. Personnel Administratif / Comptable
- **Finances** : enregistre les paiements des frais de scolarité, édite les reçus et saisit les dépenses de l'établissement.
- **Pointeuse** (`/pointeuse/`) : consulte ses propres pointages (ou l'ensemble des présences si `can_view_all_attendance` est activé sur son poste).

### 5. Parent d'Élève
- **Suivi scolaire** : consulte les notes, bulletins, emploi du temps et paiements de ses enfants.
- **Présences & Retards** (`/pointeuse/`) : voit uniquement les pointages de ses enfants.
- **Alertes automatiques** : reçoit une notification dès qu'un de ses enfants pointe en retard à la pointeuse.

### 6. Élève
- **Espace personnel** : consulte son emploi du temps, ses notes, ses bulletins et les événements de l'école.
- **Pointeuse** (`/pointeuse/`) : consulte uniquement son propre historique de présence et de ponctualité.
