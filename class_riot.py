import re


# Find downloadable game link with the gameID
def find_link(match_id, lien):
    cible = f"{match_id}.rofl"
    if cible in lien:
        return lien
    return "Lien expiré"


def pick(p, key, default=None):
    #Cherche `key` à la racine du participant, puis dans challenges.
    #Renvoie `default` si la clé est absente (ou si challenges n'existe pas).
    try:
        if key in p:
            return p[key]
        return p["challenges"][key]
    except (KeyError, TypeError):
        return default


def clean_description(text):
    text = re.sub(r"<br\s*/?>|<li>", "\n", text)   # <br> et <li> -> retour à la ligne
    text = re.sub(r"<[^>]+>", "", text)            # supprime les autres balises
    text = re.sub(r"\s*\n\s*", "\n", text)         # évite les lignes vides
    return text.strip()                            # retire les espaces au début et à la fin


def item_icon_url(item):
    return f"https://ddragon.leagueoflegends.com/cdn/{item['version']}/img/item/{item['icon']}"
