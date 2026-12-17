"""Búsquedas genéricas para recorrer el catálogo de las cadenas que solo tienen buscador (Dia).

Cada búsqueda devuelve todas sus páginas; los productos se deduplican por id.
"""
QUERIES_ES = """
leche; leche semidesnatada; leche entera; leche desnatada; leche sin lactosa; bebida vegetal; huevos; mantequilla; margarina; nata;
yogur; yogur griego; kefir; postre; flan; natillas; queso; queso fresco; queso rallado; queso lonchas; queso curado; requesón;
pan; pan de molde; pan tostado; picos; tortitas; bollería; magdalenas; croissant; galletas; cereales; avena; muesli; chocolate; cacao;
cafe; cafe capsulas; cafe soluble; te; infusion; azucar; edulcorante; miel; mermelada; crema de cacao;
aceite; aceite de oliva; aceite girasol; vinagre; sal; especias; pimienta; oregano; caldo; sopa; pure; crema de verduras;
arroz; pasta; macarrones; espaguetis; fideos; lasaña; harina; levadura; legumbres; garbanzos; lentejas; alubias;
tomate frito; tomate triturado; ketchup; mayonesa; mostaza; salsa; atun; sardinas; mejillones; berberechos; conservas pescado;
conservas verdura; maiz; pimientos; esparragos; aceitunas; pepinillos; encurtidos; frutos secos; almendras; nueces; cacahuetes; pipas;
patatas fritas; snacks; palomitas; golosinas; turron; polvorones;
pollo; pechuga pollo; muslos pollo; pavo; cerdo; lomo; costillas; ternera; carne picada; hamburguesa; salchichas; albondigas;
jamon serrano; jamon cocido; chorizo; salchichon; fuet; lomo embuchado; bacon; mortadela; pate; sobrasada;
pescado; salmon; merluza; bacalao; atun fresco; gambas; langostinos; calamares; surimi; pescado congelado;
fruta; platano; manzana; naranja; mandarina; pera; uva; fresas; limon; kiwi; melon; sandia; piña; aguacate;
verdura; tomate; lechuga; ensalada; cebolla; ajo; patata; zanahoria; calabacin; pimiento; pepino; brocoli; espinacas; champiñon; setas;
congelados; verduras congeladas; patatas congeladas; pizza; helado; croquetas; empanadillas; lasaña congelada; platos preparados; tortilla; gazpacho; hummus;
agua; agua con gas; refresco; cola; naranja refresco; limon refresco; tonica; bebida isotonica; bebida energetica; zumo; zumo naranja; batido; horchata;
cerveza; cerveza sin alcohol; vino tinto; vino blanco; vino rosado; cava; sidra; sangria; licor; ginebra; ron; whisky; vermut;
detergente; suavizante; lejia; lavavajillas; friegasuelos; limpiador; multiusos; limpiacristales; quitagrasas; estropajo; bayeta; guantes;
papel higienico; papel cocina; servilletas; pañuelos; bolsas basura; papel aluminio; film; pilas; ambientador; insecticida;
gel; champu; acondicionador; jabon manos; desodorante; pasta dientes; cepillo dientes; enjuague bucal; crema; protector solar; maquinilla; espuma afeitar;
compresas; tampones; salvaslip; toallitas; pañales; colonia; algodon; bastoncillos; maquillaje;
comida perro; comida gato; arena gato; snacks mascotas; bebe; papilla; leche infantil
"""


def queries() -> list[str]:
    return [q.strip() for q in QUERIES_ES.replace("\n", " ").split(";") if q.strip()]
