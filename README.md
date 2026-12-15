# OREPA-Archives

Application web Django pour la gestion des archives, des documents et des
accès par bureau de l'OREPA-Ouest.

> **Déploiement pris en charge par ce guide : Windows Server uniquement.**
> SQLite, `runserver` et le compte administrateur partagé sont réservés aux
> essais locaux. En production, utiliser PostgreSQL, Waitress derrière HTTPS,
> et un compte distinct par personne.

## 1. Architecture de production

Schéma recommandé pour le serveur du bureau :

```text
Navigateurs du réseau interne/VPN
             |
        HTTPS 443
             |
         IIS + ARR
             |
   Waitress 127.0.0.1:8000
             |
    Django / OREPA-Archives
       |             |
 PostgreSQL     C:\OREPA\media
```

- **IIS** termine HTTPS et transmet les requêtes à Waitress. Le port 8000 ne
  doit pas être accessible depuis le réseau.
- **Waitress** exécute Django comme service Windows. N'utilisez jamais le
  serveur de développement `manage.py runserver` en production.
- **PostgreSQL** stocke les comptes, les bureaux et les archives.
- **`.env`**, les médias et les sauvegardes restent sur le serveur et ne sont
  jamais ajoutés au dépôt Git.
- **Planificateur de tâches Windows** lance la maintenance et les sauvegardes
  chaque nuit; les journaux permettent de vérifier chaque exécution.

Cette architecture ne constitue pas une certification de capacité. La charge
supportée dépend du processeur, de la mémoire, du stockage, du réseau et des
fichiers PDF utilisés. Mesurez-la avec les utilisateurs représentatifs avant
l'ouverture générale.

### Utilisation sur téléphone et tablette

OREPA-Archives est une **application web adaptative**, pas une application
Android ou iOS à installer depuis un magasin. Les utilisateurs ouvrent l'adresse
HTTPS du site dans un navigateur récent sur Android, iPhone ou tablette. Un
téléphone connecté en dehors du bureau doit accéder au réseau interne par le
VPN approuvé; le site ne rend pas les archives disponibles hors ligne.

La navigation mobile s'ouvre dans un panneau latéral, les tableaux peuvent
défiler horizontalement, les formulaires utilisent des contrôles adaptés au
tactile et la zone de signature de l'inscription accepte le dessin au doigt.
Le site déclare une fenêtre d'affichage mobile et tient compte des zones de
sécurité des écrans avec encoche.

Le rendu a été vérifié dans un navigateur simulé aux largeurs de 320, 375, 390,
768 et 1024 pixels : les pages de connexion, inscription, récupération de
compte, confidentialité et préférences de cookies ne débordent pas
horizontalement; la boîte de cookies reste en bas de l'écran. Cette simulation
ne remplace pas un essai sur les vrais téléphones de l'organisation. Avant le
lancement, testez notamment l'ouverture des PDF, l'ajout de pièces jointes, le
dessin de signature au doigt, le clavier logiciel et la connexion VPN sur au
moins un iPhone et un appareil Android.

## 2. Avant de commencer

Demandez à l'administrateur informatique du bureau de confirmer :

| À confirmer | Pourquoi |
| --- | --- |
| Version de Windows Server et droits d'installation | Installer les composants compatibles |
| Nom DNS interne du site | Configurer IIS, Django et reCAPTCHA |
| Certificat HTTPS approuvé par les postes | Chiffrer les connexions et sécuriser les cookies |
| Accès sortants autorisés | GitHub, Python, PostgreSQL, SMTP Brevo et reCAPTCHA |
| IP publique de sortie du bureau | Autorisation IP Brevo si cette restriction est active |
| Compte de service Windows sans privilèges administrateur | Exécuter Waitress et les tâches |
| Emplacements des données et sauvegardes hors serveur | Protéger les documents et permettre une restauration |
| Responsable du compte GitHub et des mises à jour | Gérer l'accès au code et les changements |

Ne publiez pas le serveur sur Internet pour contourner le DNS ou le certificat
du bureau. Utilisez le réseau interne ou un VPN approuvé. Ne mettez jamais un
mot de passe, une clé SMTP, une clé API, une clé Django ou une clé de sauvegarde
dans une commande conservée, un ticket ou le dépôt Git.

### Logiciels requis

Installez les logiciels uniquement depuis les sites officiels ou les sources
approuvées par l'organisation :

1. Windows Server maintenu et mis à jour.
2. Python 3.12 64 bits, avec le lanceur `py`.
3. Git for Windows.
4. PostgreSQL pour Windows, version encore maintenue.
5. IIS avec **URL Rewrite** et **Application Request Routing (ARR)**.
6. Certificat TLS du nom DNS du site.
7. Service Windows approuvé par l'informatique pour Waitress (ou une méthode
   de service équivalente déjà gérée par l'organisation).

Pages officielles : [Python](https://www.python.org/downloads/windows/),
[Git for Windows](https://git-scm.com/download/win),
[PostgreSQL](https://www.postgresql.org/download/windows/),
[IIS](https://learn.microsoft.com/iis/),
[URL Rewrite](https://www.iis.net/downloads/microsoft/url-rewrite) et
[Application Request Routing](https://www.iis.net/downloads/microsoft/application-request-routing).

Ne téléchargez pas d'installateur depuis un site miroir non approuvé. Si le
serveur n'a pas accès à Internet, l'informatique doit télécharger et vérifier
les installateurs sur un poste autorisé, puis les transférer par le mécanisme
approuvé. Les bibliothèques Python sont installées depuis `requirements.txt`
à l'étape 6.

## 3. Préparer Windows Server

Ouvrez **PowerShell en tant qu'administrateur** seulement pour les installations
et configurations système. Appuyez sur **Entrée** après chaque commande et
attendez que l'invite revienne. Si une commande échoue, arrêtez-vous et faites
corriger l'erreur avant de continuer.

Vérifiez les outils après installation :

```powershell
py -3.12 --version
git --version
psql --version
```

Le premier résultat doit mentionner Python 3.12. Les deux autres doivent
afficher une version de Git et PostgreSQL. Si `psql` n'est pas reconnu, ouvrez
une nouvelle fenêtre PowerShell ou demandez à l'informatique d'ajouter le
dossier `bin` de PostgreSQL au `PATH`.

Créez le dossier de l'application (si celui-ci existe déjà, ne le supprimez
pas) :

```powershell
New-Item -ItemType Directory -Force C:\OREPA
Set-Location C:\OREPA
```

## 4. Télécharger le code depuis GitHub

Le dépôt doit déjà exister et être accessible au compte autorisé. Après
publication du dépôt, l'adresse de clonage sera de la forme :

```powershell
git clone --branch main https://github.com/adminorepaarchives-cell/orepa-archives.git C:\OREPA\orepa-archives
Set-Location C:\OREPA\orepa-archives
git status --short
```

Un résultat vide de `git status --short` signifie que la copie de travail est
propre. Si Git demande un accès, utilisez la méthode approuvée par
l'administrateur GitHub; ne collez pas de jeton dans la commande.

Si l'application a déjà été clonée, ne clonez pas une seconde copie et ne
remplacez pas `.env`, `media` ou les sauvegardes.

## 5. Créer PostgreSQL (une seule fois)

Cette étape suppose que PostgreSQL se trouve sur ce serveur. Si la base ou le
rôle existe déjà, ne les recréez pas : demandez à l'administrateur s'il faut
réutiliser la configuration existante.

Depuis PowerShell :

```powershell
psql -U postgres -h 127.0.0.1 -p 5432
```

Appuyez sur **Entrée**. À l'invite du mot de passe PostgreSQL, saisissez le mot
de passe administrateur; les caractères ne s'affichent pas. Une fois l'invite
`postgres=#` affichée, entrez chaque instruction SQL ci-dessous une par une :

```sql
CREATE ROLE orepa_archives LOGIN;
```

Attendez `CREATE ROLE`, puis définissez le mot de passe du rôle sans l'écrire
dans l'historique :

```text
\password orepa_archives
```

Appuyez sur **Entrée**, saisissez le nouveau mot de passe deux fois aux invites
PostgreSQL, puis attendez le retour de `postgres=#`. Conservez ce mot de passe
dans le gestionnaire de secrets approuvé; vous le reporterez dans `.env`.

Créez ensuite la base :

```sql
CREATE DATABASE orepa_archives_db OWNER orepa_archives;
```

Attendez `CREATE DATABASE`, puis quittez PostgreSQL :

```text
\q
```

Appuyez sur **Entrée** pour revenir à PowerShell. PostgreSQL doit écouter
uniquement sur les interfaces nécessaires; ne l'exposez pas aux postes clients.

## 6. Installer les dépendances Python et créer `.env`

Depuis la racine `C:\OREPA\orepa-archives`, créez l'environnement Python :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Attendez la fin de chaque commande. Les paquets nécessaires, notamment Django,
Waitress, le pilote PostgreSQL et les bibliothèques PDF, sont installés dans
`.venv`; ils ne sont pas ajoutés au contrôle de version.

Créez le fichier de configuration uniquement s'il n'existe pas déjà :

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env } else { Write-Host ".env existe; conserve sans remplacement." }
```

Ouvrez le fichier :

```powershell
notepad .env
```

Remplacez les valeurs d'exemple par celles fournies par les responsables
autorisés. Enregistrez avec **Ctrl+S**, puis fermez le Bloc-notes. Ne laissez
aucun texte `replace-with` dans une configuration de production.

Générez une clé Django et une clé de chiffrement des sauvegardes, chacune
séparément. Exécutez ces commandes dans PowerShell; copiez chaque valeur dans le
champ correspondant de `.env`, sans la partager :

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Première valeur : `DJANGO_SECRET_KEY`. Deuxième valeur :
`OREPA_BACKUP_ENCRYPTION_KEY`. La clé de sauvegarde est indispensable à la
maintenance; conservez-en une copie sécurisée hors du serveur, car les fichiers
chiffrés ne pourront pas être restaurés sans elle.

### Valeurs de production à configurer

| Variables dans `.env` | Valeur attendue |
| --- | --- |
| `OREPA_ENV` | `production` |
| `DJANGO_SECRET_KEY` | Clé aléatoire générée ci-dessus |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | Nom DNS réel, sans `https://`; jamais `*` |
| `CSRF_TRUSTED_ORIGINS` | Origine HTTPS, par exemple `https://archives.exemple.local` |
| `USE_POSTGRESQL` | `True` |
| `PGDATABASE`, `PGUSER`, `PGPASSWORD` | Base et identifiants créés à l'étape 5 |
| `PGHOST`, `PGPORT` | `127.0.0.1` et `5432` si PostgreSQL est local |
| `PGSSLMODE` | `disable` seulement pour PostgreSQL local; sinon valeur TLS exigée par l'informatique |
| `OREPA_MEDIA_STORAGE` | `filesystem` si le volume est persistant et sauvegardé |
| `OREPA_BACKUP_ROOT` | Dossier de sauvegarde, par exemple `C:\OREPA\backups` |
| `OREPA_BACKUP_ENCRYPTION_KEY` | Clé Fernet générée plus haut |
| `OREPA_EMAIL_MODE` | `smtp` pour Brevo SMTP |
| `EMAIL_HOST` | `smtp-relay.brevo.com` |
| `EMAIL_PORT` | `587` |
| `EMAIL_HOST_USER` | Login SMTP indiqué par Brevo |
| `EMAIL_HOST_PASSWORD` | Clé SMTP Brevo, jamais la clé API |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | `True` / `False` |
| `DEFAULT_FROM_EMAIL` | `OREPA-Archives <notifications@orepa-archives.cc.cd>` une fois l'expéditeur vérifié |
| `OREPA_ADMIN_EMAIL` | Adresse qui reçoit les avis administratifs |
| `OREPA_ADMIN_USERNAME` | Nom du superadministrateur existant ou à initialiser |
| `OREPA_ADMIN_PASSWORD` | À définir uniquement pour l'initialisation, puis retirer du fichier |
| `RECAPTCHA_ENABLED` | `True` en production |
| `RECAPTCHA_SITE_KEY` / `RECAPTCHA_SECRET_KEY` | Clés correspondant au vrai domaine; la clé secrète reste dans `.env` |
| `RECAPTCHA_ALLOWED_HOSTS` | Nom DNS réel du site |

Dans Brevo, vérifiez l'authentification DNS du domaine d'expédition,
l'autorisation de `notifications@orepa-archives.cc.cd` et le login/la clé SMTP.
Si le filtrage IP est activé, Brevo doit autoriser l'IP **publique de sortie**
du serveur du bureau; une adresse privée ou `127.0.0.1` n'est pas valable.
L'IP fixe du bureau évite de répéter cette opération. Ne désactivez pas une
restriction de sécurité sans approbation de l'administrateur Brevo.

Limitez les permissions NTFS de `.env` au compte de service et aux
administrateurs autorisés. Vérifiez que Git l'ignore :

```powershell
git check-ignore .env
```

La sortie attendue mentionne `.env`. `.env.example` est un modèle public; il ne
doit contenir aucune clé réelle.

## 7. Initialiser Django et créer l'administrateur

Dans PowerShell à la racine du dépôt, exécutez :

```powershell
.\.venv\Scripts\python.exe manage.py check --deploy
.\.venv\Scripts\python.exe manage.py migrate --noinput
.\.venv\Scripts\python.exe manage.py seed_bureaux
```

Attendez que chaque commande se termine sans erreur. Vérifiez quelles commandes
de gestion initialisent les bureaux avant de les lancer :

```powershell
.\.venv\Scripts\python.exe manage.py help
```

Si l'installation est neuve, créez un seul superadministrateur avec
`ensure_admin`, après avoir configuré temporairement
`OREPA_ADMIN_USERNAME`, `OREPA_ADMIN_EMAIL` et `OREPA_ADMIN_PASSWORD` dans
`.env` :

```powershell
.\.venv\Scripts\python.exe manage.py ensure_admin
```

Le mot de passe doit respecter les règles Django. Après confirmation de
création, retirez immédiatement `OREPA_ADMIN_PASSWORD` de `.env`, enregistrez,
puis vérifiez que le compte peut ouvrir une session. Ne lancez pas `createsuperuser`
si un administrateur existe déjà.

Collectez ensuite les fichiers statiques :

```powershell
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

## 8. Tester le courriel et lancer Waitress

Vérifiez d'abord le réseau :

```powershell
Test-NetConnection smtp-relay.brevo.com -Port 587
```

`TcpTestSucceeded : True` est attendu. Envoyez ensuite un test à une vraie boîte
que vous pouvez consulter :

```powershell
.\.venv\Scripts\python.exe manage.py test_email votre-adresse@domaine.tld
```

Remplacez l'adresse d'exemple par votre destinataire et appuyez sur **Entrée**.
Vérifiez aussi les journaux transactionnels Brevo et les indésirables. Un succès
indique que Brevo a accepté le message, pas nécessairement qu'il a atteint la
boîte principale.

Pour un essai temporaire uniquement, lancez Waitress au premier plan :

```powershell
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 --threads=8 orepa_project.wsgi:application
```

Ne fermez pas cette fenêtre pendant le test. Le port doit écouter sur
`127.0.0.1` seulement. Arrêtez l'essai avec **Ctrl+C**. Pour la production,
faites exécuter cette commande par le service Windows approuvé, avec le compte
de service non administrateur; ne lancez pas Waitress sous un compte personnel.

Dans IIS/ARR, configurez le site et le certificat du nom DNS, puis le proxy vers
`http://127.0.0.1:8000/`. Transmettez `Host`, l'adresse client et
`X-Forwarded-Proto: https`. N'exposez ni Waitress (8000), ni PostgreSQL (5432)
aux postes clients. Validez l'accès HTTPS, les cookies, la connexion et les
permissions avant d'annoncer le site.

## 9. Installer la maintenance quotidienne

La commande `daily_maintenance` effectue les contrôles de sécurité stricts,
applique les migrations, vérifie Django, collecte les fichiers statiques,
supprime les sessions expirées, crée une sauvegarde chiffrée de la base et des
médias, puis traite les notifications échues. Les sauvegardes locales de plus
de **7 jours** sont supprimées automatiquement. Elles ne remplacent pas une
copie chiffrée hors serveur.

Avant de planifier cette tâche :

1. Vérifiez que `OREPA_BACKUP_ROOT` pointe vers un volume persistant disposant
   d'assez d'espace.
2. Vérifiez que `OREPA_BACKUP_ENCRYPTION_KEY` est une clé Fernet valide et que
   sa copie de récupération est conservée hors serveur.
3. Donnez au compte de service Windows les droits nécessaires pour lire le
   projet et `.env`, et écrire dans `logs`, `media`, `staticfiles` et le dossier
   de sauvegarde.
4. Lancez une simulation et une exécution réelle manuelle depuis la racine :

```powershell
.\.venv\Scripts\python.exe manage.py daily_maintenance --dry-run
.\.venv\Scripts\python.exe manage.py daily_maintenance
```

La première commande liste les tâches sans les exécuter. La seconde doit
terminer par `Daily maintenance completed successfully.` et créer un dossier
horodaté dans `OREPA_BACKUP_ROOT`. Si elle échoue, ne planifiez pas encore
l'exécution automatique.

### Créer la tâche planifiée à 02 h

Ouvrez PowerShell sous le compte de service (ou faites intervenir
l'informatique), depuis la racine du dépôt. Le script recrée la tâche nommée
`OREPA-Daily-Maintenance` si elle existe déjà :

```powershell
.\scripts\install_daily_maintenance_task.ps1
```

Appuyez sur **Entrée** et vérifiez le message de tâche créée. Vérifiez ensuite
dans **Planificateur de tâches → Bibliothèque du Planificateur de tâches →
OREPA-Daily-Maintenance** que l'heure est 02:00 et que le compte d'exécution
est le compte de service prévu. Configurez « Exécuter que l'utilisateur soit
connecté ou non » selon la politique du serveur; fournissez les identifiants
uniquement à l'interface sécurisée du Planificateur, jamais dans le README.

Lancez un essai de la tâche depuis le Planificateur, puis vérifiez :

- **Historique** de la tâche et son dernier code de résultat;
- `C:\OREPA\orepa-archives\logs\daily_maintenance.log`;
- la présence d'une sauvegarde chiffrée horodatée;
- l'espace disque et les journaux Django/IIS.

Les logs peuvent contenir des détails opérationnels; limitez leurs accès.
Organisez avec l'informatique une copie chiffrée hors serveur et testez
périodiquement la restauration dans un environnement isolé. La clé Fernet doit
être disponible pour restaurer, mais conservée séparément des sauvegardes.

## 10. Mettre à jour après publication de code

Avant chaque mise à jour : planifiez une fenêtre, informez les utilisateurs,
vérifiez les sauvegardes récentes de PostgreSQL et `media`, et confirmez que le
dépôt ne contient pas de modifications locales :

```powershell
Set-Location C:\OREPA\orepa-archives
git status --short
git branch --show-current
```

Si la copie de travail n'est pas propre ou si la branche n'est pas `main`,
arrêtez-vous. Ne forcez pas la mise à jour et n'utilisez pas `git reset --hard`.

Après validation du code et de la sauvegarde, exécutez le script :

```powershell
.\scripts\deploy_windows.ps1 -Branch main -ServiceName OREPAArchives
```

Remplacez `OREPAArchives` par le nom réel du service Waitress. Le script
récupère uniquement les mises à jour Git en avance rapide, installe les
dépendances, vérifie la configuration, applique les migrations et collecte les
fichiers statiques. Il ne configure pas IIS, le certificat, PostgreSQL ou le
service Windows. Vérifiez la page HTTPS, la connexion, les journaux et la tâche
de maintenance après le déploiement.

## 11. Diagnostic courant

| Symptôme | Vérification |
| --- | --- |
| `manage.py test_email` affiche `console` | Le processus a chargé une mauvaise configuration; vérifiez `.env`, puis redémarrez Waitress |
| SMTP timeout / connexion refusée | Sortie réseau TCP 587 vers `smtp-relay.brevo.com` bloquée |
| `535` / authentification SMTP | Login et clé SMTP Brevo; ne pas utiliser la clé API |
| `525 5.7.1 Unauthorized IP address` | IP publique de sortie non autorisée dans les paramètres de sécurité Brevo |
| Brevo accepte mais destinataire ne reçoit pas | Journaux transactionnels, adresse du destinataire, indésirables et statut de livraison |
| Erreur `DisallowedHost` | Nom DNS exact dans `DJANGO_ALLOWED_HOSTS` |
| Échec CSRF ou boucle HTTPS | Origine exacte dans `CSRF_TRUSTED_ORIGINS`; IIS transmet `X-Forwarded-Proto: https` |
| Sauvegarde quotidienne en échec | Clé Fernet, permissions NTFS, espace disque et journaux de maintenance |
| Tâche planifiée ne démarre pas | Compte d'exécution, accès `.env`, chemin du projet, historique et code de retour |

Ne communiquez jamais les secrets ou les liens de récupération dans un ticket.

## 12. Développement local Windows

Le développement local utilise une base SQLite séparée et ne configure pas le
serveur de production :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Dans `.env`, choisissez `OREPA_ENV=development`,
`USE_POSTGRESQL=False`, `OREPA_EMAIL_MODE=console` et
`RECAPTCHA_ENABLED=False` pour les essais locaux. En mode `console`, les
messages sont imprimés dans le terminal, ils ne sont pas envoyés. Ne pointez
jamais les essais de nettoyage vers la base de production.

Contrôles :

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
git diff --check
```

## 13. Sécurité du dépôt et données

- Ne versionnez jamais `.env`, `db.sqlite3`, `media`, les sauvegardes, les clés
  privées ni les données nominatives de production.
- `.env.example` ne contient que des valeurs fictives.
- Les fichiers dans `media` et les bases locale/production sont exclus par
  `.gitignore`; contrôlez toujours `git status` avant une publication.
- Toute clé SMTP/API réellement publiée doit être révoquée et remplacée, même
  si le fichier a ensuite été corrigé.
- Les comptes doivent être individuels. Le compte superadministrateur ne doit
  pas servir à l'usage quotidien des agents.
