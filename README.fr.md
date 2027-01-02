<p align="center">
  <img src="web/art/avatar.svg" width="70" alt="">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/art/wordmark.svg" />
    <img src="docs/assets/wordmark-light.svg" width="210" alt="Mimico">
  </picture>
</p>

<h1 align="center">An Agent That Builds Itself.</h1>

<p align="center"><em>How far can an agent go if it can continuously rewrite itself?</em></p>

<p align="center"><a href="README.md">English</a>&thinsp;·&thinsp;<a href="README.zh-CN.md">简体中文</a>&thinsp;·&thinsp;<a href="README.ja.md">日本語</a>&thinsp;·&thinsp;<a href="README.es.md">Español</a>&thinsp;·&thinsp;<strong>Français</strong></p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/flight.png" />
    <img src="docs/assets/two-ways.gif" width="100%" alt="Pour rejoindre la fleur sur l’autre île, Mimico peut se fabriquer des ailes et s’envoler ou construire un pont et traverser à pied." />
  </picture>
</p>

Vous choisissez la destination. Mimico trouve le chemin. Donnez à cet agent d’IA un objectif et quelques outils pour commencer. Il peut en concevoir de nouveaux, réécrire ses plugins ou créer d’autres agents pour l’aider. Avec Mimico, nous explorons l’auto-amélioration récursive (RSI, pour *recursive self-improvement*). Il peut même créer un tableau de bord pour vous permettre de juger par vous-même des effets de ses modifications.

[Principes de conception de Mimico (en anglais)](docs/design.md) · [Version en chinois simplifié](docs/design.zh-CN.md)

## Démarrage rapide

Nous recommandons **Docker Compose** sur une machine de confiance équipée de Docker Engine 26 ou ultérieur et d’une version récente de Compose V2. La console doit avoir accès au socket Docker. Pour un fonctionnement continu, choisissez un serveur toujours allumé. Pour des essais sur macOS ou Windows, utilisez Docker Desktop avec des conteneurs Linux. Seul Linux x86-64 a été testé.

**Par défaut, les programmes DSH peuvent envoyer des données aux sites publics en HTTPS**, y compris après une mise à jour. Pour [désactiver cet accès](docs/docker.md#network-access), ajoutez `MIMICO_NETWORK=offline` au fichier `.env` avant de lancer Compose. Le modèle et les outils configurés par l’administrateur restent disponibles. Les outils HTTPS créés par l’agent nécessitent le mode public.

À la racine du dépôt, exécutez la commande suivante.

```sh
docker compose up -d --build
```

Pour une nouvelle instance ou lors de la mise à niveau depuis une version sans comptes, exécutez cette commande une seule fois après le démarrage de la console. Saisissez le code à usage unique dans la [console](http://127.0.0.1:3000/) dans les 15 minutes pour créer le premier compte administrateur. Par la suite, connectez-vous avec votre nom d’utilisateur et votre mot de passe.

```sh
docker compose exec -u 1000 -w /opt/app console python -m mimico.accounts setup
```

Connectez un modèle et [donnez un objectif à Mimico](#donner-un-objectif-à-mimico). Compose charge le parcours de prise en main, les connexions et l’extension de recherche. L’outil `web_search` est désactivé au départ. Les exemples ne sont pas préinstallés.

Arrêtez Mimico avec `docker compose stop` et relancez-le avec `docker compose up -d`. Mimico redémarre automatiquement avec Docker, sauf si vous l’avez arrêté manuellement.

Après avoir mis à jour le code, reconstruisez les images Docker avec `docker compose up -d --build`. Pour une installation manuelle, exécutez `python -m pip install -r requirements.txt` dans l’environnement virtuel, puis redémarrez Mimico.

Compose conserve les paramètres de connexion chiffrés dans le volume `data` et la clé principale dans `keys`. Conservez ces deux volumes et sauvegardez-les séparément. **Évitez `docker compose down -v`**, qui les supprime tous les deux. Consultez le [guide de déploiement et de vérification avec Docker](docs/docker.md).

Sur une nouvelle instance, l’agent principal et les agents internes utilisent par défaut le profil `sdk-minimal` de [DeepSeek Harness (DSH)](docs/dsh.md). Si vous réutilisez un répertoire de données existant, Mimico conserve le moteur d’exécution d’origine.

### Installation manuelle facultative sur Linux avec exemples

Sur un hôte Linux qui autorise la création d’espaces de noms utilisateur sans privilèges, lancez Mimico avec un compte dédié sans privilèges. La configuration testée comprend Python 3.12, Bubblewrap 0.12, `libseccomp.so.2`, `util-linux` et le Python 3 du système. Certaines distributions fournissent une version trop ancienne de Bubblewrap. Commencez par [vérifier l’isolation](docs/sandbox.md). Si elle est indisponible, le service refuse de démarrer les agents natifs.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'from mimico.sandbox import available; assert available()'
docker build -t mimico-harness:0.3.0rc2 harness
python -m mimico --examples
```

La version du SDK est fixée à 0.3.0rc2 dans l’image. Le processus du service doit avoir accès au socket Docker local `/var/run/docker.sock`. Pour essayer uniquement les exemples hors ligne, vous pouvez vous dispenser de construire l’image et lancer `MIMICO_HOME=.var/examples python -m mimico --profile native --examples`.

Pour la configuration initiale, ouvrez un second terminal à la racine du dépôt, activez le même environnement virtuel et exécutez `python -m mimico.accounts setup` avec la même valeur de `MIMICO_HOME` que le serveur. Saisissez le code dans la console pour créer le premier compte administrateur.

### Essayer un exemple sans modèle

Ouvrez la [console locale](http://127.0.0.1:3000/). Vous pouvez faire ce premier essai sans modèle. L’interface s’affiche en anglais par défaut. Cliquez sur le globe en haut à droite pour choisir entre English, 简体中文, 日本語, Español et Français. Le navigateur mémorise votre choix. Les instructions qui suivent reprennent les libellés de l’interface en français.

La page d’accueil affiche une île flottante en plein écran. Pour ouvrir « Plus », survolez la grille en haut à droite, cliquez dessus ou touchez-la. Vous pouvez aussi appuyer sur Ctrl + K ou ⌘ + K.

1. Ouvrez « Plus → Exemples ». Sur la carte « Solaire et batterie à domicile », cliquez sur « Lancer l’exemple ». Vous verrez sur la même page une comparaison des scénarios sans batterie (0 kWh), avec une batterie de 4 kWh et avec une batterie de 8 kWh.
2. Cliquez sur le tableau de bord pour l’ouvrir dans un nouvel onglet (`#board/<version>`). Faites varier la capacité de la batterie et comparez les valeurs « Achats du soir (kWh) » et « Coût par jour ». La simulation laisse la configuration enregistrée intacte.
3. Dans « Plus », ouvrez « Activité récente » et cliquez sur « Revoir ». Déplacez le curseur ou avancez pas à pas pour consulter les actions et leurs résultats. La relecture ne relance aucune commande.

La page « Exemples » propose aussi « Rédaction tech », qui simule la publication sur un compte consacré aux technologies, et « Simulation de portefeuille », qui retrace les rendements d’un portefeuille d’actions et d’obligations. Chaque exemple a son propre répertoire et conserve ses données en local. « Lancer l’exemple » exécute uniquement le programme hors ligne de ce répertoire, sans occuper de place dans le quota d’agents ni réveiller l’agent principal.

Si vous cliquez sur « Définir comme objectif » puis validez, l’agent principal prend lui-même les décisions. Cette option nécessite de [connecter un modèle](#connecter-un-modèle). La description de l’outil de simulation n’est fournie à l’agent principal que si l’objectif correspondant est actif. Pour démarrer avec une instance vierge, omettez `--examples` au lancement. Les versions déjà installées sont conservées.

### Donner un objectif à Mimico

Une fois le modèle connecté, cliquez sur « Discuter avec Mimico » en bas de la page d’accueil ou sur le petit personnage. Sélectionnez « Nouvel objectif », saisissez votre objectif et appuyez sur Entrée pour l’envoyer. Utilisez Maj + Entrée pour aller à la ligne.

**Images dans la discussion.** Cliquez sur le trombone, collez une capture d’écran ou faites glisser une image dans la zone de saisie. Vous pouvez envoyer des images sans texte dans la discussion. Pour créer un objectif, ajoutez aussi une description. Seules les images fixes au format PNG, JPEG ou WebP sont acceptées. Vous pouvez joindre jusqu’à quatre images par message (8 Mio par image, 12 Mio au total).

Utilisez un modèle qui accepte les images avec l’agent principal ou un agent interne. Mimico supprime les métadonnées, réduit les grandes images, enregistre une copie dans la base de données de l’instance et l’envoie au modèle configuré. Masquez les informations sensibles avant l’envoi.

La discussion résume le travail en cours et le prochain réveil. Ouvrez « Plus → Planification » (`#schedule`) pour voir quels agents travaillent, l’heure locale du prochain réveil de chacun et sa raison. La liste signale les nouvelles tentatives automatiques et affiche séparément les réveils en pause. Cliquez sur l’état en haut à gauche de la page d’accueil pour consulter les détails, suspendre le travail ou le reprendre.

Pour réorienter le travail, envoyez un message dans « Discussion » ou commentez une étape pendant la relecture. Vous pouvez aussi sélectionner du texte ou une valeur dans un tableau de bord, cliquer sur « Citer dans le commentaire » et modifier le message avant de l’envoyer. Mimico y joint automatiquement le nom et la version du tableau de bord. La page indique si le message a été remis et affiche ensuite les progrès de l’agent principal. Lorsqu’une mise à jour du tableau de bord est disponible, vous choisissez quand passer à la nouvelle version.

Cliquez sur le panneau en bois pour découvrir les compagnons, les outils et les tableaux de bord de l’île. Chaque nouvel agent y apparaît sous les traits d’un compagnon. Cliquez sur lui pour voir sa tâche et son état. L’« Atelier d’outils » apparaît dès que vous publiez un outil ou connectez une API externe. Une fois votre propre tableau de bord publié, ouvrez-le depuis l’« Observatoire des tableaux de bord ». Les exemples et les compagnons arrêtés ne figurent pas sur l’île.

Mimico peut prendre l’initiative de vous écrire. Le bouton de discussion s’illumine sur la page d’accueil quand un message attend d’être lu. Mimico peut aussi afficher brièvement au-dessus de sa tête une phrase et une animation en pixel art qu’il a dessinée. Le menu « Plus » permet de consulter la chronologie, de gérer les agents et d’examiner la mémoire et les outils.

## Premiers pas, recherche sur le Web et connexions

Compose charge déjà ces extensions. Pour un lancement manuel sur Linux, ajoutez celles dont vous avez besoin à la commande de démarrage.

```sh
python -m mimico --extension integrations.welcome \
  --extension integrations.search --extension integrations.connections
```

Le parcours [Premiers pas](docs/first-steps.md) vous propose de choisir la langue avant de connecter le modèle. Vous pouvez passer cette étape. Le jeu du prénom se déroule dans une instance isolée. Une fois la partie terminée, choisissez une carte et adaptez le texte de votre premier objectif avant de l’envoyer. Les six cartes proposent des objectifs modifiables intitulés « Publicité e-commerce », « Améliorer un modèle prédictif », « Veille sectorielle », « Gérer un projet open source », « Simulation sur actions américaines » et « Animer mon compte X ». Sélectionner une carte n’installe aucun outil et ne déclenche aucune opération sur un compte.

- Dans « Paramètres → Connexions » ou via l’icône de clé du chat, saisissez l’URL de base, l’identifiant du modèle, la clé API et les identifiants des services de recherche et des outils. La fenêtre précise comment les clés sont conservées et permet de les supprimer. Mimico vérifie la connexion au premier appel. Gardez les clés hors des objectifs et des messages.
- Lorsque l’agent principal crée un outil HTTPS, vérifiez la méthode et l’URL sur la carte du chat. Saisissez vos identifiants dans le formulaire dédié ou choisissez une connexion existante. L’autorisation permet des appels répétés à cette adresse. Gérez les accès dans **Outils**.
- Pour réutiliser une clé API ou un jeton Bearer, choisissez la connexion d’origine et cliquez sur **Autoriser la réutilisation** pour chaque outil. Le nom d’hôte et les en-têtes d’authentification doivent correspondre. Les identifiants de service sont réservés aux requêtes `GET` explicitement autorisées par le serveur. Si vous remplacez ou révoquez les identifiants d’origine, vous devrez à nouveau autoriser les outils qui en dépendent.
- Pour [OAuth 2.0](docs/docker.md#oauth-20), copiez l’URL de rappel de la carte dans les paramètres de l’application et connectez-vous sur le site du fournisseur. Si celui-ci émet un jeton de renouvellement, Mimico renouvelle l’accès au besoin. Chaque opération supplémentaire requiert votre accord.
- `web_search` prend en charge Mwmbl sans clé, SearXNG auto-hébergé, et Brave Search ou Tavily avec votre propre clé. Mwmbl est désactivé par défaut. Dans **Connexions**, activez **Utiliser Mwmbl** et cliquez sur **Appliquer**. Le fournisseur actuel reste actif tant que vous n’appliquez pas le changement. Avant d’activer la recherche, consultez les [conditions d’utilisation, les licences et les limites de confidentialité](docs/first-steps.md#联网搜索与凭据).

La commande `python -m mimico` seule ne charge aucune de ces extensions.

## Connecter un modèle

### Chat Completions compatible avec OpenAI

L’API Chat Completions compatible avec OpenAI convient à la programmation et aux tâches qui mobilisent plusieurs outils. Le modèle doit prendre en charge les appels de fonctions et `parallel_tool_calls=false`. Après avoir activé `integrations.connections`, ouvrez `/#connect/model`. Saisissez l’URL de base HTTPS du fournisseur (par exemple `https://your-provider.example/v1`), l’identifiant du modèle et votre clé API. Le service ajoute `/chat/completions` à l’URL. Saisissez à nouveau la clé si vous changez l’adresse ou l’identifiant du modèle. Dans **Paramètres avancés du modèle**, adaptez la fenêtre de contexte et la longueur maximale de sortie à votre fournisseur. Les valeurs par défaut sont de 128 000 et 4 096 jetons. Les changements prennent effet au prochain réveil.

Si vous gérez le modèle sur l’hôte, injectez `OPENAI_API_KEY` à l’aide du gestionnaire de secrets de l’hôte et définissez les variables d’environnement ci-dessous. La console ne peut pas modifier une connexion gérée par l’hôte.

```sh
export OPENAI_BASE_URL=https://your-provider.example/v1
export MIMICO_MODEL=your-model-id
python -m mimico
```

### Qwen3 en local

Qwen3 en local permet de tester les fonctionnalités sans clé API. Il vous faut aussi Node.js 22+, npm, le paquet précompilé de `node-llama-cpp` pour votre plateforme et le fichier [Qwen3-1.7B GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) à télécharger séparément. Les tests ont été réalisés avec la quantification Q8_0 et Node.js 24. Le dépôt ne contient pas les poids du modèle.

```sh
npm ci --prefix local
MIMICO_HOME=.var/qwen python -m mimico --gguf /path/to/qwen.gguf --label 'Qwen3 · 1.7B' --examples
```

Depuis la page d’accueil, ouvrez la discussion et envoyez « Utilise l’outil bash pour exécuter pwd. » Dans « Chronologie », ouvrez « Résultat de l’outil » et vérifiez que la commande renvoie `/work`.

Le processus auxiliaire local traite les requêtes une par une. Il utilise le format natif de Qwen3 pour les appels d’outils et limite la sortie à 256 jetons. Le démarrage à froid et le traitement de longues entrées peuvent être lents. Un petit modèle peut se tromper d’outil. Si l’agent doit réécrire son propre code ou déléguer des tâches complexes, privilégiez un modèle plus performant en programmation. Les appels au modèle et les opérations sur des services externes peuvent entraîner des frais.

## Appeler des outils depuis un programme

Dans un programme Python, Mimico peut utiliser `from mimico import tools` pour découvrir et appeler des outils. Le programme peut choisir l’action suivante en fonction de chaque résultat, puis transmettre une synthèse au modèle. L’agent principal et les agents internes peuvent publier ces programmes sous forme d’outils réutilisables. Consultez le guide [Combiner des outils en Python](docs/program-tools.md).

## Une instance, un agent principal

- **Objectifs et retours** — Un même agent principal peut travailler dans plusieurs domaines. Vous pouvez lui envoyer un commentaire depuis un tableau de bord, la chronologie ou la discussion. S’il est en veille, son réveil est immédiatement mis en file d’attente. S’il travaille, Mimico vérifie l’arrivée de vos messages avant et après chaque requête d’inférence. Les nouveaux messages ont priorité sur les décisions antérieures que Mimico n’a pas encore transmises. Pendant une pause manuelle, les messages restent en attente. Mimico ne peut pas annuler les actions déjà effectuées sur un service externe.
- **Plugins modifiables** — Chaque agent peut écrire des plugins Cordis dans son espace de travail. Ils sont chargés à son prochain réveil. Si le démarrage échoue, l’agent peut revenir à la version précédente. Vous trouverez la configuration et les points d’entrée des plugins dans « Paramètres avancés ». Consultez le guide [Exécution et récupération](docs/dsh.md).
- **Contexte** — Avec [Live Context](plugins/live-context/README.md), l’agent peut modifier l’historique que DSH présentera au modèle lors de la prochaine inférence. Mimico conserve séparément les événements d’origine, les objectifs de l’utilisateur enregistrés en base de données et les résultats des opérations.
- **Autres agents** — Chaque agent interne dispose de sa propre session DSH et de son propre espace de travail. [Codex et Claude Code](docs/connectors.md) se connectent depuis des appareils externes. Si un appareil cesse d’envoyer ses signaux de présence, la tâche reste en attente de vérification pour éviter de l’exécuter une seconde fois sur une autre machine.
- **Compatibilité avec les versions antérieures** — Les instances Native existantes et les modèles GGUF locaux conservent les [programmes d’exécution Python et les modèles de configuration](docs/extend.md). Le jeu du prénom en environnement isolé utilise aussi cet ancien mode d’exécution. Les exemples fournis suivent des [procédures hors ligne indépendantes](docs/extend.md#示例库). L’[exécuteur DSH facultatif](docs/harness.md) que l’agent principal des anciennes versions peut créer se configure séparément.
- **Outils et accès** — L’agent principal décide quand créer ou partager un outil. Vous autorisez chaque opération HTTPS qui exige des identifiants. Limitez les permissions, fixez des quotas et utilisez des clés d’idempotence pour les actions externes.

## Déploiement

Réservez les [comptes](docs/accounts.md) aux personnes de confiance. Tous les utilisateurs partagent le même agent et le même historique. Les membres peuvent discuter avec l’agent et créer des objectifs. Ces demandes peuvent entraîner des frais d’utilisation du modèle et déclencher des actions externes. Les administrateurs gèrent aussi les utilisateurs, les outils et les connexions.

Par défaut, Compose limite l’accès à la console à l’adresse de bouclage de l’hôte. Pour l’accès à distance, utilisez un proxy inverse HTTPS et protégez séparément les routes des workers comme indiqué dans le [guide de connexion des appareils](docs/connectors.md). N’exposez jamais directement le port du service. Utilisez un compte Linux ou une machine virtuelle dédiée et limitez les ressources des espaces de travail en matière de disque, de processeur et de mémoire.

| Variable | Valeur par défaut | Rôle |
| --- | --- | --- |
| `MIMICO_HOME` | `.var/`, `/data` avec Compose | Répertoire de la base SQLite, des espaces de travail, des données des applications et du fichier facultatif `environment.json`. Un seul processus par répertoire |
| `MIMICO_VAULT_KEY_FILE` | Non définie, `/keys/master` avec Compose | Pour une installation manuelle, indiquez un fichier de clé privé de 32 octets en dehors de `MIMICO_HOME` pour activer le chiffrement. Sinon, les clés saisies dans la console restent en mémoire jusqu’au redémarrage. |
| `MIMICO_TEMPLATE` | `default` | Utilisé uniquement à l’initialisation d’une instance Native |
| `MIMICO_MAX_AGENTS` | 16 | Nombre maximal d’agents qui ne sont pas à l’arrêt, agent principal compris |
| `MIMICO_TURNS` | 12 | Nombre maximal d’inférences réussies par réveil sous DSH. Dans les anciennes versions, cette valeur limite le nombre d’itérations de la boucle |
| `MIMICO_IDLE_SECONDS` | 0 | À partir de 60 secondes, l’agent principal vérifie périodiquement son avancement s’il a un objectif actif et n’a programmé aucun réveil |
| `MIMICO_GGUF` | Vide | Chemin vers les poids de Qwen3 en local. Le modèle local est prioritaire sur le modèle distant |

Le code source des applications, les messages et les journaux peuvent contenir des données métier. Arrêtez le service puis sauvegardez tout le répertoire de données. Si le chiffrement est actif, sauvegardez la clé principale séparément. Le retour à une version antérieure du code conserve les données métier actuelles. Après un redémarrage imprévu, Mimico peut reprendre automatiquement les activités DSH dont l’état indique explicitement qu’elles attendaient une réponse du modèle. Si le résultat d’une opération externe est incertain, vérifiez-le avant de reprendre.

[Procédure de vérification et limites](docs/verification.md) · [Mécanismes d’isolation](docs/sandbox.md) · [Connecter des appareils externes](docs/connectors.md) · [DeepSeek Harness](docs/dsh.md)

Le code de Live Context, de la gestion du budget de contexte, du traitement des médias et du transport des requêtes vers les modèles est adapté du projet interne [dataelement/CSI-brain](https://github.com/dataelement/CSI-brain/tree/b7ddd4e0b64e4208c7bc4208f6bbf16b3fa7a794).
