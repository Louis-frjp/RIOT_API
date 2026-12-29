import os
from dotenv import load_dotenv
from player_analysis.class_data import DataLeague, DataDDragon, MongoDBGestion



### Variables
load_dotenv(override=True)
api_key = os.getenv("RIOT_API_KEY") # change every 24H, see : information.md
if not api_key:
    raise ValueError("The variable RIOT_API_KEY is missing from file .env")

HEADERS_RIOT = {"X-Riot-Token": api_key}
region = "europe"
server = "euw1"
pseudo = "Wavi"
tag = "3105"
r_queue = "420" # RANKED: 420, ARAM: 450, FLEX: 440, NORMAL: 400
nb_games = 10 # nombre de game à récupérer


if __name__ == "__main__":
    print("debut data_gestion.py")

#    MongoDBGestion.update_ddragon()
    data = DataLeague(region, server, pseudo, tag, HEADERS_RIOT)
    data.api_to_bdd(r_queue, nb_games)

    print("fin data_gestion.py")