# LoLMonitor

**HUD local et sélection automatique de cosmétiques pour League of Legends et Teamfight Tactics.**

LoLMonitor réunit un HUD accessible dans le navigateur, des outils de suivi et des fonctions de sélection de cosmétiques s'appuyant sur l'API locale du client Riot (LCU). Le programme s'exécute sur votre PC : il ne s'agit pas d'un service hébergé.

[Télécharger la dernière version Windows](https://github.com/stiky-ai/LoLMonitor/releases/latest)

Des versions autonomes de **LoLMastery**, **ChampSelectPull**, **LoLRandomSkin** et **TFTRandomSkin** sont aussi publiées dans la [liste des releases](https://github.com/stiky-ai/LoLMonitor/releases).

À partir de la première release qui intègre cette fonction, les interfaces Windows de LoLMonitor, LoLMastery et ChampSelectPull proposent un bouton de mise à jour en haut à droite. Il installe la dernière release du produit concerné, puis redémarre l'application; les préférences locales sont conservées. Le redémarrage est confirmé avant de valider la mise à jour; si l'application ne démarre pas, l'ancienne version est restaurée et relancée. Les versions antérieures doivent être mises à jour manuellement une première fois.

> **À savoir :** LoLMonitor est un projet communautaire non officiel, sans affiliation ni approbation de Riot Games. Certaines fonctions utilisent l'API locale du client Riot, qui n'est pas une API publique stable. Elles peuvent cesser de fonctionner après une mise à jour du jeu ou du client.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Démarrage rapide — version Windows](#démarrage-rapide--version-windows)
- [Lancer depuis les sources](#lancer-depuis-les-sources)
- [Données locales et confidentialité](#données-locales-et-confidentialité)
- [Dépannage](#dépannage)
- [Développement et publication](#développement-et-publication)
- [Licence](#licence)
- [English](#english)

## Fonctionnalités

- **HUD LoL dans le navigateur** : suivi en direct des équipes, estimation de l'or à partir des objets, différence d'or et minuteurs de sorts.
- **Maîtrises** : consultation des maîtrises du compte connecté, actualisation automatique à la fin d'une partie LoL et bouton d'actualisation manuelle. Pendant la sélection, les champions alliés choisis et ceux disponibles sur le banc ARAM sont signalés dans la liste.
- **Défis LoL** : onglet intégré au HUD et mode autonome avec progression totale et rang dynamique mis en évidence en haut (hors Héritage), points attribués, rangs et barres de progression par catégorie, ainsi que catégories/sous-catégories repliables et cartes illustrées aux rangs colorés. Les listes de champions montrent le roster complet et grisent les champions validés. Les sections des défis suivis et presque atteints réutilisent les cartes complètes; « Presque atteints » est repliable et ouvert par défaut. La catégorie Héritage est séparée tout en bas.
- **Historique LoL** : sauvegarde locale des nouvelles parties détectées par le client et prise en charge des imports ponctuels OP.GG ou de l’historique LCU avec leur provenance, filtres par champion joué avec autocomplétion sur tout le roster, ou par compte et jusqu’à quatre coéquipiers (suggestions des cinq plus fréquents, hors parties Custom et entraînement, avec pseudo et identité Riot), mode, périodes rapides, dates personnalisées ou segments ranked, tableau des joueurs, builds (avec icônes des augmentations quand disponibles), rangs par joueur et moyennes d’équipe/de partie si disponibles, liens DPM, dégâts proportionnels au maximum et statistiques avancées. Les segments Solo/Duo et Flex sont détectés à la baisse du total W/L; leurs compteurs, parties enregistrées et derniers rangs connus sont consultables séparément. Les deltas LP et de maîtrise ne sont affichés que s'ils sont vérifiables.
- **ChampSelectPull** : pool configurable par poste avec icônes LoL; choisir une suggestion ajoute immédiatement le champion. Les réglages de poste de chaque carte sont repliés par défaut et s’ouvrent avec le chevron. ARAM est activé par défaut mais ignoré par les filtres au départ. Le bouton **ALL** réinitialise les filtres; clic gauche filtre sur un seul poste, clic molette ajoute ou retire des postes en OU, clic droit exclut un poste. Tri alphabétique ou par maîtrise; les champions bannis/verrouillés sont grisés et les favoris ARAM portent un cœur dans Maîtrise.
- **Préférences LoL** : bibliothèque de skins et favoris, avec sélection automatique de skins et de sorts d'invocateur pendant la sélection des champions.
- **Icônes d'invocateur** : préférences d'icône par défaut ou par champion.
- **Cosmétiques TFT** : favoris et sélection automatique de compagnons, skins de carte, dégâts et zoom; le bouton **Farfadet de base en ARAM** en haut de l'interface choisit le Poro de base.
- **Automatismes indépendants** : interrupteurs LoL et TFT toujours visibles en haut du HUD, avec un état mémorisé séparément pour chaque jeu.

Le HUD web et LoLMastery sont servis sur le PC, respectivement sur les ports **5000** et **5001**. Leurs interfaces, ainsi que les autres vues web du projet, s’adaptent aux écrans de téléphone. Pour y accéder depuis un téléphone connecté au même réseau, utilisez l’adresse IP locale du PC; `127.0.0.1` ne désigne que l’appareil qui ouvre l’adresse.

## Démarrage rapide — version Windows

1. Ouvrez la page [Dernière version](https://github.com/stiky-ai/LoLMonitor/releases/latest) et téléchargez `LoLMonitor-windows-x64.zip`.
2. Extrayez **tout** le contenu du ZIP dans un dossier, par exemple `Documents\LoLMonitor`.
3. Lancez `LoLMonitor.exe`. Une icône LoLMonitor apparaît dans la zone de notification et le HUD s'ouvre dans votre navigateur.
4. Au premier lancement, choisissez si LoLMonitor doit démarrer avec Windows. Ce choix est facultatif et modifiable ensuite dans le menu de l'icône.
5. Cliquez sur l'icône pour rouvrir le HUD, afficher les journaux en direct ou quitter LoLMonitor.
6. Pour les fonctions qui utilisent le client Riot, démarrez League of Legends et connectez-vous. Pour les données en partie, lancez également une partie.

LoLMonitor fonctionne sans fenêtre de terminal. Les journaux sont conservés localement dans `%LOCALAPPDATA%\LoLMonitor\logs` et consultables depuis l'icône. Le bouton de mise à jour en haut à droite du HUD installe la dernière release LoLMonitor et redémarre automatiquement l'application. L'exécutable Windows est autonome : Python n'a pas besoin d'être installé.

### Accès depuis un téléphone (réseau local)

1. Démarrez l’application sur le PC et vérifiez que le téléphone est connecté au même réseau Wi-Fi.
2. Sur le PC, exécutez `ipconfig` et relevez l’**Adresse IPv4** de l’adaptateur connecté au réseau (par exemple `192.168.1.25`).
3. Dans le navigateur du téléphone, ouvrez `http://192.168.1.25:5000` pour le HUD ou `http://192.168.1.25:5001` pour LoLMastery, en remplaçant l’exemple par l’adresse IPv4 du PC.
4. Si le pare-feu Windows le demande, autorisez l’application sur les **réseaux privés**. Si la connexion échoue, vérifiez que le pare-feu autorise le port utilisé sur le réseau privé.

L’accès n’est pas protégé par mot de passe : tout appareil ayant accès à ce réseau local peut ouvrir ces interfaces. Utilisez-les uniquement sur un réseau privé de confiance et ne configurez pas de redirection de ports vers Internet.

### Prérequis et limites

- Windows 64 bits.
- Le client Riot doit être ouvert et connecté pour les fonctions qui lisent ou appliquent des sélections via la LCU.
- Une connexion Internet est utilisée pour récupérer les noms, versions et images publiques de **Data Dragon**. Sans réseau, certaines images ou informations peuvent manquer.
- Les icônes et noms d’augmentations de l’Historique proviennent du catalogue public CommunityDragon. Les effets français sont importés une fois dans `%LOCALAPPDATA%\LoLMonitor\augment_effects_fr.json`, puis restent disponibles hors ligne. La première ouverture des statistiques peut nécessiter le téléchargement des données publiques.
- Pour actualiser ou précharger les effets, exécuter `python scripts/import_augment_descriptions.py`; ce script enregistre le cache local sans modifier les préférences du jeu.
- Les rangs sont recherchés via le client LoL ; une clé Riot Developer facultative peut servir de secours. Voir [Configurer les rangs de l’Historique](#configurer-les-rangs-de-lhistorique).
- Le HUD, les maîtrises, Défis, ChampSelectPull autonome et le client utilisent des ports locaux fixes (HUD : `5000`; maîtrises : `5001`; ChampSelectPull : `5002`; Défis : `5003`; API de données de partie : `2999`). Si l'un des ports des applications est déjà occupé, son serveur ne pourra pas démarrer.

### Configurer les rangs de l’Historique

1. Connectez le client LoL. Les identités et rangs des parties EOG et des imports client sont complétés en arrière-plan lorsque les données sont disponibles ; les liens DPM nécessitent un Riot ID complet.
2. Pour compléter les anciennes parties, ouvrez **Historique** puis **Classements des joueurs · client et API Riot** et cliquez sur **Compléter les anciennes parties · rang actuel**. Le recalcul d'une partie reste aussi disponible. Les rangs récupérés après coup sont indiqués comme **actuels** et peuvent différer de ceux à la date de la partie.
3. En secours facultatif, configurez une clé depuis le [portail Riot Developer](https://developer.riotgames.com/) : choisissez la région, collez la clé et cliquez sur **Tester et enregistrer**. Une clé de développement expire après 24 h ; les clés personnelles ou de production nécessitent un enregistrement conforme aux conditions Riot.
4. **Effacer la clé** supprime le secours API. Si aucune source ne répond, les données restent indisponibles sans bloquer l’historique. La LCU n'est pas une API stable et peut changer.

La clé n’est jamais renvoyée à la page web ni ajoutée aux journaux. Depuis les sources, elle est conservée dans `riot_api_key.json` à la racine du projet, fichier ignoré par Git. Dans l’exécutable Windows, elle est conservée dans `%LOCALAPPDATA%\LoLMonitor\riot_api_key.json`. N’envoyez ni ne partagez ce fichier.

## Lancer depuis les sources

Pour le développement ou pour exécuter le projet avec Python :

1. Installez Python **3.10 ou plus récent**.
2. Récupérez le code source (par exemple en clonant le dépôt).
3. À la racine du projet, installez les dépendances :

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Lancez le programme complet :

   ```powershell
   python main.py
   ```

Modes disponibles :

```powershell
python main.py hud      # HUD, maîtrises et ChampSelectPull
python main.py mastery  # LoLMastery autonome
python main.py defis    # défis LoL autonomes
python main.py champselectpull  # ChampSelectPull autonome
python main.py skin     # sélection automatique LoL uniquement
python main.py tft      # sélection automatique TFT uniquement
```

Le mode par défaut (sans argument) démarre le HUD, le randomizer LoL et le randomizer TFT; le HUD global s'ouvre automatiquement dans le navigateur par défaut. Les onglets **Historique**, **Maîtrise**, **Défis** et **ChampSelectPull** sont intégrés au HUD. Le mode `mastery` et le lanceur direct `python lol_mastery.py` ouvrent LoLMastery seul; `defis` ouvre le mode Défis seul; le mode `champselectpull` et `python champselect_pull.py` ouvrent ChampSelectPull seul. Le pool est conservé dans `champselect_pull_prefs.json`, partagé entre les deux interfaces. Depuis le PC, le HUD global est sur **http://127.0.0.1:5000** et LoLMastery sur **http://127.0.0.1:5001**; depuis un autre appareil du réseau, utilisez l’adresse IP du PC comme décrit ci-dessus. ChampSelectPull autonome est sur **http://127.0.0.1:5002** et Défis autonome sur **http://127.0.0.1:5003**. Pour les développeurs, `lol_hud.py` est également un HUD LoL autonome.

### Repères dans le code

| Fichier | Rôle |
|---|---|
| `main.py` | Lance le HUD, les maîtrises et les randomizers, ou un mode individuel. |
| `background_mode.py` | Icône de notification, journaux en direct et démarrage Windows de la release LoLMonitor. |
| `hud_monitor.py` | HUD LoL/TFT, interrupteurs d'automatisation, routes web locales et préférences. |
| `match_history_service.py`, `match_history_view.py` | Collecte LCU, stockage SQLite local et vue Historique/Statistiques. |
| `scripts/import_augment_descriptions.py` | Import et mise en cache local des effets français depuis les données de jeu CommunityDragon. |
| `lol_mastery.py` | Application web autonome de consultation des maîtrises. |
| `defis.py` | Application autonome de consultation et de suivi des défis LoL. |
| `challenge_service.py` | Lecture LCU des défis et préférences locales des défis suivis. |
| `champselect_pull.py` | Vue intégrée au HUD et application autonome ChampSelectPull. |
| `champselect_pull_service.py` | Préférences locales partagées de pool et favoris ChampSelectPull. |
| `mastery_service.py` | Chargement des maîtrises depuis le client Riot et catalogue Data Dragon partagé. |
| `skin_randomizer.py` | Sélection LoL des skins, sorts et icônes via la LCU. |
| `tft_randomizer.py` | Sélection des cosmétiques TFT via la LCU. |
| `lol_random_skin.py`, `tft_random_skin.py` | Points d'entrée des exécutables LoLRandomSkin et TFTRandomSkin. |
| `prefs_manager.py` | Fonctions de gestion des préférences LoL. |
| `test_tft_endpoints.py` | Diagnostic manuel des endpoints TFT; nécessite un client Riot actif et écrit un journal. |

## Données locales et confidentialité

- L'application communique avec le client Riot via son interface locale (LCU) sur le PC. Certaines fonctions appliquent des sélections au client, notamment des skins, sorts, icônes ou cosmétiques : elles ne sont pas uniquement en lecture.
- Le mot de passe temporaire du fichier `lockfile` Riot sert à authentifier les requêtes locales à la LCU. Il n'est pas nécessaire de le copier dans la configuration de LoLMonitor. Ne le partagez pas, et ne partagez pas de journaux qui pourraient contenir des réponses du client.
- Data Dragon fournit des données et images publiques. Le projet peut nécessiter Internet pour les récupérer; les appels à Data Dragon ne nécessitent pas les identifiants LCU.
- Dans les releases Windows, les préférences et l’état ON/OFF des automatismes sont enregistrés dans `%LOCALAPPDATA%\LoLMonitor\skin_prefs.json` (LoL) et `%LOCALAPPDATA%\LoLMonitor\tft_prefs.json` (TFT); ces fichiers restent locaux et ne sont pas inclus dans les archives. Les ZIP LoLMonitor, LoLMastery et ChampSelectPull contiennent le pool ChampSelectPull initial (`champselect_pull_prefs.json`), importé dans `%LOCALAPPDATA%\LoLMonitor` au premier lancement uniquement si aucune préférence locale n’existe déjà. Les anciens fichiers trouvés dans le répertoire courant ou à côté de l’exécutable sont également importés sans supprimer les sources ni remplacer une préférence existante. En mode source, les fichiers restent dans le répertoire de travail. Les automatismes sont actifs par défaut pour les préférences existantes.
- Le choix de démarrage Windows est enregistré pour l'utilisateur actuel; il peut être modifié dans le menu de l'icône. Les journaux restent sur le PC, sont limités en taille et accessibles en direct depuis cette icône.
- Le pool ChampSelectPull et ses postes sont enregistrés dans `%LOCALAPPDATA%\LoLMonitor\champselect_pull_prefs.json` dans les releases Windows (ou dans le répertoire de travail en mode source). Cette configuration est partagée entre le HUD, LoLMastery et l'application autonome; le pool initial est fourni dans les archives de ces produits et les choix enregistrés localement sont conservés entre les connexions et les versions.
- Les défis suivis sont enregistrés localement dans `challenge_prefs.json` en mode source ou `%LOCALAPPDATA%\LoLMonitor\challenge_prefs.json` dans une release Windows. Les étoiles de défis dans Mastery n’apparaissent que pour les défis dont la LCU fournit des identifiants de champions.
- Les noms, groupes et chemins d’icônes des défis utilisent le catalogue statique public CommunityDragon; les données de progression du compte restent lues localement depuis la LCU et ne sont pas envoyées à ce service.
- L'Historique conserve les parties détectées par le client et les parties importées ponctuellement depuis OP.GG ou l’historique LCU dans `%LOCALAPPDATA%\LoLMonitor\match_history.sqlite3`; leur provenance est indiquée. Les parties et statistiques des joueurs restent sur cet appareil. Les segments ranked sont estimés au premier relevé dont le total W/L baisse (les dates officielles de segment ne sont pas fournies par les endpoints LCU de rang utilisés); les relevés de compteurs préexistants sont récupérés depuis les copies locales de fin de partie disponibles. Les champs absents de la source restent indisponibles; LP et maîtrise ne sont affichés que s'ils sont confirmés. Supprime ce fichier si tu veux effacer l'historique.
- Si nécessaire et si la clé Riot est configurée, les identifiants Riot des joueurs sont envoyés à l’API officielle Riot pour compléter les données indisponibles via le client. La clé reste locale (fichier `riot_api_key.json`, ignoré par Git dans les sources, ou `%LOCALAPPDATA%\LoLMonitor\riot_api_key.json` dans l’exécutable). Les rangs récupérés après coup sont marqués comme actuels; les instantanés des nouvelles parties sont enregistrés après le match.
- LoLMastery conserve jusqu’à 50 gains réels de maîtrise dans `%LOCALAPPDATA%\LoLMonitor\mastery_gain_samples.json` afin de calibrer une estimation médiane après trois gains. Les gains estimés sont marqués comme provisoires; ils ne changent ni niveau ni jetons et sont remplacés si le client fournit ensuite une valeur réelle.
- Fermez l'application si vous ne souhaitez plus qu'elle interroge le client local.

## Dépannage

| Problème | À essayer |
|---|---|
| La page ne s'ouvre pas | Vérifiez que l'icône LoLMonitor est présente et consultez les journaux depuis son menu. Essayez `http://127.0.0.1:5000`; un port déjà utilisé peut empêcher le HUD de démarrer. |
| Aucune donnée de partie | Démarrez une partie de League of Legends. Les données en direct ne sont pas disponibles dans le lobby. |
| Bibliothèque ou maîtrises indisponibles | Vérifiez que le client Riot est ouvert, que vous êtes connecté et que le compte attendu est actif. |
| Maîtrises inchangées après une partie | L’application utilise d’abord le résultat de maîtrise de fin de partie ou le delta réellement observé entre les totaux avant et après partie. Si aucune valeur réelle n’est disponible, elle attend trois gains réels enregistrés avant d’afficher une estimation provisoire; le niveau et les jetons ne sont jamais estimés. |
| Images/noms manquants | Vérifiez votre connexion Internet et réessayez plus tard; ces ressources proviennent de Data Dragon. |
| La sélection automatique ne fonctionne plus | Une mise à jour du client peut modifier la LCU. Consultez les journaux de la console et les notes de la release; ne partagez pas les réponses du client contenant des informations personnelles. |

## Développement et publication

Les releases Windows sont construites par GitHub Actions, dans ce même dépôt. Les versions sont indépendantes par produit : vérifiez les tags existants et choisissez explicitement les prochaines versions. Après avoir poussé le commit à publier et créé les tags sur `main`, utilisez le script ci-dessous. Il valide tous les tags avant publication et pousse chaque tag dans une commande séparée; il ne choisit pas les versions et ne crée pas les tags.

```powershell
git tag v1.0.8                         # LoLMonitor : HUD + maîtrises + LoL + TFT
git tag LoLMastery-v1.0.6              # application de maîtrises autonome
git tag ChampSelectPull-v1.0.2         # application ChampSelectPull autonome
git tag LoLRandomSkin-v1.0.2           # sélection automatique LoL
git tag TFTRandomSkin-v1.0.3           # sélection automatique TFT
.\scripts\publish_releases.ps1 -Tags @(
  "v1.0.8",
  "LoLMastery-v1.0.6",
  "ChampSelectPull-v1.0.2",
  "LoLRandomSkin-v1.0.2",
  "TFTRandomSkin-v1.0.3"
)
```

Ne poussez jamais plus de trois tags à la fois : GitHub ne crée pas d’événement `push` pour les tags lorsqu’une même opération en pousse plus de trois ([documentation GitHub](https://docs.github.com/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)). Le script évite cette limite en poussant les tags un par un; `-WhatIf` valide les prérequis sans pousser.

Après chaque push, vérifiez dans **Actions → Windows releases** qu’un run a démarré pour le tag correspondant, qu’il réussit et que la release contient l’archive ZIP attendue. Un tag distant ne signifie pas que la release est publiée. Si le tag existe déjà mais qu’aucun run n’a démarré, ne le repoussez pas et ne le recréez pas : lancez **Run workflow** avec le tag exact dans `release_tag`. Ce recours nécessite une session GitHub autorisée.

Les tags ont des versions indépendantes. Les noms d'archives sont `LoLMonitor-windows-x64.zip`, `LoLMastery-windows-x64.zip`, `ChampSelectPull-windows-x64.zip`, `LoLRandomSkin-windows-x64.zip` et `TFTRandomSkin-windows-x64.zip`. Seule la release globale LoLMonitor reste la « dernière version » proposée par le lien de téléchargement principal. Aucun des ZIP ne contient les préférences locales. Pour exécuter les vérifications Python de base :

```powershell
python -m py_compile main.py hud_monitor.py mastery_service.py challenge_service.py match_history_service.py match_history_view.py lol_mastery.py defis.py champselect_pull.py champselect_pull_service.py lol_random_skin.py skin_randomizer.py tft_randomizer.py tft_random_skin.py prefs_manager.py
```

## Licence

Le projet est distribué sous licence MIT (voir [`LICENSE`](LICENSE)).

---

## English

**A local browser HUD and automatic cosmetic selection tools for League of Legends and Teamfight Tactics.**

LoLMonitor combines a browser-based HUD, game data views, and cosmetic selection features that use the Riot Client's local API (LCU). It runs on your PC; it is not a hosted service.

[Download the latest Windows release](https://github.com/stiky-ai/LoLMonitor/releases/latest)

Standalone **LoLMastery**, **ChampSelectPull**, **LoLRandomSkin**, and **TFTRandomSkin** builds are also available from the [release list](https://github.com/stiky-ai/LoLMonitor/releases).

> **Please note:** LoLMonitor is an unofficial community project, not affiliated with or endorsed by Riot Games. Some features rely on the Riot Client's local API, which is not a stable public API. They may stop working after a game or client update.

### Features

- **League HUD in your browser:** live team data, item-based gold estimates, gold difference, and summoner-spell timers.
- **Masteries:** view mastery data for the account connected to the client, with automatic refresh after League matches and a manual refresh button.
- **League challenges:** the HUD tab and standalone mode emphasize total points and the current rank (excluding Legacy) at the top, alongside awarded points, category ranks and progress bars, collapsible categories/subcategories, and illustrated rank-colored cards. Complete champion rosters gray out earned champions; tracked and near-complete sections reuse full cards, with the collapsible near-complete section open by default. The Legacy category is separated at the bottom.
- **League match history:** save new matches locally from the Riot Client and support one-time OP.GG or LCU history imports with provenance markers. Filter by the played champion with autocomplete over the full roster, or by account and up to four teammates (autocomplete and the five most frequent suggestions, excluding custom and practice games and requiring a Riot identity and player name), mode, quick/custom date ranges, or ranked segments; inspect player builds (including augment icons when available), player ranks and team/match averages when Riot API is configured, scoreboards, damage bars and advanced stats. Solo/Duo and Flex segments are detected from decreases in the W/L total; their counters, recorded matches, and latest known ranks are shown separately. LP and mastery deltas are shown only when confirmed.
- **ChampSelectPull:** configure a champion pool by position with League icons; selecting a suggestion adds the champion immediately. Each card’s position controls are collapsed by default and open with the chevron. ARAM is enabled by default but ignored by filters initially. The **ALL** button resets filters; left-click filters to one position, middle-click adds or removes positions with OR, and right-click excludes a position. Sort alphabetically or by mastery. Banned/locked champions are dimmed, and ARAM favorites show a heart in the Masteries view.
- **League preferences:** skin library and favorites, with automatic skin and summoner-spell selection during champion select.
- **Summoner icons:** default and per-champion icon preferences.
- **TFT cosmetics:** favorites and automatic selection for companions, map, damage, and zoom skins; the **Base TFT companion in ARAM** switch at the top of the interface selects the default Poro.
- **Independent automation controls:** persistent LoL and TFT switches stay visible at the top of every HUD section.

The web HUD runs locally at **http://127.0.0.1:5000**. You do not need to expose this port to the Internet.

### Quick start — Windows release

1. Open [Latest release](https://github.com/stiky-ai/LoLMonitor/releases/latest) and download `LoLMonitor-windows-x64.zip`.
2. Extract **all** files from the ZIP into a folder, such as `Documents\LoLMonitor`.
3. Run `LoLMonitor.exe`. A LoLMonitor icon appears in the notification area and the HUD opens in your browser.
4. On first launch, choose whether LoLMonitor should start with Windows. This is optional and can be changed later from the icon menu.
5. Use the icon menu to reopen the HUD, view live logs, or quit LoLMonitor.
6. For features that use the Riot Client, start League of Legends and sign in. For live match data, also start a game.

LoLMonitor runs without a terminal window. Logs are stored locally under `%LOCALAPPDATA%\LoLMonitor\logs` and can be viewed from the icon. Starting with the first release that includes the feature, the button in the HUD's top-right corner installs the latest LoLMonitor release and restarts the app. Older installs must be updated manually once. The Windows executable is standalone; Python does not need to be installed.

Starting with the first release that includes the feature, the LoLMonitor, LoLMastery, and ChampSelectPull Windows interfaces provide an update button in the top-right corner. It installs the latest release for that product and restarts the app; local preferences are preserved. The update is confirmed only after the new app responds; if startup fails, the previous version is restored and relaunched. Older installs must be updated manually once.

### Requirements and limitations

- 64-bit Windows.
- The Riot Client must be open and signed in for features that read or apply selections through the LCU.
- An Internet connection is used to retrieve public **Data Dragon** names, versions, and images. Some images or information may be missing while offline.
- Match-history augment icons also use CommunityDragon's public catalog and are optional; they do not prevent match data from being displayed.
- Match ranks use the local client when available; an optional Riot Developer API key can be used as a fallback. See [Configuring match-history ranks](#configuring-match-history-ranks).
- The HUD, masteries, challenges, standalone ChampSelectPull, and client use fixed local ports (HUD: `5000`; masteries: `5001`; ChampSelectPull: `5002`; challenges: `5003`; in-game data API: `2999`). If an app port is already in use, its server cannot start.

### Configuring match-history ranks

1. Sign in to the LoL client. Identities and ranks for end-of-game and client imports are filled in the background when available; DPM links require a complete Riot ID.
2. Use **Fill older matches · current rank** to complete older games, or recalculate an individual game. Ranks retrieved later are marked **current** and may differ from the rank at match time.
3. Optionally configure a key from the [Riot Developer Portal](https://developer.riotgames.com/) as a fallback. Development keys expire after 24 hours; personal and production keys require registration and compliance with Riot's terms.
4. Use **Clear key** to remove the fallback. Data remains unavailable if no source can provide it. The unsupported LCU may change.

The key is never returned to the browser or written to logs. When running from source, it is stored in the Git-ignored `riot_api_key.json` file in the project root. In the Windows executable, it is stored under `%LOCALAPPDATA%\LoLMonitor\riot_api_key.json`. Do not share this file.

### Run from source

For development or to run the project with Python:

1. Install Python **3.10 or newer**.
2. Obtain the source code (for example, by cloning the repository).
3. From the project root, install the dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Start all features:

   ```powershell
   python main.py
   ```

Available modes:

```powershell
python main.py hud      # HUD, masteries, and ChampSelectPull
python main.py mastery  # standalone LoLMastery
python main.py defis    # standalone LoL challenges
python main.py champselectpull  # standalone ChampSelectPull
python main.py skin     # League automatic selection only
python main.py tft      # TFT automatic selection only
```

With no argument, the default mode starts the HUD, masteries, League randomizer, and TFT randomizer and opens the global HUD in your default browser. **History**, **Masteries**, **Challenges**, and **ChampSelectPull** are available as HUD tabs. `mastery` / `python lol_mastery.py`, `defis`, and `champselectpull` / `python champselect_pull.py` launch standalone apps. The champion pool is stored in `champselect_pull_prefs.json` and shared by both interfaces. The global HUD runs at **http://127.0.0.1:5000**, LoLMastery at **http://127.0.0.1:5001**, standalone ChampSelectPull at **http://127.0.0.1:5002**, and standalone Challenges at **http://127.0.0.1:5003**. Developers can also run `lol_hud.py` as a standalone League HUD.

### Code map

| File | Purpose |
|---|---|
| `main.py` | Starts the HUD, masteries, and randomizers, or one individual mode. |
| `hud_monitor.py` | League/TFT HUD, automation switches, local web routes, and preferences. |
| `match_history_service.py`, `match_history_view.py` | LCU match collection, local SQLite storage, and history/statistics view. |
| `lol_mastery.py` | Standalone mastery browser application. |
| `defis.py` | Standalone League challenge browser and tracker. |
| `challenge_service.py` | LCU challenge data and local tracked-challenge preferences. |
| `champselect_pull.py` | ChampSelectPull HUD view and standalone application. |
| `champselect_pull_service.py` | Shared local ChampSelectPull preferences and favorites. |
| `mastery_service.py` | Fetches masteries from the Riot Client and loads the shared Data Dragon catalog. |
| `skin_randomizer.py` | League skin, spell, and icon selection through the LCU. |
| `tft_randomizer.py` | TFT cosmetic selection through the LCU. |
| `lol_random_skin.py`, `tft_random_skin.py` | Entry points for the LoLRandomSkin and TFTRandomSkin executables. |
| `prefs_manager.py` | League preference helpers. |
| `test_tft_endpoints.py` | Manual TFT endpoint diagnostic; requires an active Riot Client and writes a log. |

### Local data and privacy

- The app communicates with the Riot Client through its local API (LCU) on your PC. Some features apply selections to the client, including skins, spells, icons, or cosmetics; they are not read-only.
- The temporary password in Riot's `lockfile` authenticates local LCU requests. You do not need to copy it into LoLMonitor's configuration. Do not share it or logs that may contain client responses.
- Data Dragon provides public data and images. The project may need Internet access to retrieve them; Data Dragon requests do not require LCU credentials.
- In Windows releases, preferences and automation states are stored in `%LOCALAPPDATA%\LoLMonitor\skin_prefs.json` (LoL) and `%LOCALAPPDATA%\LoLMonitor\tft_prefs.json` (TFT); these user files are not included in the archives. The LoLMonitor, LoLMastery, and ChampSelectPull ZIPs include the initial ChampSelectPull pool (`champselect_pull_prefs.json`), imported into `%LOCALAPPDATA%\LoLMonitor` on first launch only when no local preferences exist. Existing files beside the executable or in its working directory are also imported without removing or overwriting them. Source mode continues to use the working directory. Automation defaults to ON for existing preference files.
- The Windows startup choice is stored for the current user and can be changed from the tray icon menu. Logs remain on the PC, have a size limit, and are available live from that icon.
- In Windows releases, the ChampSelectPull pool and positions are stored in `%LOCALAPPDATA%\LoLMonitor\champselect_pull_prefs.json`; source mode stores them in the working directory. The pool is shared by the HUD and standalone app, persists between connections and versions, and the initial pool is included in the LoLMonitor, LoLMastery, and ChampSelectPull archives.
- Tracked challenges are saved in `challenge_prefs.json` in source mode or `%LOCALAPPDATA%\LoLMonitor\challenge_prefs.json` in Windows releases. Mastery stars are available only for challenges whose LCU data includes champion IDs.
- Challenge names, groups, and icon paths use the public static CommunityDragon catalog; account progress remains local to the Riot client and is not sent to that service.
- Match history stores League matches in `%LOCALAPPDATA%\LoLMonitor\match_history.sqlite3`; match and player statistics stay on this device. Ranked segments are estimated at the first observation where the W/L total drops (official segment dates are not returned by the rank endpoints currently used from the LCU); existing counters are backfilled from available local end-game snapshots. Available fields vary by mode; LP and mastery changes remain unavailable when they cannot be confirmed. Delete this file to erase the history.
- When needed and a Riot key is configured, player identifiers are sent to Riot's official API to supplement data unavailable from the client. The key stays local in `riot_api_key.json` (Git-ignored when running from source) or `%LOCALAPPDATA%\LoLMonitor\riot_api_key.json` (Windows executable). Ranks retrieved after the match are marked current; new-match snapshots are saved after the game ends.
- LoLMastery stores up to 50 real mastery gains in `%LOCALAPPDATA%\LoLMonitor\mastery_gain_samples.json` to calibrate a median estimate after three gains. Estimates are marked provisional; they do not change level or tokens and are replaced if the client later provides a real value.
- Close the app if you no longer want it to query the local client.

### Troubleshooting

| Problem | Try this |
|---|---|
| The page will not open | Check that the LoLMonitor icon is present and view logs from its menu. Try `http://127.0.0.1:5000`; a port conflict can prevent the HUD from starting. |
| No match data | Start a League of Legends game. Live match data is unavailable in the lobby. |
| Masteries or library unavailable | Make sure the Riot Client is open, signed in, and using the expected account. |
| Masteries unchanged after a match | The app first uses the post-game mastery result or the actual before/after points delta. If no real value is available, it waits until three real gains have been recorded before showing a provisional estimate; level and tokens are never estimated. |
| Missing images or names | Check your Internet connection and try again later; these resources come from Data Dragon. |
| Automatic selection stopped working | A client update may have changed the LCU. Check the console output and release notes; do not share client responses that may contain personal information. |

### Development and releases

Windows releases are built by GitHub Actions from this repository. Versions are independent by product: check existing tags and choose the next versions explicitly. After pushing the commit to release and creating the tags on `main`, use the script below. It validates all tags before publishing and pushes each tag in a separate command; it does not select versions or create tags.

```powershell
git tag v1.0.8                         # LoLMonitor: HUD + masteries + League + TFT
git tag LoLMastery-v1.0.6              # standalone mastery app
git tag ChampSelectPull-v1.0.2         # standalone ChampSelectPull app
git tag LoLRandomSkin-v1.0.2           # League automatic selection
git tag TFTRandomSkin-v1.0.3           # TFT automatic selection
.\scripts\publish_releases.ps1 -Tags @(
  "v1.0.8",
  "LoLMastery-v1.0.6",
  "ChampSelectPull-v1.0.2",
  "LoLRandomSkin-v1.0.2",
  "TFTRandomSkin-v1.0.3"
)
```

Never push more than three tags at once: GitHub does not create a `push` event for tags when a single operation pushes more than three ([GitHub documentation](https://docs.github.com/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)). The script avoids this limit by pushing tags one at a time; `-WhatIf` validates prerequisites without pushing.

After each push, verify in **Actions → Windows releases** that a run started for the corresponding tag, succeeded, and published the expected ZIP archive. A remote tag does not mean the release is published. If the tag already exists but no run started, do not push or recreate it: use **Run workflow** with the exact tag in `release_tag`. This fallback requires an authorized GitHub session.

Archive names are `LoLMonitor-windows-x64.zip`, `LoLMastery-windows-x64.zip`, `ChampSelectPull-windows-x64.zip`, `LoLRandomSkin-windows-x64.zip`, and `TFTRandomSkin-windows-x64.zip`. Only LoLMonitor is marked as the latest release for the primary download link. Archives exclude user-specific LoL/TFT preferences; the LoLMonitor, LoLMastery, and ChampSelectPull archives include the initial ChampSelectPull pool, which is copied to local app data on first launch. To run the basic Python syntax checks:

```powershell
python -m py_compile main.py hud_monitor.py mastery_service.py challenge_service.py match_history_service.py match_history_view.py lol_mastery.py defis.py champselect_pull.py champselect_pull_service.py lol_random_skin.py skin_randomizer.py tft_randomizer.py tft_random_skin.py prefs_manager.py
```

### License

The project is distributed under the MIT License (see [`LICENSE`](LICENSE)).
