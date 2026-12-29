# <span style="color: #ff3213">**Commande du projet**</span>
- Git : 
    - git add .
    - git commit -m "message"
    - git push  
  
<br>

- Site web :
    - streamlit run .\web\app.py --server.address localhost  


<br>

# <span style="color: #ff3213">**Lien utile**</span>
Lire les json : *https://jsonviewer.stack.hu/*  
Generation de clef : *https://developer.riotgames.com/* > compte > dashboard  
Documentation de l'API : *https://developer.riotgames.com/apis*  
Documentation DDragon : *https://developer.riotgames.com/docs/lol*  
Runes via DDragon : *https://ddragon.leagueoflegends.com/cdn/16.20.1/data/en_GB/runesReforged.json*  


<br>

# <span style="color: #ff3213">**Etape du projet et avancement**</span>  
+ DONE
    - Architecture projet
    - Set-up projet
    - Data mongoDB *riot*
    - Make repo git
    - Test website
+ TODO
    - Data op.gg, league-of-graph, other
    - Data mongoDB *site-tier*
    - Sorting data
    - Create false data to see where i can go and what do i need
    - Think about how can i get the data i need
    - Sorting data to show
    - Web interface
    - Making my own data
    - Using ML for stats
    - Going further with ML


<br>

# <span style="color: #ff3213">**Architecture**</span>  
+ Riot_API
    + \_\_pycache\_\_               *#(gitignore)*
    + .claude                       *#dossier contenant les interdicitons d'accés pour Claude* (gitignore)
    + .venv                         *#dossier d'environnement (gitignore)*
    + .vscode                       *#(gitignore)*

    + player_analysis               *#dossier du machine learning*
        - \_\_init\_\_.py
        - analyse_player.py         *#analyser le comportement (base pour advice.py)*
        - advice.py                 *#conseil pour approcher une game, la finalité du projet*
        - class_data.py             *#gestion des données, utilisé par : database ＆ player_analysis*
    
    + web                           
        - fichier web               *#site web (voir plus tard)*
        - class_web                 *#classes pour le web (a voir plus tard)*

    - .env                          *#(gitignore)*
    - .env.example                  *#fake data de .env pour example*
    - .gitignore                    *#non commitable files*
    - analyse_game.py               *#anaylse des parties*
    - class_riot.py                 *#class utilisé par le main et analyse_game.py*
    - CLAUDE.md                     *#les restrctions/instructions pour claude (gitignore temp)*
    - data_gestion.py               *#add, update, delete the data in mongoDB*
    - information.ipynb             *#memo pour moi (futur README)*
    - main.py                       *#今も知らん*
    - README.md                     *#info sur le projet*
    - requirements.txt              *#verisons pour gitclone (pip freeze > requirements.txt)*
    - SUIVI.md                      *#avancement et objectif du projet (gitignore temp)*
    - test.ipynb                    *#fichier bac a sable (gitignore)*


<br>


# <span style="color: #ff3213">**CODE**</span>  

### <span style="color: rgb(11, 122, 39)">**Nomenclature**</span>  
- Classes Python en PascalCase : RiotAPI, MatchPlayer.  
- Variables et fonctions en snake_case : get_match(), match_data.  
- Constantes en MAJUSCULES : API_KEY, BASE_URL. 


<br>

# <span style="color: #ff3213">**DATA BASE**</span>  
\$options: "i" ignore la casse, donc “Bathes”, “bathes” et “BATHES” correspondent.  
^ et \$ forcent une correspondance exacte.  
Sans eux, tu trouverais aussi “Bathessss” ou “xbathesx”. Pour une recherche partielle, mets simplement "bathes".


import re

pseudo = "bathes"  
doc = collection.find_one({"player": {"\$regex": f"\^{re.escape(pseudo)}\$", "\$options": "i"}})  


### <span style="color: rgb(11, 122, 39)">**Nomenclature**</span> 
- Collection au pluriel et en snake_case: matches, match_players, game_mode.  
- Champs en snake_case : game_duration, puuid, game_version. 
- Exemple nom de BDD : nom_langue_langue, afin de prendre en compte les differentes version d'une même langue dans le monde, ex: chinois et chinois traditionel.




### <span style="color: #ff3213">**Searching runes/items based on ID**</span>
Via DDragon : *https://developer.riotgames.com/docs/lol*   
RIOT API don't have any informations on runes nor items, only the ID.