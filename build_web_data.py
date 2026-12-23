"""Prepara los datos que usa la web: web/data/catalog.json

- Catálogo compacto de todas las cadenas (solo los campos que necesita la web).
- Ofertas de los folletos vigentes (data/folletos/*.json), con su fecha de fin y el enlace al folleto original.
- Condiciones de cada oferta, listas para echar la cuenta (ofertas.py).
- Correcciones hechas a mano (data/correcciones.json), que mandan sobre lo que se ha leído.
- Equivalencias entre productos, de más a menos segura:
    same: exactamente el mismo producto en otra cadena (mismo EAN, o misma marca, palabras y formato).
    fmt:  el mismo producto en otro tamaño.
    alt:  productos parecidos (mismo tipo y formato) de otras marcas, en cualquier cadena.
  Las marcas propias de cada cadena van en "propias": con ellas y los genéricos, la web busca la marca blanca equivalente.
- Productos genéricos de la lista ("leche entera", "huevos"): qué productos valen en cada cadena (genericos.py).

Además, web/data/enlaces.json: la página de cada producto en su tienda. Va aparte porque solo se pide al mirar un producto.

Uso: python build_web_data.py [--src data/latest] [--out web/data/catalog.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import genericos
import ofertas
from brands import KNOWN, detector, norm_brand

STORES = [  # orden en la web; las que no tienen datos aparecen como "próximamente"
    ("mercadona", "Mercadona"), ("condis", "Condis"), ("consum", "Consum"), ("caprabo", "Caprabo"), ("carrefour", "Carrefour"),
    ("aldi", "Aldi"), ("lidl", "Lidl"), ("bonpreu", "Bonpreu-Esclat"), ("bonarea", "bonÀrea"), ("ametller", "Ametller Origen"),
    ("lasirena", "La Sirena"), ("dia", "Dia"), ("alcampo", "Alcampo"), ("plusfresc", "Plusfresc"),
]
OWN_BRANDS = {"hacendado", "deliplus", "bosque", "verde", "compy", "dia", "seleccion", "bonpreu", "esclat",
              "auchan", "alcampo", "producto", "economico", "collection", "carrefour", "condis", "consum", "milbona", "plusfresc", "lactea", "al", "punto",
              "eroski", "seleqtia", "bonarea", "ametller", "milsani", "lyttos", "gutbio", "alteza"}
# marcas propias de cada cadena, tal como salen en el nombre. Las de Aldi y Lidl son muchas: se reconocen porque no las vende nadie más
PROPIAS = {"mercadona": ["hacendado", "deliplus", "bosque verde", "compy", "como tu", "steinburg"], "condis": ["condis"], "plusfresc": ["alteza", "plusfresc"], "ametller": ["ametller origen"],
           "bonarea": ["bonarea"], "lasirena": ["la sirena"], "consum": ["consum"], "caprabo": ["eroski", "caprabo", "seleqtia"], "bonpreu": ["bonpreu", "esclat"], "carrefour": ["carrefour"], "dia": ["dia"], "alcampo": ["auchan", "alcampo"]}
SOLO_OFERTAS = {"lidl"}      # no enseña su surtido, solo las ofertas de la semana
CADUCA = 14                  # días: con precios más antiguos, una cadena deja de salir hasta que se puedan leer otra vez
# página de inicio de las tiendas que no dan la dirección de cada producto
TIENDA = {"condis": "https://compraonline.condis.es/", "bonarea": "https://www.bonarea-online.com/"}
STOP = {"de", "del", "la", "el", "los", "las", "en", "con", "y", "a", "al", "para", "por", "pack", "paquete",
        "botella", "brik", "lata", "bote", "bolsa", "tarrina", "garrafa", "caja", "frasco", "bandeja", "ud", "uds",
        "unidad", "unidades", "g", "kg", "ml", "l", "cl", "x", "en", "cartro", "brick", "brik", "ampolla", "llauna", "paquet", "safata", "unitats", "u", "i", "de", "d", "amb",
        "do", "o", "gama", "senalada", "100%"}
# Bonpreu-Esclat nombra en catalán: se traduce al castellano para emparejar con el resto
CA_ES = {
    "llet": "leche", "sencera": "entera", "ous": "huevos", "ou": "huevo", "pa": "pan", "motlle": "molde", "oli": "aceite",
    "arros": "arroz", "tonyina": "atun", "cafe": "cafe", "galetes": "galletas", "galeta": "galleta", "cervesa": "cerveza",
    "aigua": "agua", "detergent": "detergente", "paper": "papel", "higienic": "higienico", "pollastre": "pollo", "pit": "pechuga",
    "platan": "platano", "platans": "platanos", "tomaquet": "tomate", "tomaquets": "tomates", "patates": "patatas", "patata": "patata",
    "iogurt": "yogur", "iogurts": "yogures", "formatge": "queso", "mantega": "mantequilla", "sucre": "azucar", "farina": "harina",
    "xocolata": "chocolate", "suc": "zumo", "taronja": "naranja", "poma": "manzana", "pomes": "manzanas", "pastanaga": "zanahoria",
    "ceba": "cebolla", "all": "ajo", "enciam": "lechuga", "sense": "sin", "vi": "vino", "negre": "tinto", "blanc": "blanco",
    "refresc": "refresco", "sabo": "jabon", "xampu": "champu", "rentavaixelles": "lavavajillas", "suavitzant": "suavizante",
    "lleixiu": "lejia", "macarrons": "macarrones", "cigrons": "garbanzos", "llenties": "lentejas", "mongetes": "alubias",
    "pernil": "jamon", "cuit": "cocido", "gall": "pavo", "dindi": "pavo", "porc": "cerdo", "vedella": "ternera", "peix": "pescado",
    "salmo": "salmon", "lluc": "merluza", "gambes": "gambas", "olives": "aceitunas", "maionesa": "mayonesa", "fregit": "frito",
    "triturat": "triturado", "cereals": "cereales", "civada": "avena", "mel": "miel", "melmelada": "mermelada",
    "magdalenes": "magdalenas", "natural": "natural", "desnatat": "desnatado", "ratllat": "rallado", "tallat": "cortado",
    "llesques": "lonchas", "talls": "lonchas", "amb": "con", "gas": "gas", "fruits": "frutos", "secs": "secos",
    "ametlles": "almendras", "nous": "nueces", "congelat": "congelado", "congelada": "congelada", "verdures": "verduras",
    "espinacs": "espinacas", "carbasso": "calabacin", "pebrot": "pimiento", "cogombre": "pepino", "bolets": "setas",
    "xampinyons": "champiñones", "llegums": "legumbres", "sopa": "sopa", "brou": "caldo", "conserva": "conserva",
    "panses": "pasas", "llimona": "limon", "maduixes": "fresas", "raim": "uva", "pera": "pera", "meló": "melon", "melo": "melon",
    "sindria": "sandia", "pinya": "piña", "alvocat": "aguacate", "carn": "carne", "picada": "picada", "botifarra": "butifarra",
    "salsitxes": "salchichas", "llom": "lomo", "costella": "costilla", "embotit": "embutido", "fuet": "fuet", "crema": "crema",
    "nata": "nata", "flam": "flan", "llimones": "limones", "maduixa": "fresa", "cireres": "cerezas", "pressec": "melocoton", "pinyes": "piñas",
    "raims": "uvas", "nabius": "arandanos", "gerds": "frambuesas", "mandarines": "mandarinas", "taronges": "naranjas", "cebes": "cebollas",
    "alls": "ajos", "porros": "puerros", "mongeta": "judia", "tendra": "verde", "albergínia": "berenjena", "alberginia": "berenjena",
    "bledes": "acelgas", "api": "apio", "vedell": "ternera", "xai": "cordero", "anec": "pato", "conill": "conejo", "cuixes": "muslos",
    "cuixa": "muslo", "filet": "filete", "filets": "filetes", "bistec": "filete", "mandonguilles": "albondigas", "hamburgueses": "hamburguesas",
    "calamars": "calamares", "musclos": "mejillones", "cloisses": "almejas", "llagostins": "langostinos", "escamarlans": "cigalas",
    "bacalla": "bacalao", "rap": "rape", "sardines": "sardinas", "anxoves": "anchoas", "seitons": "boquerones", "canelons": "canelones",
    "galets": "caracolas", "fideus": "fideos", "torro": "turron", "neules": "barquillos", "bombons": "bombones", "torrades": "tostadas",
    "croissants": "cruasanes", "coca": "coca", "pastis": "pastel", "tovallons": "servilletas", "bolquers": "pañales", "compreses": "compresas",
    "raspall": "cepillo", "dents": "dientes", "desodorant": "desodorante", "sorra": "arena", "gats": "gatos", "gossos": "perros", "menjar": "comida",
    "netejador": "limpiador", "neteja": "limpieza", "terra": "suelo", "vidres": "cristales", "fregall": "estropajo", "bosses": "bolsas",
    "escombraries": "basura", "vinagre": "vinagre", "pebre": "pimienta", "sal": "sal", "llentia": "lenteja", "cigro": "garbanzo",
    "grec": "griego", "grega": "griega", "blat": "trigo", "moro": "maiz", "nou": "nuez", "avellanes": "avellanas", "cacauets": "cacahuetes", "festucs": "pistachos", "pipes": "pipas",
    "semidesnatada": "semidesnatada", "desnatada": "desnatada", "lactosa": "lactosa", "sucres": "azucares", "afegits": "añadidos",
    "vermut": "vermut", "rosat": "rosado", "criança": "crianza", "crianca": "crianza", "escumos": "espumoso", "cigronet": "garbanzo", "gelat": "helado", "gelats": "helados", "aperitiu": "aperitivo", "pizza": "pizza",
    # palabras que la gente escribe en su lista aunque apenas salgan en los nombres de producto
    "pastanagues": "zanahorias", "peres": "peras", "dolc": "dulce", "llonganissa": "longaniza", "truita": "tortilla", "pebrots": "pimientos", "vermell": "rojo",
    "vermells": "rojos", "verd": "verde", "verda": "verde", "verds": "verdes", "verge": "virgen", "julivert": "perejil", "rentaplats": "lavavajillas", "mocadors": "pañuelos", "gos": "perro", "gat": "gato",
    "cansalada": "panceta", "salat": "salado", "pages": "payes", "torrat": "tostado", "tendres": "verdes", "cuina": "cocina", "rotllo": "rollo", "fregasols": "friegasuelos",
    "rentadora": "lavadora", "molt": "molido", "bany": "baño", "fregides": "fritas", "fregida": "frita", "cuits": "cocidos", "cuites": "cocidas", "cuita": "cocida", "cacau": "cacao",
    "fumat": "ahumado", "indi": "pavo", "ametlla": "almendra", "fresc": "fresco", "tendre": "tierno", "broquil": "brocoli", "carxofes": "alcachofas", "esparrecs": "esparragos",
    "remolatxa": "remolacha", "pressecs": "melocotones", "prunes": "ciruelas", "figues": "higos", "magrana": "granada", "tovalloletes": "toallitas", "mans": "manos",
    "pollastres": "pollos", "cogombres": "pepinos", "carbassons": "calabacines", "alberginies": "berenjenas", "carbassa": "calabaza", "mantegues": "mantequillas", "formatges": "quesos",
    "escombreries": "basura", "alumini": "aluminio", "piles": "pilas", "sipia": "sepia", "pop": "pulpo", "orada": "dorada", "llobarro": "lubina", "farigola": "tomillo",
    "canyella": "canela", "orenga": "oregano", "llorer": "laurel", "ampolla": "botella", "ampolles": "botellas", "llauna": "lata", "llaunes": "latas", "paquets": "paquetes", "pot": "bote", "pots": "botes",
    # nombres de Plusfresc y de los folletos de Bonpreu
    "capsules": "capsulas", "llenques": "lonchas", "llenca": "loncha", "llesca": "loncha", "llescat": "lonchas", "tomata": "tomate", "tomates": "tomates", "iberic": "iberico", "amanida": "ensalada", "amanides": "ensaladas",
    "beguda": "bebida", "begudes": "bebidas", "descafeinat": "descafeinado", "infusio": "infusion", "curat": "curado", "semicurat": "semicurado", "ecologic": "ecologico", "anxova": "anchoa", "liquid": "liquido", "caramels": "caramelos",
    "salsitxa": "salchicha", "salsitxo": "salchichon", "frit": "frito", "batut": "batido", "batuts": "batidos", "llimo": "limon", "xorico": "chorizo", "xoric": "chorizo", "espatlla": "paleta", "torrada": "tostada", "croquetes": "croquetas",
    "soia": "soja", "farcides": "rellenas", "farcida": "rellena", "farcits": "rellenos", "farcit": "relleno", "crua": "cruda", "cru": "crudo", "integrals": "integrales", "massa": "masa", "picant": "picante", "picants": "picantes",
    "mescla": "mezcla", "barreja": "mezcla", "llagosti": "langostino", "tofona": "trufa", "panet": "panecillo", "panets": "panecillos", "escabetx": "escabeche", "rom": "ron", "esparrec": "esparrago", "musclo": "mejillon", "cremos": "cremoso",
    "fos": "fundido", "escopinyes": "berberechos", "natilles": "natillas", "xips": "chips", "baco": "bacon", "bonitol": "bonito", "ovella": "oveja", "quetxup": "ketchup", "pesols": "guisantes", "ploma": "pluma", "almivar": "almibar",
    "pinyol": "hueso", "cacauet": "cacahuete", "ensucrat": "azucarado", "ensucrats": "azucarados", "trossos": "trozos", "porcions": "porciones", "fogassa": "hogaza", "brioix": "brioche", "beixamel": "bechamel", "pastilles": "pastillas",
    "bossetes": "bolsitas", "bastonets": "bastoncillos", "pell": "piel", "mostassa": "mostaza", "panis": "maiz", "carxofa": "alcachofa", "barretes": "barritas", "festuc": "pistacho", "crispetes": "palomitas", "carabassa": "calabaza",
    "marisc": "marisco", "canya": "caña", "flocs": "copos", "crosta": "corteza", "tallada": "cortada", "ratllada": "rallada", "ratllats": "rallados", "tires": "tiras", "forn": "horno", "rodanxes": "rodajas", "mortadel": "mortadela", "fetge": "higado", "bolonyesa": "bolonesa",
    "fideu": "fideo", "lasanya": "lasaña", "lasanyes": "lasañas", "fins": "finos", "trossejat": "troceado", "trossejada": "troceada", "rostit": "asado", "beure": "beber", "estofat": "estofado", "crestes": "empanadillas", "cresta": "empanadilla",
    "llonzes": "chuletas", "mitjanes": "chuletas", "ales": "alas", "aletes": "alitas", "contracuixa": "contramuslo", "contracuixes": "contramuslos", "cloissa": "almeja", "pelades": "peladas", "pelats": "pelados", "anelles": "anillas", "cranc": "cangrejo",
    "palets": "palitos", "gules": "gulas", "llarg": "largo", "llarga": "larga", "rodo": "redondo", "rodona": "redonda", "seques": "secas", "seca": "seca", "fesols": "alubias", "cogombrets": "pepinillos", "camamilla": "manzanilla", "poliol": "poleo",
    "gra": "grano", "coquetes": "tortitas", "tou": "blando", "dur": "duro", "xixona": "jijona", "alacant": "alicante", "comi": "comino", "curri": "curry", "pols": "polvo", "granulat": "granulado", "romani": "romero", "safra": "azafran", "colorant": "colorante",
    "natxos": "nachos", "anacards": "anacardos", "datils": "datiles", "maduixots": "fresones", "ruca": "rucula", "moniato": "boniato", "moniatos": "boniatos", "xampinyo": "champiñon", "herbes": "hierbas", "varetes": "varitas", "delicies": "delicias",
    "xurros": "churros", "russa": "rusa", "sencer": "entero", "sencers": "enteros", "mosto": "mosto", "most": "mosto", "orxata": "horchata", "rotllos": "rollos", "netejavidres": "limpiacristales", "treugreix": "quitagrasas", "llevagreix": "quitagrasas", "baieta": "bayeta",
    "baietes": "bayetas", "guants": "guantes", "escombra": "escoba", "dutxa": "ducha", "condicionador": "acondicionador", "mascareta": "mascarilla", "dentifrici": "dentifrico", "tampons": "tampones", "maquinetes": "maquinillas", "maquineta": "maquinilla",
    "afaitar": "afeitar", "coto": "algodon", "humides": "humedas", "humit": "humedo", "pinso": "pienso", "amoniac": "amoniaco", "llevat": "levadura", "congelades": "congeladas", "congelats": "congelados", "empanat": "empanado", "empanats": "empanados", "arrebossat": "rebozado",
    "arrebossats": "rebozados", "sabors": "sabores", "greix": "grasa", "clara": "claro", "negres": "negras", "farcit": "relleno", "xiclet": "chicle", "xiclets": "chicles", "galetetes": "galletitas", "torrats": "tostados", "torrades": "tostadas", "salats": "salados", "salades": "saladas",
}
NUM = re.compile(r"^\d+([.,]\d+)?(x\d+([.,]\d+)?)?(g|gr|kg|ml|cl|l|u|ud|uds)?$")   # los % se conservan: 70 % no es 85 % de cacao
SAME_WORDS = [(re.compile(a), b) for a, b in (       # maneras distintas de decir lo mismo
    (r"zero\s+azucar(es)?\s+zero\s+cafeina|zero\s+zero", "zerozero"), (r"zero\s+azucar(es)?", "zero"),
    (r"\b0[.,']0\s*[%º]?(\s+sin alcohol)?|\bsin alcohol(\s+0[.,']0\s*[%º]?)?", "sinalcohol"), (r"\bs/\s*", "sin "), (r"\bc/\s*", "con "),
    (r"\bsemi\b", "semidesnatada"), (r"\bt(?:alla)?\s*[-.]?\s*(\d)\b", r"talla\1"), (r"\bt\s?(\d\d)\b", r"\1 uds"), (r"(\w)['’]s\b", r"\1s"))]
# palabras que no distinguen un producto de otro cuando marca y formato ya coinciden
NEUTRAL = {"refresco", "cola", "grande", "original", "especial", "escoce", "dry", "gin", "licor", "aperitivo", "bitter", "clasico",
           "clasica", "tradicional", "instantaneo", "soluble", "mese", "bebe", "energy", "mineral"}
MIN_SCORE = 0.76
# palabras que cambian el producto: si solo una de las dos lo dice, no son equivalentes
CRITICAL = {"sin", "lactosa", "gluten", "light", "extra", "eco", "ecologico", "bio", "integral", "desnatada",
            "semidesnatada", "entera", "zero", "descafeinado", "virgen", "fresco", "congelado", "azucar", "0%", "sal",
            "vegetal", "cabra", "oveja", "infantil", "bebe", "blanca", "color", "negro", "rubio", "zerozero", "sinalcohol",
            "reserva", "crianza", "rosado", "tinto", "blanco", *(f"talla{n}" for n in range(9))}
MAX_ALT = 8


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


CATALAN = {"plusfresc", "bonpreu"}  # cadenas que nombran los productos en catalán


def castellano(name: str) -> str:
    """Palabras del nombre traducidas, para que "leche entera" encuentre "Llet sencera"."""
    return " ".join(CA_ES[w] for w in re.findall(r"[a-z]+", strip_accents(name.lower())) if w in CA_ES and CA_ES[w] != w)


# en catalán, dos palabras que juntas quieren decir otra cosa
FRASES = [(re.compile(rf"\b{a}\b"), b) for a, b in (("blat de moro", "maiz"), ("gira[- ]sol", "girasol"), ("pebre vermell", "pimenton"), ("pebre negre", "pimienta negra"), ("te negre", "te negro"), ("(?:tomata|tomaquet) fregi(?:da|t)", "tomate frito"),
          ("(?:tomata|tomaquet) triturada", "tomate triturado"), ("xocolata negra", "chocolate negro"), ("ceb(?:a|es) tendr(?:a|es)", "cebolla tierna"), ("(?:pasta|massa) (?:de full|fullada)", "masa hojaldre"), ("gall d.?indi", "pavo"),
          ("iogurt desnatat", "yogur desnatado"), ("mitjana de porc", "chuleta de cerdo"))]


def plain(s: str) -> str:
    s = strip_accents(s.lower())
    for rx, new in FRASES:
        s = rx.sub(new, s)
    for rx, new in SAME_WORDS:
        s = rx.sub(new, s)
    return s


def strip_brand(name: str, brand: str | None) -> tuple[str, set[str]]:
    """Quita la marca del nombre: seguida si aparece así ("Llet sencera Llet Nostra" -> "llet sencera"); si no, palabra a palabra."""
    text, bw = plain(name), re.findall(r"[a-z0-9]+", plain(brand or ""))
    if bw:
        text, n = re.subn(r"\b" + r"[^a-z0-9]*".join(map(re.escape, bw)) + r"\b", " ", text)
        if n:
            return text, set()
    return text, set(bw) | {w[1:] for w in bw if w[0] in "ld" and len(w) > 2}  # "lor" también quita "l'or"


def word(raw: str, brand_words: set[str]) -> str | None:
    """Palabra normalizada (traducida, en singular), o None si no dice nada del producto."""
    raw = raw.strip(".,")
    w = CA_ES.get(raw, raw)
    if len(w) > 4 and w.endswith(("ones", "ales", "eres")):  # plurales simples
        w = w[:-2]
    elif len(w) > 4 and w.endswith("s"):
        w = w[:-1]
    if {raw, w} & (STOP | OWN_BRANDS | brand_words) or NUM.match(w) or len(w) <= 1:
        return None
    return w


def tokens(name: str, brand: str | None) -> frozenset[str]:
    text, bw = strip_brand(name, brand)
    return frozenset(w for raw in re.findall(r"[a-z0-9%.,]+", text) if (w := word(raw, bw)))


# denominaciones de origen: unas cadenas las ponen en el nombre del vino y otras no
DO_WORDS = {"catalunya", "cataluna", "penede", "montsant", "priorat", "rioja", "rueda", "ribera", "duero", "coster", "segre", "conca",
            "barbera", "emporda", "navarra", "rias", "baixa", "suelo", "alta", "somontano", "jumilla", "doca", "doq"}  # suelo + alta = Terra Alta


def wine(ts: frozenset[str]) -> tuple[frozenset[str], frozenset[str]]:
    """Palabras de un vino sin su denominación de origen, y la denominación aparte. Condis dice "negro" por tinto."""
    if "vino" not in ts:
        return ts, frozenset()
    out = {"tinto" if w == "negro" else w for w in ts} - DO_WORDS - {"joven"}
    if out & {"crianza", "reserva", "roble"} and not out & {"tinto", "blanco", "rosado"}:
        out.add("tinto")
    return frozenset(out), ts & DO_WORDS


def head(name: str, brand: str | None) -> str:
    """Primera palabra con significado: suele ser el tipo de producto (leche, champú, macarrones...)."""
    text, bw = strip_brand(name, brand)
    return next((w for raw in re.findall(r"[a-z0-9%.,]+", text) if (w := word(raw, bw))), "")


PACK = [re.compile(x) for x in (r"\bpack\s*-?\s*(\d+)\b", r"\b(\d+)\s?x\s?\d", r"\b(\d+)\s*(?:unidades|unidad|uds?|latas|botellas|bricks?|briks?)\b")]


def pack(r: dict) -> int | None:
    """Número de envases, si se sabe: 12 latas de 33 cl y 2 botellas de 2 l suman casi lo mismo, pero no son lo mismo."""
    for text in (r.get("packaging") or "", r["name"]):
        for rx in PACK:
            if m := rx.search(plain(text)):
                return int(m[1])
    return 1 if (r.get("packaging") or "") in ("Botella", "Lata", "Brik", "Botellín", "Garrafa") else None


def size_ok(a, b) -> bool:
    if not a.get("size") or not b.get("size"):
        return True
    r = a["size"] / b["size"]
    return 0.85 <= r <= 1.18


def previous_prices(src: Path, store: str, today: str) -> dict[str, float]:
    """Último precio conocido de cada producto en un día anterior (data/history), para detectar bajadas."""
    hist = src.parent / "history"
    days = sorted(d.name for d in hist.glob("*") if d.is_dir() and d.name < today and (d / f"{store}.csv.gz").exists())
    if not days:
        return {}
    import csv
    import gzip
    with gzip.open(hist / days[-1] / f"{store}.csv.gz", "rt", encoding="utf-8") as fh:
        return {r["store_product_id"]: float(r["price"]) for r in csv.DictReader(fh) if r.get("price")}


TAIL = re.compile(r"\s(?:\(|\d+\s?x\s?\d|\d+(?:\+\d+)?\s(?:uds?|dosis|rollos|sobres)\b).*$")  # "12x33 cl", "20 uds", "(gama señalada)"


def flyer_name(o: dict) -> str:
    """'Cerveza 12x33 cl' + 'Estrella Damm' -> 'Cerveza Estrella Damm 12x33 cl'."""
    name, brand = o["name"], o.get("brand")
    if brand and not set(re.findall(r"\w+", plain(brand))) <= set(re.findall(r"\w+", plain(name))):
        m = TAIL.search(name)
        name = f"{name[:m.start()]} {brand}{name[m.start():]}" if m else f"{name} {brand}"
    return name + (f", {o['note']}" if o.get("note") else "")


def load_flyers(folder: Path, today: str) -> tuple[list[dict], list[dict]]:
    """Ofertas de los folletos que valen hoy. Cada una lleva su último día para que la web la retire sola al caducar."""
    flyers, rows = [], []
    for f in sorted(folder.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d["from"] <= today <= d["to"]:
            continue
        n, ids = 0, set()
        for o in d["offers"]:
            until = min(o.get("to") or d["to"], d["to"])
            if until < today or (o.get("from") or d["from"]) > today:
                continue
            name = flyer_name(o)
            pid = base = "f-" + "-".join(re.findall(r"[a-z0-9]+", strip_accents(f"{name} {o['size'] or ''}{o['unit'] or ''}".lower())))
            k = 2
            while pid in ids:
                pid, k = f"{base}-{k}", k + 1
            ids.add(pid)
            rows.append({"store": d["store"], "store_product_id": pid, "name": name, "brand": o.get("brand"), "price": o["price"],
                         "price_per_unit": round(o["price"] / o["size"], 2) if o.get("size") else None, "reference_unit": o.get("unit"),
                         "size": o.get("size"), "size_unit": o.get("unit"), "promo": o.get("promo") or o.get("club"),
                         "previous_price": o.get("prev"), "eans": o.get("eans") or [], "flyer": len(flyers) + 1, "until": until})
            n += 1
        flyers.append({"store": d["store"], "title": d["title"], "from": d["from"], "to": d["to"], "url": d["url"],
                       "area": d.get("area") or "", "read": d.get("read") or "", "note": d.get("note") or "", "n": n})
    return flyers, rows


def variants(name: str) -> list[str]:
    """'Refresco de naranja o limón' son dos productos: devuelve el nombre de cada uno."""
    m = re.search(r"((?:[a-z0-9]+, )*[a-z0-9]+) o ([a-z0-9]+)", plain(name))
    if not m:
        return [name]
    s = plain(name)
    return [s[:m.start()] + x + s[m.end():] for x in [*m[1].split(", "), m[2]]]


CAMPOS = {"nombre": "name", "marca": "brand", "precio": "price", "cantidad": "size", "unidad": "size_unit", "no_es": "no_es"}


def corregir(data: list[dict], arreglos: dict[str, dict]) -> list[dict]:
    """Aplica las correcciones hechas a mano a los productos de una cadena (las claves, en supabase/README.md)."""
    out = []
    for r in data:
        c = arreglos.get(str(r["store_product_id"]))
        if c and c.get("ocultar"):
            continue
        if c:
            r = {**r, **{campo: c[k] for k, campo in CAMPOS.items() if k in c}}
            if c.get("sin_oferta"):
                r["previous_price"] = r["promo"] = None
            if r.get("size") and {"precio", "cantidad", "unidad"} & c.keys():
                r["price_per_unit"], r["reference_unit"] = round(r["price"] / r["size"], 2), r["size_unit"]
        out.append(r)
    return out


def arreglos_en_vigor(archivo: Path, day: str) -> dict[str, dict[str, dict]]:
    """{cadena: {producto: cambio}} de data/correcciones.json."""
    por: dict[str, dict[str, dict]] = defaultdict(dict)
    for c in json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else []:
        if not c.get("hasta") or c["hasta"] >= day:
            por[c["cadena"]][str(c["producto"])] = c["cambio"]
    return por


def build(src: Path, out: Path, folletos: Path | None = None, today: str | None = None, skip: tuple[str, ...] = ()):
    rows = []
    meta_stores = {}
    day = today or datetime.now(ZoneInfo("Europe/Madrid")).date().isoformat()
    arreglos = arreglos_en_vigor(src.parent / "correcciones.json", day)
    for sid, _ in STORES:
        f = src / f"{sid}.json"
        if not f.exists() or sid in skip:
            continue
        data = [r for r in json.loads(f.read_text(encoding="utf-8")) if r.get("price")]
        read = max((r.get("scraped_at") or "")[:10] for r in data) if data else ""
        if read and (date.fromisoformat(day) - date.fromisoformat(read)).days > CADUCA:
            print(f"::warning::{sid}: sus precios son del {read}. No se publica hasta que se pueda leer otra vez")
            continue
        data = corregir(data, arreglos.get(sid, {}))
        prev = previous_prices(src, sid, read)
        drops = 0
        for r in data:  # bajada de precio respecto al último día guardado: se muestra como oferta
            old = prev.get(str(r["store_product_id"]))
            if old and old * 0.4 < r["price"] < old * 0.99 and not r.get("previous_price"):
                r["previous_price"], r["promo"] = old, r.get("promo") or "Ha bajado de precio"
                drops += 1
        if drops:
            print(f"{sid}: {drops} bajadas de precio respecto al día anterior")
        meta_stores[sid] = {"n": len(data), "updated": max((r.get("scraped_at") or "" for r in data), default="")}
        if sid in SOLO_OFERTAS:
            meta_stores[sid].update(n=0, offers=len(data))
        rows += data
    flyers, offers = load_flyers(folletos, day) if folletos else ([], [])
    rows += offers
    clubs = {}
    for r in rows:  # el precio es siempre el que paga cualquiera por una unidad; lo demás va en la oferta
        baja = r.get("promo") == "Ha bajado de precio"
        old = r["price"]
        r["price"], r["previous_price"], r["oferta"] = ofertas.preparar(r)
        if baja:
            r["oferta"] = {"t": "info", "x": "Ha bajado de precio"}
        if r["price"] != old and r.get("price_per_unit"):
            r["price_per_unit"] = round(r["price_per_unit"] * r["price"] / old, 2)
        if (o := r["oferta"]) and o.get("club") and o["t"] != "info":
            clubs[r["store"]] = o["club"]
    if nuevas := ofertas.raras(rows):
        print("::warning::Hay ofertas que no se saben contar. Añade su texto en ofertas.py: " + "; ".join(f"{x} ({n})" for x, n in nuevas))
    for f in flyers:
        m = meta_stores.setdefault(f["store"], {"n": 0, "updated": ""})
        m["offers"] = m.get("offers", 0) + f["n"]
        print(f"{f['store']}: folleto «{f['title']}» hasta {f['to']}, {f['n']} ofertas vigentes hoy")

    # índices
    find = detector(rows, OWN_BRANDS)
    brand = [norm_brand(r.get("brand")) or find(r["name"]) or "" for r in rows]
    toks = [tokens(r["name"], b) for r, b in zip(rows, brand)]
    heads = [head(r["name"], b) for r, b in zip(rows, brand)]
    inv = defaultdict(list)
    for i, ts in enumerate(toks):
        for w in ts:
            inv[w].append(i)
    by_ean = defaultdict(list)
    for i, r in enumerate(rows):
        for e in r.get("eans") or [r.get("ean")]:  # en un folleto, una oferta puede valer para varios sabores
            if e:
                by_ean[e].append(i)

    packs = [pack(r) for r in rows]

    words_ = [re.findall(r"[a-z0-9]+", plain(r["name"])) for r in rows]
    label = {}                                             # marca tal como se escribe: "hacendado" -> "Hacendado"
    for (b, name), _ in Counter((b, r["brand"]) for r, b in zip(rows, brand) if b and r.get("brand")).most_common():
        label.setdefault(b, name)
    for i, r in enumerate(rows):                           # la marca propia dentro del nombre: "Leche condis entera"
        if not brand[i]:
            brand[i] = next((b for b in PROPIAS.get(r["store"], ()) if f" {b} " in f" {' '.join(words_[i])} "), "")
    where, known = defaultdict(Counter), {norm_brand(b) for b in KNOWN.split(",")}
    for r, b in zip(rows, brand):
        where[b][r["store"]] += 1
    propias = {sid: set(PROPIAS.get(sid, ())) for sid in meta_stores}
    for b, c in where.items():                             # en Aldi y Lidl, una marca que no vende nadie más es suya
        if b and b not in known and len(c) == 1 and (s := next(iter(c))) in ("aldi", "lidl") and c[s] >= 3:
            propias[s].add(b)
    own = [b in propias.get(r["store"], ()) for r, b in zip(rows, brand)]

    def close(i, j, tol):
        a, b = rows[i].get("size"), rows[j].get("size")
        if a and b and a >= 1.5 and rows[i].get("reference_unit") == "l":
            tol = min(tol, 0.006)  # 3,96 l son 12 latas; 4 l son 2 botellas
        return (not a or not b or abs(a / b - 1) <= tol) and (not packs[i] or not packs[j] or packs[i] == packs[j])

    # mismo producto de marca de fabricante en otra cadena sin EAN (Condis, folletos...):
    # misma marca, mismas palabras (sin contar las que no distinguen) y mismo formato (±3 %)
    def brand_keys(i):
        r, b = rows[i], brand[i]
        if not b or set(b.split()) & OWN_BRANDS or not r.get("size"):
            return []
        name = re.sub(r"\b[Bb]odegas? \w+", "", r["name"])  # "Sangre de Toro Bodegas Torres"
        return [(b, wine(tokens(v, b) - NEUTRAL)[0], r.get("reference_unit") or "") for v in variants(name)]
    keys = [brand_keys(i) for i in range(len(rows))]
    origin = [wine(t)[1] for t in toks]
    by_brand = defaultdict(list)
    for i, ks in enumerate(keys):
        for k in ks:
            by_brand[k].append(i)

    # el mismo producto en otro tamaño: misma marca y mismas palabras. Con marca propia, solo dentro de su cadena
    by_fmt = defaultdict(list)
    for i, r in enumerate(rows):
        if brand[i] and r.get("size") and toks[i]:
            by_fmt[(r["store"] if own[i] else "", brand[i], wine(toks[i] - NEUTRAL)[0], r.get("reference_unit") or "")].append(i)
    fmt = {}
    grade = [set(re.findall(r"\d+(?:[.,]\d+)?(?=\s*[º°%])", r["name"])) for r in rows]   # aceite de 0,4º y de 1º, chocolate del 70 % y del 85 %
    for group in by_fmt.values():
        for i in group:
            if other := [j for j in group if j != i and grade[i] == grade[j] and not 0.97 <= rows[i]["size"] / rows[j]["size"] <= 1.03]:
                fmt[i] = sorted(other, key=lambda j: rows[j]["price"] / rows[j]["size"])[:MAX_ALT]

    same, alt = {}, {}
    for i, r in enumerate(rows):
        s = []
        for e in r.get("eans") or [r.get("ean")]:
            s += [j for j in by_ean.get(e, []) if j not in s and rows[j]["store"] != r["store"]
                  and close(i, j, 0.03 if len(r.get("eans") or []) > 1 or len(rows[j].get("eans") or []) > 1 else 0.2)] if e else []
        for k in keys[i]:
            s += [j for j in by_brand[k] if j not in s and rows[j]["store"] != r["store"] and close(i, j, 0.03)
                  and not (origin[i] and origin[j] and not origin[i] & origin[j])]  # misma marca, pero Rioja no es Ribera
        if s:
            same[i] = s
        ti = toks[i]
        if not ti:
            continue
        cand = defaultdict(int)
        for w in ti:
            post = inv[w]
            if len(post) > 3000:  # palabra demasiado común para buscar candidatos
                continue
            for j in post:
                cand[j] += 1
        need = 1 if len(ti) == 1 else 2
        scored = []
        for j, c in cand.items():
            if j == i or c < need or j in s:
                continue
            o = rows[j]
            if heads[j] != heads[i] or (o.get("reference_unit") or "") != (r.get("reference_unit") or "") or not size_ok(r, o):
                continue
            if (ti ^ toks[j]) & CRITICAL:
                continue
            sc = c / len(ti | toks[j])
            if sc >= MIN_SCORE:
                scored.append((-sc, o["price"], j))
        if scored:
            scored.sort()
            alt[i] = [j for _, _, j in scored[:MAX_ALT]]

    gens, _ = genericos.clasificar(rows, brand, plain, strip_brand, CA_ES, CATALAN)
    if raras := {s: x for s, x in genericos.cadenas_raras(gens, rows).items() if s not in skip and s in meta_stores and meta_stores[s]["n"]}:
        for s, x in raras.items():
            print(f"::warning::{s}: sus precios salen a {x} veces los del resto. Parece un error de lectura: no se publica hasta revisarlo")
        return build(src, out, folletos, today, (*skip, *raras))
    gen, grupos = genericos.para_web(gens, rows)

    def row(r, b):
        n = re.fullmatch(r"Pack-(\d+)", r.get("packaging") or "")
        name = r["name"] + (f", pack de {n[1]}" if n and n[1] != "1" and "pack" not in r["name"].lower() else "")
        return [r["store"], str(r["store_product_id"]), name, re.sub(r"(?<=['’])S\b", "s", r.get("brand") or label.get(b) or b.title()), r["price"],
                r.get("price_per_unit"), r.get("reference_unit") or "", r.get("size"), r.get("size_unit") or "",
                r["oferta"] or 0, r["previous_price"], r.get("image") or "",
                castellano(r["name"]) if r["store"] in CATALAN and not r.get("flyer") else ""] + ([r["flyer"], r["until"]] if r.get("flyer") else [])

    catalog = {
        "meta": {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stores": meta_stores, "flyers": flyers, "clubs": clubs,
                 "demo": bool(json.loads((src / "_demo").read_text()) if (src / "_demo").exists() else False)},
        "stores": [{"id": sid, "name": n, "available": sid in meta_stores} for sid, n in STORES],
        "fields": ["store", "id", "name", "brand", "price", "ppu", "ref", "size", "unit", "promo", "prev", "img", "alias", "flyer", "until"],  # promo: ver ofertas.py; alias: nombre en castellano para el buscador; flyer: número en meta.flyers
        "p": [row(r, b) for r, b in zip(rows, brand)], "propias": [i for i, x in enumerate(own) if x],
        "gen": gen, "grupos": grupos, "ca": {k: v for k, v in CA_ES.items() if k != v},
        "same": {str(k): v for k, v in same.items()}, "fmt": {str(k): v for k, v in fmt.items()},
        "alt": {str(k): v for k, v in alt.items()},
    }
    links = {}
    for sid in meta_stores:
        urls = {str(r["store_product_id"]): r["url"] for r in rows if r["store"] == sid and r.get("url") and not r.get("flyer")}
        base = os.path.commonprefix(list(urls.values())) if len(urls) > 1 else ""
        if urls or sid in TIENDA:
            links[sid] = [base or TIENDA.get(sid, ""), {k: u[len(base):] for k, u in urls.items()}]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out.parent / "enlaces.json").write_text(json.dumps(links, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(rows)} productos, {len(same)} con el mismo producto en otra cadena, {len(fmt)} en otro tamaño, {sum(own)} de marca propia, {len(alt)} con alternativas, "
          f"{sum(1 for g in gen if g['p'])} de {len(gen)} genéricos con productos -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/latest")
    ap.add_argument("--out", default="web/data/catalog.json")
    ap.add_argument("--folletos", default="data/folletos")
    a = ap.parse_args()
    build(Path(a.src), Path(a.out), Path(a.folletos))
