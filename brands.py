"""Marcas de fabricante, para reconocerlas dentro del nombre cuando la cadena no da la marca aparte.

detector(rows) aprende además las marcas que sí traen otras cadenas (p. ej. Mercadona) y descarta las que son
palabras corrientes ("natural", "corona"...), porque aparecen en productos de otras marcas.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

KNOWN = """
Coosur, Carbonell, La Española, Borges, Koipe, Hojiblanca, Ybarra, Hellmann's, Ligeresa, Heinz, Calvé, Orlando, Solís, Cidacos,
Gvtarra, Bonduelle, Carretilla, Helios, La Vieja Fábrica, Calvo, Cuca, Albo, Massó, Rianxeira, Serpis, Jolca, Fragata, Gallo,
Barilla, Garofalo, Buitoni, Nomen, Brillante, La Fallera, La Cigala, Montcabrer, Gallina Blanca, Knorr, Maggi, Avecrem, Aneto,
Starlux, Florette, Bimbo, Panrico, Donuts, La Bella Easo, Ortiz, Recondo, Bicentury, Gullón, Cuétara, Fontaneda, Artiach, Marbú,
Oreo, Chips Ahoy, Filipinos, Tosta Rica, Kellogg's, Nesquik, Cola Cao, Nocilla, Nutella, Milka, Lindt, Lindor, Suchard, Kinder,
Ferrero Rocher, Mon Chéri, Nestlé, Kit Kat, Trapa, El Almendro, Delaviuda, Antiu Xixona, Haribo, Chupa Chups, Trident, Smint,
Mentos, Marcilla, Bonka, Saimaza, Nescafé, Dolce Gusto, L'Or, Tassimo, Lavazza, Illy, Baqué, Pompadour, Hornimans, Lipton,
Pascual, Puleva, Asturiana, Kaiku, Llet Nostra, Président, Letona, Danone, Activia, Actimel, Danacol, Danonino, Oikos, Vitalinea,
Dhul, Goshua, La Lechera, La Fageda, Pastoret, Alpro, Vivesoy, Yosoy, Santal, Don Simón, Juver, Granini, Minute Maid, Zumosol,
Coca-Cola, Fanta, Sprite, Aquarius, Nestea, Pepsi, Kas, Schweppes, Trina, Red Bull, Monster, Powerade, Gatorade, La Casera,
Font Vella, Viladrau, Veri, Bezoya, Lanjarón, Solán de Cabras, Vichy Catalán, Sant Aniol, Fontdor, Cabreiroá, Mondariz, Evian,
Perrier, Estrella Damm, Voll-Damm, Free Damm, Damm Lemon, Moritz, San Miguel, Mahou, Heineken, Amstel, Estrella Galicia,
Cruzcampo, Ambar, Alhambra, Desperados, Budweiser, Guinness, Paulaner, Turia, Xibeca, El Águila, ElPozo, El Pozo, Campofrío,
Navidul, Casademont, Casa Tarradellas, Espuña, Argal, Oscar Mayer, El Caserío, Babybel, La Vaca que ríe, Philadelphia,
García Baquero, Burgo de Arias, Entrepinares, Flor de Esgueva, Caprice des Dieux, Boursin, Arla, Galbani, Tranchettes,
El Ventero, Hochland, Findus, Pescanova, Maheso, Frudesa, La Cocinera, Dr. Oetker, McCain, Magnum, Cornetto, Carte d'Or,
Häagen-Dazs, Ben & Jerry's, La Menorquina, Nuii, Lay's, Lays, Ruffles, Doritos, Cheetos, Pringles, Matutano, Grefusa, El Piponazo,
Frit Ravich, Facundo, Krissia, La Gula del Norte, Aguinamar, Martiko, Royal, Dixan, Ariel, Skip, Wipp Express, Wipp, Colón,
Persil, Micolor, Norit, Perlan, Mimosín, Vernel, Lenor, Fairy, Mistol, Finish, Somat, Cillit Bang, KH-7, KH7, Don Limpio, Ajax,
Tenn, Sanytol, Domestos, Harpic, Neutrex, Vanish, Kalia, Viakal, Volvone, Scotch-Brite, Spontex, Vileda, Ballerina, Albal,
Handy Bag, Scottex, Colhogar, Renova, Foxy, Kleenex, Tempo, Dove, Nivea, Sanex, Palmolive, La Toja, Lactovit, Tulipán Negro, Axe,
Rexona, Old Spice, Gillette, Wilkinson, Veet, Pantene, H&S, Elvive, Garnier, L'Oréal, Fructis, Herbal Essences, Syoss,
Schwarzkopf, TRESemmé, Timotei, Johnson's, Mustela, Dodot, Huggies, Moltex, Ausonia, Evax, Tampax, Tena, Indasec, Hansaplast,
Colgate, Sensodyne, Oral-B, Signal, Binaca, Licor del Polo, Listerine, Oraldine, Lacer, Whiskas, Friskies, Sheba, Purina,
Pedigree, Affinity, Ultima, Brekkies, Catsan, Duracell, Cegasa, Energizer, Baileys, Ballantine's, J&B, Johnnie Walker, Beefeater,
Seagram's, Larios, Tanqueray, Bombay Sapphire, Bacardi, Brugal, Cacique, Absolut, Smirnoff, Martini, Ruavieja, Anís del Mono,
Jägermeister, Veterano, Soberano, Codorníu, Freixenet, Juvé & Camps, Raventós, Segura Viudas, Viña Esmeralda, Viña Sol,
Viña Pomal, Sangre de Toro, Raimat, Ramón Bilbao, Marqués de Cáceres, Marqués de Riscal, Protos, Cune, El Coto, Campo Viejo,
Faustino, Marina Alta, Blanc Pescador, Pata Negra, Frangelico, Cardhu, Rana, Rummo, De Cecco, Old El Paso, Gvtarra, Musa,
Anxoves de l'Escala, Casa Mas, Kikkoman, Tabasco, Central Lechera Asturiana, La Selva, Noel, Tello, Ato, Estrella de Galicia,
Haagen-Daz, Air Wick, Sugus, Azucarera, Natreen, Corny, San Pellegrino, Sanpellegrino, Nordic Mist, Eristoff, Cristasol,
Yatekomo, Tarradellas, Cesar, Chovi, Cacaolat, Litoral, La Piara, Lacasitos, Lacasa, Damel, Flora, Tulipán, Durex, Nenuco
"""
# palabras corrientes que también son marcas: no se usan para reconocer la marca dentro del nombre
AMBIGUOUS = {"natural", "royal", "corona", "valor", "reina", "sal", "casa", "flor", "prima", "special", "original", "premium",
             "clasico", "classic", "gourmet", "musa", "tempo", "verde", "extra", "fresh", "crema", "selection", "seleccion"}
ALIAS = {"lays": "lays", "estrella de galicia": "estrella galicia", "haagen daz": "haagen dazs", "el pozo": "elpozo", "kh 7": "kh7",
         "sanpellegrino": "san pellegrino", "tarradellas": "casa tarradellas", "central lechera asturiana": "asturiana",
         "anna codorniu": "codorniu", "anna de codorniu": "codorniu", "colacao": "cola cao", "lindor": "lindt", "wipp": "wipp express"}


def norm_brand(s: str | None) -> str:
    b = " ".join(words(s or ""))
    return ALIAS.get(b, b)


def words(s: str) -> tuple[str, ...]:
    s = "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn")
    return tuple(re.findall(r"[a-z0-9]+", s.replace("'", "").replace("’", "").replace("est.", "estrella ")))


def detector(rows, own: set[str]):
    """Devuelve f(nombre) -> marca normalizada, o None."""
    phrases = {words(b): " ".join(words(b)) for b in KNOWN.replace("\n", " ").split(",") if b.strip()}
    seen = Counter(words(r.get("brand")) for r in rows if r.get("brand"))
    for b in seen:
        if b and sum(map(len, b)) >= 4 and not set(b) & own:
            phrases.setdefault(b, " ".join(b))
    # una "marca" que sale en el nombre de productos de otras marcas es una palabra corriente
    first = {}
    for b in phrases:
        first.setdefault(b[0], []).append(b)
    clash = Counter()
    for r in rows:
        rb = words(r.get("brand"))
        if not rb:
            continue
        nw = words(r["name"])
        for i, w in enumerate(nw):
            for b in first.get(w, ()):
                if nw[i:i + len(b)] == b and not set(b) & set(rb):
                    clash[b] += 1
    known = {words(b) for b in KNOWN.replace("\n", " ").split(",")}
    good = {b: ALIAS.get(n, n) for b, n in phrases.items() if (b in known or clash[b] < 2) and not (len(b) == 1 and b[0] in AMBIGUOUS)}
    first = {}
    for b in sorted(good, key=len, reverse=True):
        first.setdefault(b[0], []).append(b)

    def find(name: str) -> str | None:
        nw = words(name)
        for i, w in enumerate(nw):
            for b in first.get(w, ()):
                if nw[i:i + len(b)] == b:
                    return good[b]
        return None
    return find
