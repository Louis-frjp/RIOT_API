# 2026-12-24
### Journal dev 
- **Fait**
    - Set-up du site web avec streamlit.
    - affichage de 5 games avec 3 onglet : overview, stat, item/rune.
    - un peu de design dans la limit du sans CSS.
- **Blocages**
    - Time_line des items et rank des joueurs (manque de bdd, a rajouter)
- **Prochaine étape**
    - Ajouter les 2 BDD.
- **Fichiers touchés**
     - Fichier : web/app.py, web/data.py, web/pages/champions.py, web/pages/history.py
- **Décisions prises**
    - Mettre le code en anglais (en cours).

### Journal Claude
- **Fait**
    - Streamlit 1.69 installé ; structure `web/app.py` (accueil) + `web/pages/` (history, champions), menu automatique.
    - `web/data.py` (lecture seule, `MONGODB_URI_READONLY`, écriture refusée vérifiée) : connexion en cache, matchs et icônes en cache, projection limitée aux champs affichés, collections `_en_gb`.
    - page History : 5 derniers matchs, résumé toujours visible (champion, sorts, keystone, K/D/A, CS) + détails en 3 onglets.
    - Overview : 2 tableaux (équipe du joueur au-dessus) avec ligne de résumé par équipe ; Player stats et Runes & items : 1 tableau de 10 joueurs, lignes colorées par équipe dans Player stats.
    - URL DDragon construites depuis `icon` + `version` (runes sans version) ; heure convertie UTC → Europe/Paris ; `None` affiché `-`.
- **Blocages**
    - limites de Streamlit sans CSS : 2 images impossibles dans une même case (sorts en Spell 1 / Spell 2), centrage des titres de colonnes non garanti.
- **Prochaine étape**
    - données manquantes : rang des joueurs (colonne `Rank` en attente) et timeline (ordre de build et de sorts) ; runes de stats et arbre principal (TODO dans history.py).
- **Fichiers/BDD touchés**
    - requirements.txt, web/app.py, web/data.py, web/pages/history.py, web/pages/champions.py ; aucune écriture en BDD.
- **Décisions prises**
    - les pages n'appellent jamais MongoDB (tout passe par `web/data.py`) ; tableaux en `st.dataframe` + `ImageColumn` ; lancement avec `--server.address localhost` (local uniquement).


# 2026-12-23
### Journal dev 
- **Fait**
    - Finaliser les base de données rune et items, champions.
    - Insertion des données summoner spell.
    - Creation d'une class MongoDBGestion tout ce qui touche a mongoDB seul comme : test_bdd, save_docs, redo_ddragon.
    - Creation de la fonction redo_ddragon qui sert a delete puis refaire les base de donnée ddragon en fonction des langues choisis, defaut : toutes les langues.
    - Refonte du menu pour ne prendre ne compte que les DDragon.
- **Blocages**
    - Cooldown des sorts basé sur le mode classic, a voir plus tard pour les differents mode.
- **Prochaine étape**
    - Set-up le website.
    - Afficher des stats/champions/items/runes.
- **Fichiers touchés**
     - Fichier : data_gestion.py, class_data.py.
     - BDD : creation de : summoner_spells_lang_lang, puis recreation de toutes les bases, sauf matches.
- **Décisions prises**
    - Creation d'une fonction save_docs pour facilité la class DDragon.

### Journal Claude
- **Fait**
    - relecture de `add_champions`, `add_summoner_spells`, `MongoDBGestion` et du menu (code du dev) ; menu : langue par défaut `en_GB`.
    - aide sur les sorts d'invocateur : 34 sorts, ID = `key`, champs `ranked`/`aram` d'après `modes`.
- **Blocages**
    - valeurs chiffrées des tooltips de sorts et cooldowns ARAM absentes de DDragon et CommunityDragon : remplacées par `description`.
- **Prochaine étape**
    - web : page simple, fonction de lecture des données, affichage d'une game.
- **Fichiers/BDD touchés**
    - aucun fichier commitable modifié par Claude ; aucune écriture en BDD par Claude.
- **Décisions prises**
    - `save_docs` commun dans `MongoDBGestion` ; reset limité aux collections DDragon (liste explicite) ; `@staticmethod` si la méthode n'utilise pas `self` ; collection `summoner_spells_{suffix}`.


# 2026-12-22
### Journal dev 
- **Fait**
    - Finaliser les base de données rune et items
    - Rajout d'option pour avoir les runes/items dans differentes langues.
    - Clean le code et amélioration du "menu" de data_gestion.py.
    - Renomage de toutes les definitions en snake_case().
    - Changer le information.ipynb en information.md.
    - insertion des données champions.
- **Blocages**
    - None
- **Prochaine étape**
    - clean l'insertion des champions.
    - faire les données summoner's spell
    - Set-up le website.
    - Afficher des items/runes.
- **Fichiers touchés**
     - Fichier : data_gestion.py, class_data.py, class_riot.py, information.ipynb, information.md
     - BDD : creation de : items_fr_fr, items_en_gb, runes_fr_fr, runes_en_gb, champions_fr_fr.
- **Décisions prises**
    - Nomenclature les BDD en nom_langue_langue, afin de prendr ene compte les differentes version d'une même langue dans le monde, ex: chinois et chinois traditionel.

### Journal Claude
- **Fait**
    - relecture de `DataDDragon` (code du dev) : `__init__` (langue, version, suffixe), collections nommées selon la langue, appels via un objet.
    - runes de stats (IDs 5xxx, absentes de DDragon) : source trouvée sur CommunityDragon, icônes testées avec l'URL DDragon.
    - après-midi : relecture de la cellule champions (championFull.json, code du dev) : 173 champions insérés, sorts et passif dans le document du champion.
- **Blocages**
    - fautes de frappe dans `__init__` et appels sur la classe au lieu de l'objet — corrigés par le dev avant lancement.
- **Prochaine étape**
    - champions dans `DataDDragon` (collection `champion_fr` de test → `champions_{suffix}`) ; sorts d'invocateur (`summoner.json`, ID = `key`) ; commit ; web.
- **Fichiers/BDD touchés**
    - test.ipynb (cellule de suppression de collection écrite par Claude) ; aucune écriture en BDD par Claude.
- **Décisions prises**
    - champs communs `name`/`icon`/`type` (`item`, `tree`, `rune`, `perk`) ; fonctions en snake_case, classes en PascalCase ; notebooks : code montré dans le chat avant modification.


# 2026-12-21
### Journal dev 
- **Fait**
    - Initier repo git + verification du bon fonctionnement (dev et Claude).
    - Deplacer le code pour insérer les données.
    - creation du fichier data_gestion.py anciennement data_update.ipynb.
    - mise en place d'un système pour choisir quel script lancer via data_gestion.py (a amelioré, pas urgent)
    - Fin de la fonction qui ajoute les items en bdd.
    - Ajout de 2 fonctions dans class_riot.py.
- **Blocages**
    - None
- **Prochaine étape**
    - Deplacer la fonction d'item pour en faire une classe.
    - Faire la fonction Rune en ce basant sur celle des items.
    - Determiner une systeme d'urgence pour les modifications.
- **Fichiers touchés**
     - Fichier : class_data.py, data_gestion.py, .gitignore, information.ipynb, class_riot.py
     - Base de données : RIOT-API.matches, RIOT-API.item_en, RIOT-API.item_fr
- **Décisions prises**
    - Renommé les fonctions add/update Riot par League.

### Journal Claude
- **Fait**
    - matin : dépôt GitHub `RIOT_API` en place (3 commits poussés) ; relecture de `DataLeague.add` (code du dev) : clé API dans les headers, statut des réponses vérifié.
    - après-midi : aide sur l'insertion des items DDragon dans test.ipynb (code du dev) ; 799 items sur 863 gardés, nombre recalculé et conforme au patch 16.24.1.
- **Blocages**
    - dossier renommé `Riot` → `RIOT_API` : mémoire Claude recopiée, `.venv` recréé avec `uv` — résolu.
- **Prochaine étape**
    - commiter les fichiers modifiés ; déplacer les items dans une classe `DataDDragon` (choix 2 de data_gestion.py), puis runes ; classe `Test` : remplacer `Games` par `matches`.
- **Fichiers/BDD touchés**
    - class_data.py (1 commentaire ajouté par Claude) ; aucune écriture en BDD par Claude.
- **Décisions prises**
    - items : `_id` = ID Riot, gardés si vendables ou achetables (exclut les objets de tourelle), icône = nom du fichier + version, pas de champ `stats` ; une classe par source ; pas de `Co-Authored-By`.


# 2026-12-14
### Journal dev 
- **Fait**
    - Integration des données des matches dans mongoDB. 
    - Comprehension de la facon de travailler avec Claude.
- **Blocages**
    - probleme avec la categorie "challenge" mal mise au debut (résolut).
- **Prochaine étape**
    - rendre le code propre et le deplacer dans le .py. 
    - Intégration de DDragon afin  d'avoir des runes et item qui parle aux joueurs.
- **Fichiers touchés**
     - test.ipynb, base de données RIOT-API.matches.
- **Décisions prises**
    - rester sur les IDs des rune/item/champion en données brut, pas de valeur = None, 0 = la valeur 0 (pas un manqe de donné).

### Journal Claude
- **Fait**
    - cellule d'insertion MongoDB fiabilisée (`Pick` sans KeyError, `with MongoClient`, champs ajoutés/supprimés).
    - méthode de travail définie : validation manuelle de chaque modification de Claude dans VS Code.
- **Blocages**
    - modifs de notebook visibles seulement après application ; clé API expirée (KeyError) — résolu.
- **Prochaine étape**
    - configurer git, puis déplacer l'insertion dans un .py et pusher.
    - vérifier la réponse de l'historique (status) et retirer la clé API des URL.
- **Fichiers/BDD touchés**
    - test.ipynb ; RIOT-API.matches (données de test, nettoyées).
- **Décisions prises**
    - données triées (pas de JSON brut) ; `win` en booléen ; `nexus_lost` supprimé ; `print` → `logging` plus tard.
