# Guide d'utilisation — ERP Scolaire (École Al-Nour)

Ce guide présente l'utilisation complète de la plateforme ERP Scolaire pour chaque profil utilisateur : **Administration**, **Enseignant**, **Élève** et **Parent**, ainsi que les modules **Pointeuse** et **Archives**.

---

## 1. Connexion et comptes de démonstration

Accédez à l'application depuis votre navigateur (ordinateur ou mobile) à l'adresse du site (en local : `http://127.0.0.1:8000/`).

### Comptes de démonstration (mot de passe : `demo1234`)
| Rôle | Identifiant | Accès principal |
| :--- | :--- | :--- |
| **Administration** | `demo_admin` | Gestion complète, Pointeuse, Archives, Bulletins |
| **Enseignant** | `demo_prof` | Classes, Saisie des notes, Appel, Agenda |
| **Parent** | `demo_parent` | Suivi de l'enfant, Bulletins, Absences, Paiements |
| **Élève** | `demo_eleve` | Notes, Bulletin, Emploi du temps, Absences |

> **Sécurité :** Après 5 tentatives de connexion erronées, l'accès est temporairement bloqué par protection anti-intrusion.

---

## 2. Espace Administration

Depuis la barre latérale gauche, l'administrateur dispose de tous les outils de pilotage :

- **Tableau de bord** : vue globale des effectifs, présences et paiements.
- **Élèves / Enseignants / Personnel** : création, modification, recherche et gestion hiérarchique des profils.
- **Bulletins & Classement** : génération, consultation et impression des bulletins scolaires par classe et par trimestre.
- **Emplois du temps & Planning scolaire** : organisation des cours et événements.
- **Paiements & Frais** : suivi des frais de scolarité et reçus.
- **Journal d'audit & Paramètres** : traçabilité des actions et configuration générale.

---

## 3. Espace Enseignant

L'enseignant accède uniquement à ses classes et matières :

- **Mes élèves** : liste des élèves de ses classes.
- **Saisir les notes** : saisie et mise à jour des notes par devoir, matière et trimestre.
- **Appel / Présences** : enregistrement rapide des absences et retards en classe.
- **Mon agenda & Messagerie** : consultation de l'emploi du temps et communication interne.

*(Note : les bulletins globaux sont gérés par l'administration.)*

---

## 4. Espace Élève & Parent

- **Mon bulletin / Bulletins de l'enfant** : consultation des moyennes et appréciations.
- **Ma progression / Progression scolaire** : suivi des résultats par matière.
- **Emploi du temps** : planning hebdomadaire des cours.
- **Mes absences / Absences de l'enfant** : historique des absences et retards.
- **Paiements** : suivi des règlements de scolarité.
- **Messagerie & Notifications** : réception des alertes et messages de l'établissement.

---

## 5. Module Pointeuse & Présences (`/pointeuse/`)

### A. Suivi quotidien
- **Filtres** : recherchez par **nom ou ID badge**, par **date**, **rôle**, **statut** (*À l'heure* / *En retard*) ou **type** (*Entrée* / *Sortie*).
- **Export CSV** : cliquez sur **Exporter CSV** pour télécharger le rapport filtré.

### B. Pointage manuel & Badges inconnus
- **Pointage manuel** : sélectionnez un utilisateur dans la liste (ou saisissez un ID badge), choisissez *Entrée* ou *Sortie*, ajoutez une note optionnelle et validez avec **OK**.
- **Associer un badge inconnu** : lorsqu'un badge non enregistré est scanné, il apparaît dans *Badges non associés*. Sélectionnez le badge et l'utilisateur correspondant puis cliquez sur **Associer**.

### C. Gérer les pointeuses (`/pointeuse/devices/`)
Trois modes de connexion sont disponibles :
1. **API / Webhook HTTP (recommandé en hébergement cloud)** : configurez l'URL `https://votre-domaine.com/pointeuse/api/webhook/` sur votre pointeuse avec le **Jeton Webhook** affiché.
2. **Réseau direct (TCP/IP)** : pour les pointeuses sur réseau local (ex. ZKTeco, port `4370`). Cliquez sur **Synchroniser** pour récupérer les pointages.
3. **Import CSV (clé USB)** : importez un fichier `.csv` directement depuis `/pointeuse/`.

---

## 6. Module Archives & Anciens Élèves (`/archives/`)

### A. Rechercher un élève (actuel ou archivé)
- Tapez un nom, matricule ou classe dans la barre de recherche.
- Les **élèves actuels** correspondants apparaissent avec un bouton **Archiver** en un clic.
- Les **anciens élèves** apparaissent dans le tableau principal avec accès au **Dossier** complet.

### B. Dossier d'ancien élève & Attestation
- Cliquez sur **Dossier** pour consulter ou ajouter des **bulletins archivés** (année, classe, période, moyenne, rang, PDF).
- Cliquez sur **Imprimer Attestation** pour générer une attestation officielle munie d'un **code de vérification** (vérifiable publiquement sur `/archives/verifier/<code>/`).

### C. Documents de l'école
- Ajoutez des documents administratifs, pédagogiques, financiers ou juridiques, filtrez par catégorie/année et téléchargez-les à tout moment.

