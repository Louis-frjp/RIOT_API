import os
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
from datetime import datetime, timezone
import class_riot
import time



# MongoDB data management class
class MongoDBGestion:
    # Test if we are connected to the BDD, and list all the collections
    @staticmethod
    def test_bdd():
        list_db = ("RIOT-API", "DDRAGON-API")
        load_dotenv()
        # Get the connection URI
        uri = os.getenv("MONGODB_URI")
        if not uri:
            raise ValueError("Variable MONGODB_URI is missing from .env")

        # Connect to Atlas
        with MongoClient(uri) as client:
            client.admin.command("ping")
            print("Successfully connected to MongoDB !\n")

            for db_name in list_db:
                db = client[db_name]
                print(f"\nDatabase : {db.name}\nCollections :")
                for name in db.list_collection_names():
                    print("\t-", name, db[name].estimated_document_count(), "documents")

    # Delete every DDragon collections and rebuild them
    @staticmethod
    def update_ddragon(langs = ("fr_FR", "en_GB")):
        load_dotenv()

        # Test DDragon's API, before deleting everything.
        for url in ("https://ddragon.leagueoflegends.com/api/versions.json",
            "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/perks.json"):
            try:
                response = requests.get(url, timeout=10)
                response.raise_for_status()
            except requests.RequestException:
                print(f"Down: {url}, nothing deleted")
                return

        # Redo every collections for each langs
        for lang in langs:
            print(f"\n--- {lang} ---")
            ddragon = DataDDragon(lang)
            ddragon.add_items()
            ddragon.add_runes()
            ddragon.add_champions()
            ddragon.add_summoner_spells()

        MongoDBGestion.test_bdd()   # show the collections and their document count

    # Add docs to MongoDB
    @staticmethod
    def save_docs(collection, docs, lang, label):
        new, updated = 0, 0
        
        for doc in docs:
            result = collection.replace_one({"_id": doc["_id"]}, doc, upsert=True)
            if result.upserted_id is not None:
                new += 1
            elif result.modified_count > 0:
                updated += 1

        words = {"fr_FR": ("créations", "modifications")}.get(lang, ("new", "updated"))
        print(f"{label} - {words[0]} : {new}, {words[1]} : {updated}")


# Data management class for Riot's League of Legends
class DataLeague:
    # init the shared arguments
    def __init__(self, region, server, pseudo, tag, headers_riot):
        self.region = region
        self.server = server
        self.pseudo = pseudo
        self.tag = tag
        self.headers_riot = headers_riot

        # Call Riot's API to obtain the puuid of the player
        call = f"https://{self.region}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{self.pseudo}/{self.tag}"
        response = self.call_api(call)
        response.raise_for_status()
        self.puuid = response.json()["puuid"]

    # Call Riot's API, then call the other functions to add the matches to the 3 tables
    def api_to_bdd(self, queue, nb_games):
        list_hist = f"https://{self.region}.api.riotgames.com/lol/match/v5/matches/by-puuid/{self.puuid}/ids?queue={queue}&start=0&count={nb_games}"
        response = self.call_api(list_hist)
        response.raise_for_status()
        match_ids = response.json()

        with MongoClient(os.getenv("MONGODB_URI")) as client:
            db = client["RIOT-API"]

            for i, match_id in enumerate(match_ids):
                # Duplicate : skip this match, without API call
                if db["matches_summary"].find_one({"_id": match_id}, {"_id": 1}):
                    print(f"Game {i+1} : {match_id} already in base, skipped")
                    continue

                # Two calls for one match : the match and its timeline
                match_url = f"https://{self.region}.api.riotgames.com/lol/match/v5/matches/{match_id}"
                response_match = self.call_api(match_url)
                response_timeline = self.call_api(f"{match_url}/timeline")
                if response_match.status_code != 200 or response_timeline.status_code != 200:
                    print(f"Game {i+1} : error match {response_match.status_code}, timeline {response_timeline.status_code}, ignored")
                    continue

                # Data shared between the functions
                info_match = response_match.json()["info"]
                info_timeline = response_timeline.json()["info"]
                # "frames" is a list (1 per minute), each frame has its own list of events : flatten all the events in one list
                events = [event for frame in info_timeline["frames"] for event in frame["events"]]

                # matches_summary must stay the last one : if it is in base, the 2 others are too
                self.add_matches(db, match_id, info_match)
                self.add_timelines(db, match_id, info_timeline, events)
                self.add_matches_summary(db, match_id, info_match, events)
                print(f"Game {i+1} : {match_id} added")

    # Add the general data of a match (1 document per match)
    def add_matches_summary(self, db, match_id, info, events):
        game_start = info.get("gameStartTimestamp")     # ms since 1970 (epoch)
        game_duration = info.get("gameDuration")        # seconds

        winning_team = None
        soul_team, soul_name = None, None
        hordes = {"100": 0, "200": 0}       # void grubs killed by each team
        dragons = {"100": [], "200": []}    # ex : {"100": ["FIRE_DRAGON", "AIR_DRAGON"], "200": ["WATER_DRAGON"]}
        heralds = {"100": 0, "200": 0}
        nashors = {"100": 0, "200": 0}

        for event in events:
            match event["type"]:
                case "GAME_END":
                    winning_team = event["winningTeam"]
                case "DRAGON_SOUL_GIVEN" if event["teamId"] != 0:   # 0 = element of the soul revealed, 100/200 = soul taken
                    soul_team = event["teamId"]
                    soul_name = event["name"]
                case "ELITE_MONSTER_KILL":
                    team = str(event["killerTeamId"])   # the keys must be strings, MongoDB refuses 100 as a key
                    if team not in hordes:              # not killed by a team
                        continue
                    if event["monsterType"] == "HORDE":
                        hordes[team] += 1
                    elif event["monsterType"] == "DRAGON":
                        dragons[team].append(event.get("monsterSubType"))
                    elif event["monsterType"] == "RIFTHERALD":
                        heralds[team] += 1
                    elif event["monsterType"] == "BARON_NASHOR":
                        nashors[team] += 1

        db["matches_summary"].insert_one({
            "_id": match_id,                    # = match_id in matches and timelines

            ### GAME ###
            "game_start": game_start,
            "game_start_dt": datetime.fromtimestamp(game_start / 1000, tz=timezone.utc),    # readable
            "game_duration": game_duration,
            "game_duration_text": f"{game_duration // 60}:{game_duration % 60:02d}",        # only to display, ex : 22:45
            "patch": ".".join(info.get("gameVersion").split(".")[:2]),
            "queue_id": info.get("queueId"),

            ### RESULT ###
            "winning_team": winning_team,       # 100 = blue, 200 = red
            "game_end_surrender": class_riot.pick(info["participants"][0], "gameEndedInSurrender"),     # same value for the 10 players
            "game_remake": class_riot.pick(info["participants"][0], "gameEndedInEarlySurrender"),       # Remake, do not include in the stats
            # "team_early_surrendered": class_riot.pick(participant, "teamEarlySurrendered"),           # Team who voted the remake ?  IF yes : TODEL
            # "team_IGNB_surrendered": class_riot.pick(participant, "teamIGNBSurrendered"),             # Team who voted the surrender caused by In-Game Negative Behavior, IF linked to remake : TODEL

            ### OBJECTIVES ###
            "soul_team": soul_team,             # None = no soul taken
            "soul_name": soul_name,
            "hordes": hordes,
            "dragons": dragons,
            "heralds": heralds,
            "nashors": nashors,
        })

    # Add the stats of the 10 players (1 document per player)
    def add_matches(self, db, match_id, info):
        docs = []

        for participant in info["participants"]:
            role = {
                "TOP": "top", "JUNGLE": "jgl", "MIDDLE": "mid",
                "BOTTOM": "adc", "UTILITY": "supp",
            }.get(participant["teamPosition"])

            docs.append({
                "match_id": match_id,

                ### PLAYER ###
                "puuid": class_riot.pick(participant, "puuid"),
                "player_name": class_riot.pick(participant, "riotIdGameName"),
                "player_tag": class_riot.pick(participant, "riotIdTagline"),
                "player_ranks": self.get_ranks(participant["puuid"]),
                "player_level": class_riot.pick(participant, "summonerLevel"),
                "player_icon": class_riot.pick(participant, "profileIcon"),
                "role_preferences": class_riot.pick(participant, "selectedRolePreferences"),

                ### CORE INFORMATION ###
                "champion_id": class_riot.pick(participant, "championId"),
                "champion": class_riot.pick(participant, "championName"),
                "champion_transform": class_riot.pick(participant, "championTransform"),    # used for kayn, kayle, etc...
                "champion_level": class_riot.pick(participant, "champLevel"),
                "role_assigned": class_riot.pick(participant, "positionAssignedByMatchmaking"), # role at the draft
                "role": role,
                "summoner_spell1": class_riot.pick(participant, "summoner1Id"),             # D
                "summoner_spell2": class_riot.pick(participant, "summoner2Id"),             # F
                "side": class_riot.pick(participant, "teamId"),                             # 100 = blue, 200 = red
                "kills": class_riot.pick(participant, "kills"),
                "assists": class_riot.pick(participant, "assists"),
                "deaths": class_riot.pick(participant, "deaths"),
                "takedown": class_riot.pick(participant, "takedowns"),                      # kills + assist
                "deaths_by_champion": class_riot.pick(participant, "deathsByEnemyChamps"),  # death - this = execution
                "minions_killed": class_riot.pick(participant, "totalMinionsKilled"),       # only minions
                "item0": class_riot.pick(participant, "item0"),
                "item1": class_riot.pick(participant, "item1"),
                "item2": class_riot.pick(participant, "item2"),
                "item3": class_riot.pick(participant, "item3"),
                "item4": class_riot.pick(participant, "item4"),
                "item5": class_riot.pick(participant, "item5"),
                "item6": class_riot.pick(participant, "item6"),
                "items_purchased": class_riot.pick(participant, "itemsPurchased"),          # total items
                "role_bound_item": class_riot.pick(participant, "roleBoundItem"),           # also tp bonus
                    # Rune
                "main_tree": participant["perks"]["styles"][0]["style"],                    # primary
                "main_rune": participant["perks"]["styles"][0]["selections"][0]["perk"],    # keystone
                "main_perk1": participant["perks"]["styles"][0]["selections"][1]["perk"],
                "main_perk2": participant["perks"]["styles"][0]["selections"][2]["perk"],
                "main_perk3": participant["perks"]["styles"][0]["selections"][3]["perk"],
                "sub_tree": participant["perks"]["styles"][1]["style"],                     # secondary
                "sub_perk1": participant["perks"]["styles"][1]["selections"][0]["perk"],
                "sub_perk2": participant["perks"]["styles"][1]["selections"][1]["perk"],
                "rune_stat1": participant["perks"]["statPerks"]["offense"],
                "rune_stat2": participant["perks"]["statPerks"]["flex"],
                "rune_stat3": participant["perks"]["statPerks"]["defense"],

                ### MAIN STATS ###
                    # Damage dealt
                "damage_dealt_total": class_riot.pick(participant, "totalDamageDealt"),
                "damage_dealt_physical": class_riot.pick(participant, "physicalDamageDealt"),
                "damage_dealt_magic": class_riot.pick(participant, "magicDamageDealt"),
                "damage_dealt_true": class_riot.pick(participant, "trueDamageDealt"),
                "largest_critical_strike": class_riot.pick(participant, "largestCriticalStrike"),
                    # Damage dealt to champion
                "damage_dealt_champion_total": class_riot.pick(participant, "totalDamageDealtToChampions"),
                "damage_dealt_champion_physical": class_riot.pick(participant, "physicalDamageDealtToChampions"),
                "damage_dealt_champion_magic": class_riot.pick(participant, "magicDamageDealtToChampions"),
                "damage_dealt_champion_true": class_riot.pick(participant, "trueDamageDealtToChampions"),
                "damage_per_minute": class_riot.pick(participant, "damagePerMinute"),
                "damage_team_percentage": class_riot.pick(participant, "teamDamagePercentage"),
                    # Damage received
                "damage_taken_total": class_riot.pick(participant, "totalDamageTaken"),
                "damage_taken_physical": class_riot.pick(participant, "physicalDamageTaken"),
                "damage_taken_magic": class_riot.pick(participant, "magicDamageTaken"),
                "damage_taken_true": class_riot.pick(participant, "trueDamageTaken"),
                "damage_taken_team_percentage": class_riot.pick(participant, "damageTakenOnTeamPercentage"),
                    # Heal & Shield
                "damage_self_mitigated": class_riot.pick(participant, "damageSelfMitigated"),
                "total_heal": class_riot.pick(participant, "totalHeal"),
                "total_heals_teammates": class_riot.pick(participant, "totalHealsOnTeammates"),
                "total_damage_shielded_teammates": class_riot.pick(participant, "totalDamageShieldedOnTeammates"),
                "effective_heal_shield": class_riot.pick(participant, "effectiveHealAndShielding"),
                    # Vision
                "vision_score": class_riot.pick(participant, "visionScore"),
                "wards_placed": class_riot.pick(participant, "wardsPlaced"),
                "stealth_wards_placed": class_riot.pick(participant, "stealthWardsPlaced"),
                "wards_killed": class_riot.pick(participant, "wardsKilled"),
                "ward_takedowns": class_riot.pick(participant, "wardTakedowns"), # assist on ward
                "detector_wards_placed": class_riot.pick(participant, "detectorWardsPlaced"),
                "vision_wards_bought_ingame": class_riot.pick(participant, "visionWardsBoughtInGame"), # useless ?? + pink ?
                "pink_placed": class_riot.pick(participant, "controlWardsPlaced"),
                "wards_guarded": class_riot.pick(participant, "wardsGuarded"),
                "vision_score_per_minute": class_riot.pick(participant, "visionScorePerMinute"),
                    # Other
                "jungle_cs_before_10_minutes": class_riot.pick(participant, "jungleCsBefore10Minutes"),
                "lane_minions_first_10_minutes": class_riot.pick(participant, "laneMinionsFirst10Minutes"),
                "gold_per_minute": class_riot.pick(participant, "goldPerMinute"),
                "kill_participation": class_riot.pick(participant, "killParticipation"),
                "time_CCing_others": class_riot.pick(participant, "timeCCingOthers"),
                "time_played": class_riot.pick(participant, "timePlayed"),
                "total_ally_jungle_minions_killed": class_riot.pick(participant, "totalAllyJungleMinionsKilled"),
                "total_enemy_jungle_minions_killed": class_riot.pick(participant, "totalEnemyJungleMinionsKilled"),
                "total_time_CC_dealt": class_riot.pick(participant, "totalTimeCCDealt"),
                "total_time_spent_dead": class_riot.pick(participant, "totalTimeSpentDead"),
                "total_units_healed": class_riot.pick(participant, "totalUnitsHealed"),

                ### SECONDARY STATS ###
                    # jungle
                "earliest_dragon_takedown": class_riot.pick(participant, "earliestDragonTakedown"),
                "dragon_takedowns": class_riot.pick(participant, "dragonTakedowns"),
                "dragon_kills": class_riot.pick(participant, "dragonKills"),
                "perfect_dragon_souls_taken": class_riot.pick(participant, "perfectDragonSoulsTaken"),
                "team_elder_dragon_kills": class_riot.pick(participant, "teamElderDragonKills"),
                "elder_dragon_kills_with_opposing_soul": class_riot.pick(participant, "elderDragonKillsWithOpposingSoul"),
                "elder_dragon_multi_kills": class_riot.pick(participant, "elderDragonMultikills"),
                "void_monster_kill": class_riot.pick(participant, "voidMonsterKill"),
                "team_rift_herald_kills": class_riot.pick(participant, "teamRiftHeraldKills"),
                "rift_herald_takedowns": class_riot.pick(participant, "riftHeraldTakedowns"),
                "earliest_baron": class_riot.pick(participant, "earliestBaron"),
                "team_baron_kills": class_riot.pick(participant, "teamBaronKills"),
                "solo_baron_kills": class_riot.pick(participant, "soloBaronKills"),
                "baron_takedowns": class_riot.pick(participant, "baronTakedowns"),
                "objectives_stolen": class_riot.pick(participant, "objectivesStolen"),
                "objectives_stolen_assists": class_riot.pick(participant, "objectivesStolenAssists"),
                "scuttle_crab_kills": class_riot.pick(participant, "scuttleCrabKills"),
                "buffs_stolen": class_riot.pick(participant, "buffsStolen"),
                "allied_jungle_monster_kills": class_riot.pick(participant, "alliedJungleMonsterKills"),
                "enemy_jungle_monster_kills": class_riot.pick(participant, "enemyJungleMonsterKills"),
                "epic_monster_kills_near_enemy_jungler": class_riot.pick(participant, "epicMonsterKillsNearEnemyJungler"),
                "epic_monster_kills_within_30_seconds_of_spawn": class_riot.pick(participant, "epicMonsterKillsWithin30SecondsOfSpawn"),
                "epic_monster_stolen_without_smite": class_riot.pick(participant, "epicMonsterStolenWithoutSmite"),
                "damage_dealt_to_epic_monsters": class_riot.pick(participant, "damageDealtToEpicMonsters"),
                "epic_monster_steals": class_riot.pick(participant, "epicMonsterSteals"),
                "neutral_minions_killed": class_riot.pick(participant, "neutralMinionsKilled"), # jungle
                    # Structures
                "first_tower_kill": class_riot.pick(participant, "firstTowerKill"),
                "first_tower_assist": class_riot.pick(participant, "firstTowerAssist"),
                "first_turret_killed": class_riot.pick(participant, "firstTurretKilled"),
                "first_turret_killed_time": class_riot.pick(participant, "firstTurretKilledTime"),
                "quick_first_turret": class_riot.pick(participant, "quickFirstTurret"),
                "turret_kills": class_riot.pick(participant, "turretKills"),
                "turret_takedowns": class_riot.pick(participant, "turretTakedowns"),
                "kturrets_destroyed_before_plates_fall": class_riot.pick(participant, "kTurretsDestroyedBeforePlatesFall"),
                "turret_plates_taken": class_riot.pick(participant, "turretPlatesTaken"),
                "solo_turrets_late_game": class_riot.pick(participant, "soloTurretsLategame", 0),
                "takedown_on_first_turret": class_riot.pick(participant, "takedownOnFirstTurret"),
                "turrets_lost": class_riot.pick(participant, "turretsLost"),
                "turrets_taken_with_rift_herald": class_riot.pick(participant, "turretsTakenWithRiftHerald"),
                "inhibitor_takedowns": class_riot.pick(participant, "inhibitorTakedowns"),
                "lost_an_inhibitor": class_riot.pick(participant, "lostAnInhibitor"),
                "inhibitors_lost": class_riot.pick(participant, "inhibitorsLost"),
                "nexus_takedowns": class_riot.pick(participant, "nexusTakedowns"),
                "outnumbered_nexus_kill": class_riot.pick(participant, "outnumberedNexusKill"),
                "damage_dealt_to_buildings": class_riot.pick(participant, "damageDealtToBuildings"),
                "damage_dealt_to_turrets": class_riot.pick(participant, "damageDealtToTurrets"),
                "damage_dealt_to_objectives": class_riot.pick(participant, "damageDealtToObjectives"), # Epic monster + structures
                    # Skills
                "ability_uses": class_riot.pick(participant, "abilityUses"), # Total
                "spell1_casts": class_riot.pick(participant, "spell1Casts"), # Q
                "spell2_casts": class_riot.pick(participant, "spell2Casts"), # W
                "spell3_casts": class_riot.pick(participant, "spell3Casts"), # E
                "spell4_casts": class_riot.pick(participant, "spell4Casts"), # R (ult)
                "summoner1_casts": class_riot.pick(participant, "summoner1Casts"), # D
                "summoner2_casts": class_riot.pick(participant, "summoner2Casts"), # F
                "land_skillshot_early_game": class_riot.pick(participant, "landSkillShotsEarlyGame"),
                "skillshot_hit": class_riot.pick(participant, "skillshotsHit"),
                "skillshot_dodged": class_riot.pick(participant, "skillshotsDodged"),
                "dodge_skillshots_small_window": class_riot.pick(participant, "dodgeSkillShotsSmallWindow"),
                "enemy_champion_immobilizations": class_riot.pick(participant, "enemyChampionImmobilizations"),
                "knock_enemy_into_team_and_kill": class_riot.pick(participant, "knockEnemyIntoTeamAndKill"),
                    # Kill & Help
                "first_blood": class_riot.pick(participant, "firstBloodKill"),
                "first_blood_assist": class_riot.pick(participant, "firstBloodAssist"),
                "killing_spree": class_riot.pick(participant, "killingSprees"),
                "largest_killing_spree": class_riot.pick(participant, "largestKillingSpree"), # chain kill : triple, quadra, penta
                "largest_multikill": class_riot.pick(participant, "largestMultiKill"), # kill without dying
                "solokills": class_riot.pick(participant, "soloKills"),
                "quick_solokills": class_riot.pick(participant, "quickSoloKills"),
                "multikills_1spell": class_riot.pick(participant, "multiKillOneSpell"),
                "multikills": class_riot.pick(participant, "multikills"),
                "multikills_after_flash": class_riot.pick(participant, "multikillsAfterAggressiveFlash"),
                "doublekills": class_riot.pick(participant, "doubleKills"),
                "triplekills": class_riot.pick(participant, "tripleKills"),
                "quadrakills": class_riot.pick(participant, "quadraKills"),
                "pentakills": class_riot.pick(participant, "pentaKills"),
                "outnumbered_kills": class_riot.pick(participant, "outnumberedKills"), # outnumbering or outnumbered ?
                "pick_kill_with_ally": class_riot.pick(participant, "pickKillWithAlly"), # takedown ?
                "kill_after_hidden_with_ally": class_riot.pick(participant, "killAfterHiddenWithAlly"), # takedown_after_hidden
                "immobilize_and_kill_with_ally": class_riot.pick(participant, "immobilizeAndKillWithAlly"), # takedown_after_immobilize
                "takedowns_after_gaining_level_advantage": class_riot.pick(participant, "takedownsAfterGainingLevelAdvantage"),
                "takedowns_before_jungle_minion_spawn": class_riot.pick(participant, "takedownsBeforeJungleMinionSpawn"), # 1m20 ?
                "takedowns_first_Xminutes": class_riot.pick(participant, "takedownsFirstXMinutes"), # X = 10 ?
                "takedowns_alcove": class_riot.pick(participant, "takedownsInAlcove"),
                "takedown_enemy_fountain": class_riot.pick(participant, "takedownsInEnemyFountain"),
                "save_ally_from_death": class_riot.pick(participant, "saveAllyFromDeath"),
                    # Miscellaneous
                "kills_near_enemy_turret": class_riot.pick(participant, "killsNearEnemyTurret"),
                "kills_other_lane_early_jungle_as_laner": class_riot.pick(participant, "killsOnOtherLanesEarlyJungleAsLaner"),
                "kills_under_own_turret": class_riot.pick(participant, "killsUnderOwnTurret"),
                "kills_with_help_from_epic_monster": class_riot.pick(participant, "killsWithHelpFromEpicMonster"),
                "more_enemy_jungle_than_opponent": class_riot.pick(participant, "moreEnemyJungleThanOpponent"), # proxy jgl ?
                "played_champ_select_position": class_riot.pick(participant, "playedChampSelectPosition"),
                "survived_single_digit": class_riot.pick(participant, "survivedSingleDigitHpCount"),
                "max_kill_deficit": class_riot.pick(participant, "maxKillDeficit"),
                "blastcone_opposite_opponent_count": class_riot.pick(participant, "blastConeOppositeOpponentCount"),
                "max_level_lead": class_riot.pick(participant, "maxLevelLeadLaneOpponent"),
                "outer_turret_executes_before10": class_riot.pick(participant, "outerTurretExecutesBefore10Minutes"),
                "survived_three_immobilizes_in_fight": class_riot.pick(participant, "survivedThreeImmobilizesInFight"),
                "took_large_damage_survived": class_riot.pick(participant, "tookLargeDamageSurvived"),
                "two_wards_one_sweeper_count": class_riot.pick(participant, "twoWardsOneSweeperCount"),
                "unseen_recalls": class_riot.pick(participant, "unseenRecalls"),
                "quick_cleanse": class_riot.pick(participant, "quickCleanse"),
                "jungler_takedown_near_epic_monster": class_riot.pick(participant, "junglerTakedownsNearDamagedEpicMonster"),
                    # Other
                "gold_earned": class_riot.pick(participant, "goldEarned"),
                "gold_spent": class_riot.pick(participant, "goldSpent"),
                "bounty_gold": class_riot.pick(participant, "bountyGold"),
                "max_cs_advantage": class_riot.pick(participant, "maxCsAdvantageOnLaneOpponent"),
                "consumables_purchased": class_riot.pick(participant, "consumablesPurchased"),
                "had_open_nexus": class_riot.pick(participant, "hadOpenNexus"),
                "laning_phase_gold_exp_advantage": class_riot.pick(participant, "laningPhaseGoldExpAdvantage"),
                "early_laning_phase_gold_exp_advantage": class_riot.pick(participant, "earlyLaningPhaseGoldExpAdvantage"),
                    # Bad behavior
                "was_afk": class_riot.pick(participant, "wasAfk"),
                "was_premade_with_IGNB_game_end_causer": class_riot.pick(participant, "wasPremadeWithIGNBGameEndCauser"),
                "was_premade_with_transgressor": class_riot.pick(participant, "wasPremadeWithSevereTransgressor"),
                "was_severe_transgressor": class_riot.pick(participant, "wasSevereTransgressor"),
                ### CONDITIONAL STATS ###
                "pickup_infernal_scale": class_riot.pick(participant, "InfernalScalepickup"),
                "initial_buff_count": class_riot.pick(participant, "initialBuffCount"),
                "initial_crab_count": class_riot.pick(participant, "initialCrabCount"),
                "time_support_quest": class_riot.pick(participant, "completeSupportQuestInTime"),
                "time_mejais_fullstack": class_riot.pick(participant, "mejaisFullStackInTime"),

                ### PINGS ###
                "all_in_pings": class_riot.pick(participant, "allInPings"),
                "basic_pings": class_riot.pick(participant, "basicPings"),
                "enemy_missing_pings": class_riot.pick(participant, "enemyMissingPings"),
                "enemy_vision_pings": class_riot.pick(participant, "enemyVisionPings"),
                "assist_me_pings": class_riot.pick(participant, "assistMePings"),
                "on_my_way_pings": class_riot.pick(participant, "onMyWayPings"),
                "retreat_pings": class_riot.pick(participant, "retreatPings"),
                "command_pings": class_riot.pick(participant, "commandPings"),
                "danger_pings": class_riot.pick(participant, "dangerPings"),
                "need_vision_pings": class_riot.pick(participant, "needVisionPings"),
                "vision_cleared_pings": class_riot.pick(participant, "visionClearedPings"),
                "get_back_pings": class_riot.pick(participant, "getBackPings"),
                "hold_pings": class_riot.pick(participant, "holdPings"),
                "push_pings": class_riot.pick(participant, "pushPings"),
            })

        # Insert the 10 players at once
        db["matches"].insert_many(docs)

    # Add the timeline of the 10 players (1 document per player)
    def add_timelines(self, db, match_id, info_timeline, events):
        ### GAME EVENTS (one time, before the loop, objectives are sorted by player at the end) ###
        plates, buildings, monsters, objective_bounties = [], [], [], []

        for event in events:
            match event["type"]:
                case "TURRET_PLATE_DESTROYED":
                    plates.append({
                        "timestamp": event["timestamp"],
                        "killer_id": event["killerId"], # 0 = not a player
                        "lane": event["laneType"],
                        "position": event["position"],
                    })
                case "BUILDING_KILL":
                    buildings.append({
                        "timestamp": event["timestamp"],
                        "killer_id": event["killerId"],
                        "assists": event.get("assistingParticipantIds", []),
                        "building_type": event["buildingType"],
                        "tower_type": event.get("towerType"), # None for an inhibitor
                        "lane": event["laneType"],
                        "position": event["position"],
                        "bounty": event.get("bounty"),
                    })
                case "ELITE_MONSTER_KILL":
                    monsters.append({
                        "timestamp": event["timestamp"],
                        "killer_team_id": event["killerTeamId"],    # team who TAKES the monster
                        "killer_id": event["killerId"],
                        "assists": event.get("assistingParticipantIds", []),
                        "monster_type": event["monsterType"],       # DRAGON, RIFTHERALD, BARON_NASHOR, HORDE (void grubs)
                        "bounty": event.get("bounty"),              # Si toujours 0, TODEL
                    })
                case "OBJECTIVE_BOUNTY_PRESTART":
                    objective_bounties.append({
                        "timestamp": event["timestamp"],
                        "team_id": event["teamId"],
                        "start": event["actualStartTime"],
                    })

        docs = []

        for participant in info_timeline["participants"]:
            p_id = participant["participantId"]     # 1 to 10

            items, skills, levels, wards_placed, wards_killed = [], [], [], [], []
            kills, assists, deaths, special_kills = [], [], [], []

            ### PLAYER EVENTS ###
            for event in events:
                match event["type"]:
                    case "ITEM_PURCHASED" | "ITEM_DESTROYED" | "ITEM_SOLD" if event["participantId"] == p_id:
                        items.append({
                            "timestamp": event["timestamp"],
                            "action": event["type"],
                            "item_id": event["itemId"],
                        })
                    case "ITEM_UNDO" if event["participantId"] == p_id:
                        items.append({
                            "timestamp": event["timestamp"],
                            "action": event["type"],
                            "before_id": event["beforeId"],         # item before the undo (0 = none), purchase cancelled
                            "after_id": event["afterId"],           # item after the undo (0 = none), sale cancelled
                            "gold_gain": event["goldGain"],
                        })
                    case "SKILL_LEVEL_UP" if event["participantId"] == p_id:
                        skills.append({
                            "timestamp": event["timestamp"],
                            "skill_slot": event["skillSlot"],       # 1 Q, 2 W, 3 E, 4 R (not the same as spell_slot !)
                            "level_up_type": event["levelUpType"],  # NORMAL or EVOLVE
                        })
                    case "LEVEL_UP" if event["participantId"] == p_id:
                        levels.append({
                            "timestamp": event["timestamp"],
                            "level": event["level"],
                        })
                    case "WARD_PLACED" if event["creatorId"] == p_id:
                        wards_placed.append({
                            "timestamp": event["timestamp"],
                            "ward_type": event["wardType"],
                        })
                    case "WARD_KILL" if event["killerId"] == p_id:
                        wards_killed.append({
                            "timestamp": event["timestamp"],
                            "ward_type": event["wardType"],
                        })
                    case "CHAMPION_SPECIAL_KILL" if event["killerId"] == p_id:
                        special_kills.append({
                            "timestamp": event["timestamp"],
                            "kill_type": event["killType"],                     # KILL_FIRST_BLOOD, KILL_MULTI, KILL_ACE
                            "multi_kill_length": event.get("multiKillLength"),  # only for KILL_MULTI
                            "position": event["position"],
                        })
                    case "CHAMPION_KILL":
                        assisting = event.get("assistingParticipantIds", [])    # key missing = solo kill
                        kill = {
                            "timestamp": event["timestamp"],
                            "killer_id": event["killerId"],         # 0 = execution
                            "victim_id": event["victimId"],
                            "assists": assisting,
                            "position": event["position"],
                            "bounty": event["bounty"],
                            "shutdown_bounty": event["shutdownBounty"],
                            "kill_streak_length": event["killStreakLength"],
                        }
                        if event["killerId"] == p_id:
                            kills.append(kill)
                        elif p_id in assisting:
                            assists.append(kill)
                        elif event["victimId"] == p_id:
                            # Damage details only for the victim : each kill is saved in full only once per game
                            deaths.append({
                                **kill,
                                "damage_dealt": self.damage_details(event, "victimDamageDealt"),
                                "damage_received": self.damage_details(event, "victimDamageReceived"),
                                "teamfight_damage_dealt": self.damage_details(event, "victimTeamfightDamageDealt"),
                                "teamfight_damage_received": self.damage_details(event, "victimTeamfightDamageReceived"),
                            })

            ### STATS PER MINUTE ###
            frames = []
            for frame in info_timeline["frames"]:
                stats = frame["participantFrames"][str(p_id)]       # the keys are strings : "1" to "10"
                damage = stats["damageStats"]

                frames.append({
                    "timestamp": frame["timestamp"],
                    "level": stats["level"],
                    "xp": stats["xp"],
                    "current_gold": stats["currentGold"],
                    "total_gold": stats["totalGold"],
                    "minions_killed": stats["minionsKilled"],
                    "jungle_minions_killed": stats["jungleMinionsKilled"],
                    "time_enemy_controlled": stats["timeEnemySpentControlled"],
                    "position": stats["position"],
                        # Damage dealt to champion
                    "damage_dealt_champion_total": damage["totalDamageDoneToChampions"],
                    "damage_dealt_champion_physical": damage["physicalDamageDoneToChampions"],
                    "damage_dealt_champion_magic": damage["magicDamageDoneToChampions"],
                    "damage_dealt_champion_true": damage["trueDamageDoneToChampions"],
                        # Damage dealt
                    "damage_dealt_total": damage["totalDamageDone"],
                    "damage_dealt_physical": damage["physicalDamageDone"],
                    "damage_dealt_magic": damage["magicDamageDone"],
                    "damage_dealt_true": damage["trueDamageDone"],
                        # Damage received
                    "damage_taken_total": damage["totalDamageTaken"],
                    "damage_taken_physical": damage["physicalDamageTaken"],
                    "damage_taken_magic": damage["magicDamageTaken"],
                    "damage_taken_true": damage["trueDamageTaken"],
                })

            docs.append({
                ### GAME ###
                "match_id": match_id,   # match_id + puuid = link with the collection matches

                ### PLAYER ###
                "puuid": participant["puuid"],
                "participant_id": p_id,

                ### PLAYER EVENTS ###
                "items": items,
                "skills": skills,
                "levels": levels,
                "wards_placed": wards_placed,
                "wards_killed": wards_killed,
                "kills": kills,
                "assists": assists,
                "deaths": deaths,
                "special_kills": special_kills,

                ### STATS PER MINUTE ###
                "frames": frames,

                ### OBJECTIVES (only the ones of this player) ###
                "plates": [plate for plate in plates if plate["killer_id"] == p_id],            # no assist in the API
                "buildings": [building for building in buildings if building["killer_id"] == p_id or p_id in building["assists"]],
                "monsters": [monster for monster in monsters if monster["killer_id"] == p_id],  # only the killer

                ### GAME EVENTS (same for the 10 players) ###
                "objective_bounties": objective_bounties,
            })

        # Insert the 10 players at once
        db["timelines"].insert_many(docs)

    # One line per source of damage (used 4 times in a death)
    @staticmethod
    def damage_details(event, key):
        return [{
            "participant_id": damage["participantId"],  # received : who hit the victim (0 = minion, tower, monster), dealt : who was hit
            "name": damage["name"],                     # not reliable for champions, use participant_id
            "type": damage["type"],                     # OTHER = champion, MINION, MONSTER, TOWER
            "spell_name": damage["spellName"],          # often empty
            "spell_slot": damage["spellSlot"],          # 0 Q, 1 W, 2 E, 3 R, -1 no slot, 63 passive, 64+ mostly auto-attacks
            "basic": damage["basic"],                   # True = auto-attack
            "physical": damage["physicalDamage"],
            "magic": damage["magicDamage"],
            "true": damage["trueDamage"],
        } for damage in event.get(key, [])]             # key missing = no damage = []

    # Get all the ranks for a player
    def get_ranks(self, puuid):
        info_player = f"https://{self.server}.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}"
        response = self.call_api(info_player)
        response.raise_for_status()
        
        ranks = {}

        for queue_type in response.json():
            ranks[queue_type["queueType"]] = {
                "tier": queue_type["tier"],                   # GOLD, CHALLENGER...
                "division": queue_type["rank"],               # I, II, III, IV
                "league_points": queue_type["leaguePoints"],  # LP
            }

        return ranks or None

    # Call Riot's API, wait and retry if the rate limit is reached
    def call_api(self, url):
        while True:
            response = requests.get(url, headers=self.headers_riot)

            if response.status_code in (401, 403):
                raise ValueError("API key invalid or expired, change it in .env")
            elif response.status_code == 429:
                wait = int(response.headers.get("Retry-After", 10))
                print(f"Rate limit reached, waiting {wait}s")
                time.sleep(wait)
                continue # restart the loop = same call again

            return response


# Data management class for DDragon
class DataDDragon:
    # init the shared arguments
    def __init__(self, lang):
        self.lang = lang
        self.version = requests.get("https://ddragon.leagueoflegends.com/api/versions.json").json()[0]
        # Keep every version of the same language, ex : chinese and traditional chinese
        self.suffix = lang.lower()

    # Add/update items
    def add_items(self):
        items_URL = f"https://ddragon.leagueoflegends.com/cdn/{self.version}/data/{self.lang}/item.json"
        items = requests.get(items_URL).json()["data"]

        with MongoClient(os.getenv("MONGODB_URI")) as client:
            collection = client["DDRAGON-API"][f"items_{self.suffix}"]
            labels = {
                "en_GB": "Items",
                "fr_FR": "Objets",
            }
            label = labels.get(self.lang, "Items")

            docs = []

            for item_id, item in items.items():
                if item["gold"]["sell"] > 0 or item["gold"]["purchasable"]:
                    docs.append({
                        "_id": int(item_id),
                        "type": "item",
                        "name": item["name"],
                        "description": class_riot.clean_description(item["description"]),
                        "plaintext": item["plaintext"],
                        "icon": item["image"]["full"],
                        "price": item["gold"]["total"],
                        "sell": item["gold"]["sell"],
                        #"tags": item["tags"],
                        #"stats": item["stats"],
                        "version": self.version,
                    })

            # Update existing items or create new one
            MongoDBGestion.save_docs(collection, docs, self.lang, label)

    # Add/update runes
    def add_runes(self):
        lang_perk = "default"
        if self.lang != "en_US":
            lang_perk = self.suffix

        rune_URL = f"https://ddragon.leagueoflegends.com/cdn/{self.version}/data/{self.lang}/runesReforged.json"
        rune_trees = requests.get(rune_URL).json()

        perk_URL = f"https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/{lang_perk}/v1/perks.json"
        perks = requests.get(perk_URL).json()

        with MongoClient(os.getenv("MONGODB_URI")) as client:
            collection = client["DDRAGON-API"][f"runes_{self.suffix}"]
            docs = []

            for tree in rune_trees:
                docs.append({
                    "_id": tree["id"],
                    "type": "tree",
                    "name": tree["name"],
                    "icon": tree["icon"],
                    "version": self.version,
                })
                for slot in tree["slots"]:
                    for rune in slot["runes"]:
                        docs.append({
                            "_id": rune["id"],
                            "type": "rune",
                            "name": rune["name"],
                            "icon": rune["icon"],
                            "short_description": class_riot.clean_description(rune["shortDesc"]),
                            "long_description": class_riot.clean_description(rune["longDesc"]),
                            "tree_id": tree["id"],
                            "version": self.version,
                        })

            for perk in perks:
                if 5000 <= perk["id"] < 6000:
                    docs.append({
                        "_id": perk["id"],
                        "type": "perk",
                        "name": perk["name"],
                        "icon": perk["iconPath"].replace("/lol-game-data/assets/v1/", ""),
                        "description": class_riot.clean_description(perk["shortDesc"]),
                        "version": self.version,
                    })

            # Update existing runes or create new one
            MongoDBGestion.save_docs(collection, docs, self.lang, "Runes")

    # Add/update champions
    def add_champions(self):
        champions_URL = f"https://ddragon.leagueoflegends.com/cdn/{self.version}/data/{self.lang}/championFull.json"
        champions = requests.get(champions_URL).json()["data"]

        with MongoClient(os.getenv("MONGODB_URI")) as client:
            collection = client["DDRAGON-API"][f"champions_{self.suffix}"]
            docs = []

            for champion in champions.values():
                spells = []
                for key, spell in zip(["Q", "W", "E", "R"], champion["spells"]):
                    spells.append({
                        "key": key,
                        "name": spell["name"],
                        "icon": spell["image"]["full"],
                    })

                docs.append({
                    "_id": int(champion["key"]),
                    "type": "champion",
                    "riot_name": champion["id"],
                    "name": champion["name"],
                    "icon": champion["image"]["full"],
                    "tags": champion["tags"],           # gameplay style (fighter, mage, tank...)
                    "stats": champion["info"],
                    "passive": {
                        "key": "passive",
                        "name": champion["passive"]["name"],
                        "icon": champion["passive"]["image"]["full"],
                        },
                    "spells": spells,
                    "version": self.version,
                })

            # Update existing champions or create new one
            MongoDBGestion.save_docs(collection, docs, self.lang, "Champions")

    # Add/update summoner spells
    def add_summoner_spells(self):
        summoner_URL = f"https://ddragon.leagueoflegends.com/cdn/{self.version}/data/{self.lang}/summoner.json"
        summoners = requests.get(summoner_URL).json()["data"]

        with MongoClient(os.getenv("MONGODB_URI")) as client:
            collection = client["DDRAGON-API"][f"summoner_spells_{self.suffix}"]
            labels = {
                "en_GB": "Summoner spells",
                "fr_FR": "Sorts d'invocateur",
            }
            label = labels.get(self.lang, "Summoner spells")

            docs = []

            for summoner in summoners.values():
                docs.append({
                    "_id": int(summoner["key"]),
                    "type": "summoner",
                    "name": summoner["name"],
                    "description": summoner["description"],
                    "cooldown": summoner["cooldown"][0],          # Summoner's Rift value
                    "icon": summoner["image"]["full"],
                    "ranked": "CLASSIC" in summoner["modes"],
                    "aram": "ARAM" in summoner["modes"],
                    "version": self.version,
                })

            # Update existing summoners or create new one
            MongoDBGestion.save_docs(collection, docs, self.lang, label)

