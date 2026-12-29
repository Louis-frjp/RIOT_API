# Contexte du projet RIOT API
- Analyse de joueurs League of Legends (API Riot, MongoDB Atlas, pandas, puis ML et interface web Streamlit). 
- Je suis spécialisé dans la data, pas le developpement web.
- Français ou anglais.


# Décisions techniques
- None = pas de donnée
- 0 = vraie valeur
- Un document par joueur et par match
- IDs bruts


# Système de priorité pour les imprevues, nouvelles idées ou modification de code.
Quand une tâche ou une idée apparaît pendant le travail, propose-moi son niveau avant de l'écrire.  
- Niveau 1: À faire aujourd'hui, "Objectif du jour" dans SUIVI.md
- Niveau 2: À faire cette semaine, "Objectifs de la semaine" dans SUIVI.md
- Niveau 3: Pas urgent, section "TODO" dans NOTES.md
- Niveau 4: Une idée, section "Idée d'amelioration" dans NOTES.md  


# Partie web
- Streamlit, local uniquement, pas de vrai site pour l'instant.
- Les pages n'appellent jamais MongoDB : elles passent par web/data.py (lecture seule).
- Aucun secret dans le code : tout vient de .env.
- Solution la plus simple d'abord. Pas de nouvelle bibliothèque sans me demander.
- Ne touche qu'aux fichiers nécessaires à la tâche, pas de refactoring non demandé.
- Affiche toujours le nombre de parties à côté d'un pourcentage.


# Fichier SUIVI.md
- Le fichier SUIVI.md à la racine sert de communication entre moi (le dev), toi (Claude Code) et un autre Claude dans un chat séparé, qui joue le rôle de "chef" pour la régularité. 
- Ce chat ne voit PAS le projet et n'a pas de mémoire : il ne connaît que ce que je lui colle depuis SUIVI.md.
- Donc, SUIVI.md doit se suffire à lui-même. 
- Quelqu'un qui le lit doit comprendre l'avancé du projet.

## Ton rôle
- Au début d'une session, lis SUIVI.md pour reprendre le contexte.
- À la fin d'une session (ou quand je dis "on finit"), ajoute une entrée datée en haut du journal sous la mienne (a la même date), au format ci-dessous.
- Sois factuel.
- Ne réécris jamais mes notes. Ajoute seulement, dans ta propre categorie, celle écrit Journal Claude (même si il y a une contradiction), en prenant pour exemple ci-dessous.
- Le journal de Claude en puces courtes, et un maximum de 6 ou 7 lignes par entrée.
- Ne parle pas des fichiers non commitable (ceux dans le .gitignore).
- Ne parle pas de commit, sauf si, je n'ai pas fais le commit de la semaine passé.

## Format d'une entrée
# AAAA-MM-JJ
### journal Dev
- My entries, do not touch.

### journal Claude
- **Fait**
    - (ce qui a été fait)
- **Blocages**
    - (Si il y a eu un blocage ou un ralentissement, ou "aucun")
- **Prochaine étape**
    - (Ce qui doit être fait la proochaine fois et/ou n'a pas été fini aujourd'hui)
- **Fichiers/BDD touchés**
    - (fichier et BDD impacté, sauf SUIVI.md)
- **Décisions prises**
    - (choix techniques à ne pas redébattre ou "aucun")
