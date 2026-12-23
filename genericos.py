"""Productos genéricos de la lista de la compra ("leche entera", "huevos", "arroz") y cómo reconocerlos en cada cadena.

El usuario escribe lo que necesita sin marcas y la web elige el más barato en cada súper. Aquí se decide qué productos
valen para cada genérico; la web solo compara precios.

Cada fila de GRUPOS es:  nombre | cantidad normal | incluye | excluye | también se dice | opciones

- el dibujo del principio tiene que ser de los antiguos (Emoji 12 o menos): Windows 10 pinta los nuevos como un cuadradito.
- cantidad: lo que se compra normalmente ("1 l", "500 g", "12 ud"). Detrás de ";" cómo se enseña si no es en kilos o litros
  ("0.2 kg;1 barra/barras", "6 ud;6 huevos/huevos;x2" = se empieza con 2 medias docenas). "env" = se cuenta por envases.
- incluye: todas las palabras deben estar en el nombre. "^x" = el nombre empieza por x; "a/b" = vale cualquiera; "x=" = palabra
  completa (sin "=", "huevo" vale para "huevos"); "a_b" = seguidas; "||" separa reglas alternativas.
- excluye: si aparece alguna, no es ese producto.
- opciones: pz=0.2 (kilos de una pieza, para cadenas que venden por unidades), peso (se vende al peso: el coste es
  proporcional), min/max (tamaño de envase aceptado), frio (solo congelado), nofrio (nunca congelado).

Antes de comparar, a los nombres se les quita la marca, los acentos y "de", "del", "la"…, y se traducen del catalán.
"""
from __future__ import annotations

import re
from statistics import median

GRUPOS: dict[str, str] = {
"🥛 Lácteos y huevos": """
🥛 Leche entera | 1 l | ^leche entera | LECHE sin_lactosa fresca | leche; leche normal; brik de leche; carton de leche
🥛 Leche semidesnatada | 1 l | ^leche semidesnatada | LECHE sin_lactosa fresca | leche semi
🥛 Leche desnatada | 1 l | ^leche desnatada | LECHE sin_lactosa fresca | leche desnata; leche sin grasa
🥛 Leche sin lactosa | 1 l | ^leche sin_lactosa || ^sin_lactosa semidesnatada/entera/desnatada | LECHE fresca | leche semidesnatada sin lactosa; leche entera sin lactosa; leche desnatada sin lactosa
🥛 Leche fresca | 1 l | ^leche fresca | LECHE | leche fresca entera; leche fresca semidesnatada
🌾 Bebida de avena | 1 l | ^bebida/^leche avena | barrita copos chocolate cacao cafe galleta infantil barista proteina | leche de avena
🌱 Bebida de soja | 1 l | ^bebida/^leche soja | chocolate cacao cafe vainilla infantil proteina salsa avena almendra | leche de soja
🌰 Bebida de almendras | 1 l | ^bebida/^leche almendra | chocolate cacao cafe infantil corporal avena soja | leche de almendras; leche de almendra
🍫 Batido de chocolate | 1 l | ^batido chocolate/cacao || ^cacaolat | proteina polvo soja vegetal soluble helado sustitutiv saciante | cacaolat; batido de cacao; batidos de chocolate
🥚 Huevos | 6 ud;6 huevos/huevos;x2 | ^huevo | codorniz cocid hilad chocolate sorpresa clara liquid kinder pascua rellen duro batid pasteuriz revuelto frito plancha juguete | huevos l; huevos m; docena de huevos; cartón de huevos | max=36
🥚 Huevos camperos | 6 ud;6 huevos/huevos;x2 | ^huevo camper/libertad/ecologic/pica_terra/aire_libre/tierra | codorniz cocid chocolate | huevos ecológicos; huevos de corral | max=36
🥣 Yogur natural | 0.44 kg;4 yogures/yogures | ^yogur natural | liquido beber soja cabra oveja coco proteina fresa limon sabor bifidus skyr infantil fruta avena miel azucar edulcorad vainilla grieg 0% | yogures naturales; yogur; yogures
🥣 Yogur natural azucarado | 0.44 kg;4 yogures/yogures | ^yogur natural azucar/edulcorad | liquido beber soja cabra coco proteina fresa bifidus skyr yogomix 0%_mg grieg sin_azucar | yogur con azúcar; yogur azucarado
🍓 Yogur de sabores | 0.44 kg;4 yogures/yogures | ^yogur sabor/fresa/limon/platano/macedonia/coco/fruta | liquido beber desnatad soja proteina infantil danonino 0% kefir yogomix vegetal cabra grieg | yogures de sabores; yogur de fresa; yogures de fresa; yogur de limón; yogur de frutas
🥣 Yogur griego | 0.44 kg;4 yogures/yogures | ^yogur/^griego griego/^griego/grieg= | liquido beber soja coco proteina fresa limon stracciatel miel mango melocoton manzana frutos fruta dulce_leche sabor bosque alpro vegetal pasion | yogur griego natural; yogures griegos
🥣 Yogur desnatado 0% | 0.44 kg;4 yogures/yogures | ^yogur desnatad/0% | liquido beber soja proteina infantil skyr vegetal grieg | yogur 0%; yogur desnatado; yogures desnatados
🥤 Yogur líquido | 0.7 l | ^yogur liquido/beber/bebible | infantil danonino bebedino soja vegetal colesterol | yogur bebible; yogur para beber
🥣 Bífidus | 0.44 kg;4 yogures/yogures | ^bifidus/^activia || ^yogur bifidus || ^leche_fermentada bifidus | liquido beber | bifidus natural; activia; actibi
🥣 Kéfir | 0.4 kg | kefir | champu crema_facial agua beber liquido fresa mango arandano frutos | kefir natural
🍮 Natillas | 0.44 kg;4 natillas/natillas | ^natilla | sobre polvo preparado proteina vegetal soja infantil | natillas de vainilla; natillas de chocolate
🍮 Flan | 0.4 kg;4 flanes/flanes | ^flan= huevo/vainilla/caramelo/queso/cafe/coco || ^flan=/^flanes= | sobre polvo preparado mandarin cartuchos vegetal royal helado | flanes; flan de huevo; flan de vainilla
🍚 Arroz con leche | 0.4 kg | ^arroz_con_leche | avena |
🍫 Mousse de chocolate | 0.2 kg | ^mousse chocolate || ^copa chocolate | pato foie proteina gato | copa de chocolate; mousse
🍮 Gelatina | 0.4 kg | ^gelatina | hoja lamina neutra polvo sobre capilar bano gato perro | gelatinas| min=0.3
🧈 Mantequilla | 0.25 kg | ^mantequilla | cacahuete almendra cacao corporal ajo karite pescado galleta sabor popcorn trufa hierbas light | mantequilla sin sal; mantequilla con sal
🧈 Margarina | 0.4 kg | ^margarina | horno |
🥛 Nata para cocinar | 0.2 l | ^nata cocina | montar vegetal soja avena sin_lactosa spray | nata liquida; nata; crema de leche; nata cocina | max=1.2
🥛 Nata para montar | 0.2 l | ^nata montar || ^nata 35% | vegetal soja spray sin_lactosa postre | nata montada
🥛 Leche condensada | 0.35 kg | ^leche condensada || condensada lechera | desnatad sin_lactosa | la lechera
""",
"🧀 Quesos": """
🧀 Queso rallado | 0.2 kg | ^queso rallado || ^mezcla queso rallado || ^mozzarella rallad || ^emmental rallado | parmesano padano reggiano sin_lactosa vegan pan polvo | queso para gratinar; queso rallado 4 quesos; mozzarella rallada; queso para pizza
🧀 Queso en lonchas | 0.2 kg | ^queso loncha || ^loncha queso || ^gouda/^edam/^havarti/^emmental/^maasdam loncha | fundido sandwich vegan sin_lactosa cabra oveja jamon pavo trufa salmon curado brie provolone cheddar mozzarella parmesano ahumado | lonchas de queso; queso gouda; queso edam; queso havarti; queso
🧀 Queso fundido para sándwich | 0.2 kg | ^queso loncha fundid/sandwich || ^tranchete/^tranchet || ^loncha fundid/sandwich | vegan porcion | tranchetes; queso en tranchetes; lonchas de queso fundido; queso para sandwich
🧀 Quesitos en porciones | 0.2 kg | ^queso porcion || ^quesito/^porcion queso/^quesito || ^quesito | babybel palito vegan mini emmental brie semicurado | quesitos; el caserio
🧀 Queso fresco | 0.25 kg | ^queso fresco burgos/tierno/vaca/natural || ^queso_burgos || ^queso_fresco | batid rallad untar cabra mascarpone mozzarella mato ricotta feta skyr cottage mini proteina | queso de burgos; queso fresco burgos
🥣 Queso fresco batido | 0.5 kg | ^queso batid || ^skyr batid | untar | queso batido
🧀 Queso para untar | 0.25 kg | ^queso untar/crema || ^crema_queso || ^philadelphia | cabra azul salmon hierba sin_lactosa ajo pimiento camembert roquefort trufa cebolla light dulce cheddar batid mousse loncha | queso crema; philadelphia; queso philadelphia; crema de queso; queso de untar
🧀 Mozzarella fresca | 0.125 kg | ^mozzarella || ^queso mozzarella | rallad pizza palito empanad loncha barrita pan tomate stick taco | mozzarella; mozzarella de bufala
🧀 Queso tierno | 0.3 kg | ^queso tierno | loncha rallad fresco burgos cabra oveja sin_lactosa cunita trufa | cuña de queso tierno | peso
🧀 Queso semicurado | 0.3 kg | ^queso semicurado/semidesnatada | loncha rallad cabra oveja sin_lactosa trufa fresco batid untar mahon porcion rie | queso semi | peso
🧀 Queso curado | 0.3 kg | ^queso curado= || ^queso viejo= || ^queso manchego | loncha rallad cheddar trufa polvo dados taco aceite crema snack | queso manchego; queso viejo; cuña de queso | peso
🧀 Queso de cabra | 0.18 kg | ^queso/^rulo cabra | loncha untar rallad fresco semicurado curado tierno pina arandano ensalada pizza crema philadelph | rulo de cabra; queso de cabra rulo | peso
🧀 Parmesano | 0.15 kg | ^queso/^parmesano/^grana/^parmigiano/^cuna parmesano/grana_padano/parmigiano/reggiano | salsa pasta pizza snack galleta pate patata ravioli tortellini mezzelune garofalo jamon tarta | queso parmesano; grana padano; queso parmesano rallado | peso
🧀 Queso feta | 0.18 kg | ^feta/^queso feta | ensalada pizza empanad | feta | peso
🧀 Queso brie | 0.2 kg | ^queso/^brie brie | loncha pizza trufa empanad pan rellen cabra | brie | peso
🧀 Requesón o mató | 0.2 kg | ^requeson || ^mato= || ^queso mato=/requeson/ricotta || ^ricotta | ravioli tortellini pasta pizza | requesón; mató; ricotta
""",
"🥖 Pan y bollería": """
🥖 Barra de pan | 0.2 kg;1 barra/barras | ^barra_pan || ^barra tradicional/pueblo/rustic/payes || ^baguette || ^pan_barra || ^pan_espiga | mini= baguetin helado gluten integral cereal chocolate turron pipas aceituna labial ajo tostad bocadillo jamon proteic | pan; pan de barra; baguette; barra | max=0.9
🥖 Pan de pueblo | 0.4 kg;1 pan/panes | ^pan=/^hogaza/^barra pueblo/payes/pages/hogaza/rustic/candeal/gallego/^hogaza | molde gluten aceituna nuez pasa tostad bocadillo rallad mini= congelad #frio | hogaza; pan de payés; pan rústico | min=0.3 max=1.6
🍞 Pan de molde | 0.43 kg;1 paquete/paquetes | ^pan_molde || ^pan_sandwich || ^pan= bimbo familiar || ^pan= maestra clasic | integral cereal semilla centeno gluten brioche espelta avena masa_madre mini= tostad leche multicereal sin_corteza proteina 0% pueblo rustic | pan bimbo; pan de sandwich; pan blanco
🍞 Pan de molde integral | 0.43 kg;1 paquete/paquetes | ^pan_molde integral || ^pan= maestra integral || ^pan= integral molde || ^maestra integral | gluten brioche mini= tostad leche sin_corteza proteina | pan integral
🍞 Pan de molde sin corteza | 0.43 kg;1 paquete/paquetes | ^pan_molde sin_corteza || ^pan= sin_corteza | integral gluten | pan sin corteza
🍔 Pan de hamburguesa | 4 ud;4 panes/panes | ^pan=/^panecillo/^maxi_pan hamburguesa/burger | mini= gluten perrito | pan para hamburguesa; panes de hamburguesa | pz=0.07
🌭 Pan de perrito | 4 ud;4 panes/panes | ^pan=/^panecillo perrito/hot_dog/hotdog/frankfurt | mini= gluten hamburguesa | pan de hot dog; pan para perritos | pz=0.06
🌯 Tortillas de trigo | 0.3 kg;1 paquete/paquetes | ^tortilla/^wrap/^fajita trigo/wrap/fajita/burrito/mexican/mejican || ^wrap/^fajita | patata chips queso nacho francesa kit salsa pollo pavo condimento ensalada texas cesar gluten | fajitas; wraps; tortillas mexicanas; tortillas para fajitas
🍞 Pan tostado | 0.27 kg | ^pan_tostado || ^biscote/^biscotte || ^tostada pan/tradicional/integral/trigo || ^pan= biscotte | tomate mini= mantequilla francesa redond frutos arandano ajo | biscotes; tostadas
🥨 Picos y colines | 0.2 kg | ^pico=/^picos= || ^colin/^colines || ^rosquilleta || ^regana | loro pala maiz glut schar | picos; colines; rosquilletas; regañás
🍞 Pan rallado | 0.5 kg | ^pan_rallado | ajo panko gluten casero |
🧁 Magdalenas | 0.35 kg;1 bolsa/bolsas | ^magdalena | chocolate integral rellen gluten pepita sin_azucar light | magdalena; muffins
🥐 Cruasanes | 0.25 kg | ^croissant/^cruasan/^cruasane/^mini_croissant/^mini_cruasan | chocolate cacao rellen jamon queso sandwich nutella nocilla gluten crema almendra salado pistacho frutos parmesano | croissants; cruasán; croissant
🍩 Donuts | 0.2 kg | ^donut/^berlina/^dot= || ^rosquilla glase | gluten mini_popcorn | rosquillas; berlinas
🍰 Bizcocho | 0.35 kg | ^bizcocho | borracho soletilla harina preparado polvo gluten proteina capas plancha rellen stollen navidad | bizcochos
🍪 Galletas María | 0.8 kg | ^galleta maria || ^maria= | chocolate gluten integral 0% rellen infantil bebe sin_azucar cereales nata avena | galletas maria; galletas; galletas maría dorada
🍪 Galletas digestive | 0.4 kg | ^galleta digestive || ^digestive | chocolate gluten sin_azucar avena naranja | digestive
🍪 Galletas saladas | 0.25 kg | ^cracker || ^galleta salad/cracker || ^crackers | gluten queso_untar perro gato | crackers; galletitas saladas
🍪 Galletas de avena | 0.3 kg | ^galleta avena | gluten choco cacao pepitas infantil bebe manzana | galletas de avena integrales
🍪 Galletas de chocolate | 0.25 kg | ^galleta chocolate/cacao/chocolateada/rellenas_cacao/pepitas | gluten infantil proteina 0% sin_azucar helado barrita | galletas con chocolate; galletas tipo oreo; galletas de cacao; galletas príncipe; cookies
""",
"🍝 Arroz, pasta y legumbres": """
🍚 Arroz | 1 kg | ^arroz | leche integral basmati largo cocid microondas delicia congelad risotto arborio carnaroli salvaje inflad sushi bomba negro con= para= vaporizad tres jazmin vasito rojo harina bebida noodle fideo salto marinera campestre thai tortita verdura pollo pescado gluten caldo paella_ secreto #frio | arroz redondo; arroz blanco
🍚 Arroz largo | 1 kg | ^arroz largo/vaporizad | leche integral basmati cocid microondas vasito gluten salvaje #frio | arroz vaporizado
🍚 Arroz basmati | 1 kg | ^arroz basmati | integral cocid microondas vasito pollo #frio | basmati
🍚 Arroz integral | 1 kg | ^arroz integral | cocid microondas vasito basmati tortita quinoa bebida #frio |
🍚 Arroz bomba | 1 kg | ^arroz bomba | cocid microondas | arroz para paella
🍝 Macarrones | 0.5 kg | ^macarron || ^pasta macarron || ^pluma/^penne || ^pasta pluma/penne | gluten integral queso salsa bolonesa boloñesa carbonara fresc cocinad lenteja guisante tomate carne atun vegetal plato #frio listo microondas | pasta; penne; plumas
🍝 Espaguetis | 0.5 kg | ^espagueti/^spaghetti || ^pasta espagueti/spaghetti | gluten integral salsa bolonesa carbonara fresc cocinad konjac calabacin lenteja negro marisco #frio nero spaghettini maiz | espagueti; spaghetti
🍝 Hélices de pasta | 0.5 kg | ^helice/^espiral/^fusilli/^tornillo/^lazo || ^pasta helice/espiral/fusilli/lazo | gluten integral fresc lenteja guisante ensalada queso #frio lunghi vegetales cacao chocolate hojaldre arruabarrena | espirales; fusilli; lazos; hélices
🍝 Pasta integral | 0.5 kg | ^macarron/^espagueti/^spaghetti/^helice/^espiral/^pasta/^fideo/^pluma integral | gluten fresc salsa #frio | macarrones integrales; espaguetis integrales
🍜 Fideos | 0.25 kg | ^fideo | arroz chino yakisoba noodle soja gluten chocolate azucar vahine cacao salto pollo udon ramen instantane marisco listisimo gamba con= | fideos finos; fideos gruesos
🍝 Pasta fresca rellena | 0.25 kg | ^ravioli/^tortellini/^tortelloni/^raviolon/^raviole || ^pasta_fresca rellen/ravioli/tortellini | lata salsa #frio seca | ravioli; tortellini; pasta fresca; raviolis
🍝 Placas de lasaña | 0.2 kg | ^placa lasana || ^lasana placa/lamina || ^pasta lasana | bolonesa carne verdura atun congelad #frio gluten receta | lasaña placas; placas para lasaña | max=0.6
🍝 Placas de canelones | 0.08 kg;1 paquete/paquetes | ^canelon placa/precocid || ^placa canelon | carne atun espinaca bechamel #frio | canelones placas; canelones para rellenar
🍚 Cuscús | 0.5 kg | ^cuscus/^couscous/^cous_cous | ensalada microondas vasito pollo verdura cocid plato | couscous; cous cous
🌾 Quinoa | 0.25 kg | ^quinoa | vasito microondas cocid ensalada hamburguesa bebida galleta verdura listisimo | quinua
🟤 Lentejas secas | 1 kg | ^lenteja | cocid bote guiso rioj verdura lata pasta chorizo estofad plato microondas ensalada frasco casera jardinera arroz tarro lista receta natural_ listo | lentejas| min=0.45
🟤 Lentejas cocidas | 0.4 kg | ^lenteja cocid/bote/frasco/tarro | chorizo verdura estofad guiso ensalada rioj arroz | lentejas de bote | max=1
🟡 Garbanzos secos | 1 kg | ^garbanzo | cocid bote guiso espinaca lata estofad plato microondas ensalada frasco harina frito snack tostad cocido_ callos tarro receta listo | garbanzos| min=0.45
🟡 Garbanzos cocidos | 0.4 kg | ^garbanzo cocid/bote/frasco/tarro | espinaca bacalao estofad guiso ensalada callos | garbanzos de bote | max=1
⚪ Alubias secas | 1 kg | ^alubia/^judia_blanca/^judia_pinta/^faba=/^fabes | cocid bote guiso lata estofad plato frasco almeja tomate verde chorizo tarro receta listo | alubias; judías blancas; judías pintas; fabes| min=0.45
⚪ Alubias cocidas | 0.4 kg | ^alubia cocid/bote/frasco/tarro || ^judia_blanca cocid/bote/frasco || ^judia blanca cocid | chorizo estofad guiso almeja tomate | alubias de bote; judías blancas cocidas; judías cocidas | max=1
""",
"🥫 Aceites, salsas y conservas": """
🏺 Aceite de oliva | 1 l | ^aceite oliva | virgen orujo corporal spray atun trufa limon ajo bebe masaje girasol aroma guindilla monodosis | aceite; aceite de oliva suave; aceite de oliva intenso
🏺 Aceite de oliva virgen extra | 1 l | ^aceite virgen extra || ^aove | spray coco aguacate ajo trufa guindilla albahaca limon monodosis linaza sesamo girasol aroma romero naranja nuez | aove; aceite virgen extra; aceite de oliva virgen
🌻 Aceite de girasol | 1 l | ^aceite girasol | spray oliva coco | aceite gira sol
🍶 Vinagre | 1 l | ^vinagre | limpieza balsamico modena jerez manzana arroz limpia cava frambuesa crema sidra spray reduccion_ multiuso desincrust umeboshi | vinagre de vino; vinagre blanco
🍶 Vinagre balsámico | 0.25 l | ^vinagre balsamico/modena || ^aceto || ^balsamico | crema limpieza spray | vinagre de módena; balsámico
🧂 Sal | 1 kg | ^sal= | gorda maldon escama rosa himalaya ajo perejil apio hierba lavavajilla fruta carne parrilla sodio bano horno humo negra ahumad especia sin_sal gruesa molinillo frutas limon lava ibicenca finish | sal fina; sal de mesa
🍅 Tomate frito | 0.35 kg | ^tomate frito | cebolla albahaca sin_azucar ajo picante ecolog setas receta artesan | salsa de tomate; tomate frito brik
🍅 Tomate triturado | 0.4 kg | ^tomate triturad || ^tomate natural triturad | pina concentrad | tomate natural triturado
🍅 Tomate natural en conserva | 0.4 kg | ^tomate natural/entero/pelado pelado/entero/pera || ^tomate_natural | triturad ensalada fresco rallad frito zumo | tomate pelado; tomate entero pelado; tomate en lata | max=1
🥫 Atún en aceite | 0.2 kg | ^atun aceite/claro/girasol/oliva || ^atun_claro | natural escabeche tomate ensalada pate pizza fresco rodaja empanad lomo gato mojama ahumad loncha ventresca pimiento limon plancha filete_ medallon isotonic #frio | atún; latas de atún; atún claro; atún en lata
🥫 Atún al natural | 0.16 kg | ^atun natural | ensalada tomate gato |
🐟 Sardinas en lata | 0.09 kg;1 lata/latas | ^sardin aceite/tomate/escabeche/picant/oliva/girasol/lata || ^sardinilla | fresca ahumad congelad anchoad #frio | sardinas; sardinillas
🦪 Mejillones en escabeche | 0.11 kg;1 lata/latas | ^mejillon escabeche | fresco vivo pate | mejillones en lata; mejillones de lata
🐚 Berberechos | 0.11 kg;1 lata/latas | ^berberecho | vivo fresco #frio | berberechos al natural
🐟 Anchoas | 0.05 kg;1 lata/latas | ^anchoa/^filete_anchoa/^filete/^anchoa anchoa/^anchoa | pate salsa aceituna pasta rellen crema | anchoas en aceite; filetes de anchoa
🐟 Bonito del norte | 0.11 kg | ^bonito | rodaja fresco lomo tataki pate #frio ensalada seco | bonito
🟢 Aceitunas rellenas | 0.15 kg | ^aceituna rellen | gazpacha | aceitunas rellenas de anchoa; olivas; aceitunas
⚫ Aceitunas negras | 0.15 kg | ^aceituna negra | pate rodaja | olivas negras; aceitunas negras sin hueso
🟢 Aceitunas verdes | 0.15 kg | ^aceituna manzanilla/verde/hueso/arbequina/campo/gordal/gazpach | rellen negra pate pimiento_ neg= | aceitunas sin hueso; aceitunas con hueso; olivas verdes; aceitunas arbequinas
🥒 Pepinillos | 0.2 kg | ^pepinillo | relish salsa | pepinillos en vinagre; variantes
🌽 Maíz dulce | 0.28 kg | ^maiz dulce/grano || ^maiz= | mazorca palomita tortita harina frito tostad snack almidon pan chocolate cereal gusanito kikos #frio molido gofio | maíz; maíz en lata; maiz de lata
🥫 Espárragos blancos | 0.2 kg | ^esparrago blanco || ^esparrago extra/grueso/yema/entero/corto/muy/tallo/mediano | verde triguero #frio crema | espárragos; espárragos en lata; espárragos en conserva
🌶️ Pimientos del piquillo | 0.18 kg | ^pimiento piquillo || ^piquillo | rellen crema bacalao | piquillos
🍄 Champiñones en lata | 0.18 kg | ^champinon lata/laminad/bote/conserva/entero | fresco bandeja limpio ajillo #frio cortado_ portobello blanco | champiñón laminado; setas en conserva | max=0.5
🍍 Piña en su jugo | 0.23 kg | ^pina jugo/rodaja/lata/trocead/almibar/conserva | fresca natural_ zumo cortada bandeja yogur | piña en lata; piña en conserva | max=1
🍑 Melocotón en almíbar | 0.42 kg | ^melocoton almibar/lata/mitade/jugo/conserva | zumo yogur | melocotón en lata | max=1.2
🥣 Mayonesa | 0.43 kg | ^mayonesa/^mahonesa/^salsa_fina/^salsa_mayonesa/^salsa_mahonesa | light ligera sin_huevo trufa ajo vegan atun chipotle 0% picante kimchi lima sriracha alioli sobre queso | mahonesa; salsa fina
🍅 Kétchup | 0.5 kg | ^ketchup/^catsup | zero light sin_azucar picant curry 0% ecolog jalapeno | ketchup
🌭 Mostaza | 0.25 kg | ^mostaza | antigua miel grano polvo dijon |
🧄 Alioli | 0.18 kg | ^alioli/^ajoaceite/^all_i_oli/^salsa_alioli | atun gamba patata mejillon | allioli; ajoaceite
🥢 Salsa de soja | 0.15 l | ^salsa_soja || ^soja salsa | teriyaki dulce sin_gluten | soja; salsa soja
🍖 Salsa barbacoa | 0.3 kg | ^salsa barbacoa || ^barbacoa salsa || ^salsa bbq | costilla patata carbon | barbacoa salsa
🌿 Pesto | 0.18 kg | ^pesto/^salsa_pesto || ^salsa pesto | rojo rosso pizza ravioli atun tomate | salsa pesto; pesto verde
🥛 Bechamel | 0.2 l | ^bechamel/^salsa_bechamel | croqueta preparado polvo sobre lasana | besamel; salsa bechamel
🍲 Caldo de pollo | 1 l | ^caldo pollo/ave | pastilla cubito polvo sobre concentrad gluten fideo sin_sal deshidrat | caldo; caldo de pollo brik
🍲 Caldo de verduras | 1 l | ^caldo verdura | pastilla cubito polvo sobre concentrad pollo sin_sal | caldo vegetal
🍲 Caldo de pescado | 1 l | ^caldo pescado/marisco || ^fumet | pastilla cubito polvo sobre concentrad | fumet; caldo para paella
🧊 Pastillas de caldo | 12 ud;12 pastillas/pastillas | ^caldo pastilla/cubito || ^pastilla/^cubito caldo || ^avecrem | bajo_sal | avecrem; cubitos de caldo | pz=0.01
🥣 Gazpacho | 1 l | ^gazpacho | sandia mango remolacha fresa | gazpacho andaluz |
🥣 Salmorejo | 1 l | ^salmorejo | |
🥣 Crema de verduras | 0.5 l | ^crema verdura/calabacin/calabaza/puerro/esparrago/champinon/zanahoria | sobre polvo manos facial bebe untar cacao pan pollo | crema de calabacín; crema de calabaza; puré de verduras
🍲 Sopa de sobre | 0.07 kg;1 sobre/sobres | ^sopa sobre/fideo/pollo/ave/estrella/cocido/marisco/cebolla | brik liquid fresca plato noodle ramen vaso miso | sopa; sopa de fideos | max=0.2
""",
"🍪 Desayuno, dulces y básicos": """
🌾 Harina de trigo | 1 kg | ^harina trigo || ^harina | integral fuerza reposter bizcocho maiz garbanzo arroz avena centeno espelta rebozar gluten tempura almendra pan= pizza freir fina_ algarroba coco sarraceno buñuelo bunuelo croqueta leudante fritura | harina
🌾 Harina de fuerza | 1 kg | ^harina fuerza || ^harina panificable | gluten integral |
🌽 Maicena | 0.4 kg | ^maizena/^maicena || ^almidon maiz || ^harina fina maiz | express salsa | maizena; almidón de maíz; harina de maíz
🍚 Azúcar | 1 kg | ^azucar | moreno glas vainill avainillad cana panela stevia terron sobre coco invertido integral sin_azucar abedul flor_ glac | azúcar blanco
🟤 Azúcar moreno | 1 kg | ^azucar moreno/cana/integral || ^panela | glas avainillad sobre | panela; azúcar de caña
🧁 Levadura | 0.06 kg;1 caja/cajas | ^levadura || ^gasificante || ^impulsor gasificante | cerveza nutricional pienso desactivad copos fresca prensada panaderia | levadura en polvo; levadura royal
🧁 Levadura fresca | 0.05 kg;1 cubo/cubos | ^levadura fresca/prensada | cerveza | levadura de panadero
🍯 Miel | 0.5 kg | ^miel= | mostaza cana gel champu crema nuez jalea caramelo galleta cereales pipas queso sirope | miel de flores; miel mil flores
🍓 Mermelada | 0.33 kg | ^mermelada/^confitura | 0% light diet tomate pimiento cebolla monodosis porcion mini bebe | mermelada de fresa; mermelada de melocotón; confitura; mermelada de albaricoque
🍫 Cacao soluble | 0.7 kg | ^cacao soluble/instantaneo/polvo || ^cola_cao/^colacao || ^nesquik || ^cacao_soluble | puro 0% sin_azucar light crema avellana barrita labial galleta cereal batido 100% desgrasad copos taza | cola cao; colacao; nesquik; cacao en polvo; cacao
🍫 Crema de cacao | 0.35 kg | ^crema cacao/avellana || ^nocilla || ^nutella | manos corporal 0% sin_azucar proteina licor orujo barrita galleta snack croissant crepe churro | nocilla; nutella; crema de avellanas
☕ Café molido | 0.25 kg | ^cafe molido/molida || ^cafe mezcla/natural/torrefacto | descafeinad capsula soluble grano monodosis leche bombon cortado frio capuccino latte sobres | café; café molido mezcla; café natural
☕ Café molido descafeinado | 0.25 kg | ^cafe molido descafeinad || ^cafe descafeinad mezcla/natural || ^descafeinado molido | capsula soluble grano monodosis leche sobres | café descafeinado
☕ Café en cápsulas | 10 ud;10 cápsulas/cápsulas;x2 | ^cafe capsula || ^capsula cafe || ^capsula espresso/ristretto/intenso/lungo/fuerte | dolce_gusto descafeinad leche cortado chocolate tassimo infusion latte capuccino cappuccino monodosis te= macchiato mocha capuchino | cápsulas de café; cápsulas nespresso; capsulas | min=8
☕ Cápsulas Dolce Gusto | 12 ud;12 cápsulas/cápsulas | dolce_gusto || ^cafe monodosis leche/cortado/espresso | descafeinad chocolate te= | dolce gusto | min=8
☕ Café soluble | 0.18 kg | ^cafe soluble/instantaneo || ^nescafe classic | descafeinad leche capuccino latte cappuccino caramelo vainilla sobres 3_en_1 2_en_1 | nescafé; nescafe
☕ Café en grano | 0.5 kg | ^cafe grano | descafeinad chocolate |
🍵 Manzanilla | 20 ud;20 bolsitas/bolsitas | manzanilla ^infusion/^manzanilla/^te= | anis_ champu gel crema infantil vino aceituna bebe locion intimo miel_ senorita fina 75_cl sanlucar solear pasada | manzanilla infusión; infusión de manzanilla; infusiones | pz=0.0013
🍵 Té verde | 20 ud;20 bolsitas/bolsitas | ^te= verde || ^infusion te= verde | menta frio bebida champu gel crema limon jengibre refresco lata matcha frutos granel hojas | te verde | pz=0.0016
🍵 Té negro | 20 ud;20 bolsitas/bolsitas | ^te= negro/breakfast || ^infusion te= negro | frio bebida limon refresco canela vainilla frutos naranja rojo | te negro; té | pz=0.0018
🍵 Poleo menta | 20 ud;20 bolsitas/bolsitas | poleo | gel champu | infusión de poleo; menta poleo | pz=0.0014
🥣 Cereales de maíz | 0.5 kg | corn_flakes/copos_maiz || ^cereal maiz/corn | chocolate miel barrita gluten azucarad rellen cacao avellana | corn flakes; cereales; copos de maíz
🥣 Cereales de chocolate | 0.4 kg | ^cereal chocolate/cacao/chocolateados || ^copos chocolate/cacao || ^bolita cacao/chocolate || chocapic/choco_krispies/chocos= | barrita galleta yogur soluble polvo gluten relleno tableta | chocapic; choco krispies; cereales chocapic
🥣 Cereales integrales | 0.4 kg | ^cereal integral/fibra/linea/fitness/arroz_trigo/bienestar || ^copos arroz trigo || special_k/fitness/all_bran | barrita chocolate gluten galleta fresa leche frutos | special k; cereales fitness; cereales sin azúcar
🥣 Muesli | 0.5 kg | ^muesli/^granola | barrita yogur chocolate gluten proteina | granola
🥣 Copos de avena | 0.5 kg | ^copos avena || ^avena copos || ^avena= | bebida galleta barrita pan crema gel jabon salvado harina infantil chocolate gluten preparado porridge tortita leche molida cocid cuit | avena; avena en copos
🍘 Tortitas de arroz o maíz | 0.12 kg | ^tortita arroz/maiz | chocolate yogur mini= queso caramelo lenteja infantil | tortitas de arroz; tortitas de maíz; tortitas
🍫 Chocolate con leche | 0.15 kg;1 tableta/tabletas | ^chocolate_con_leche || ^chocolate leche | almendra avellana rellen galleta taza bombon chocolatina barrita polvo fundir postre blanco negro 0% sin_azucar inflad kinder huevo caramelo oreo nuez snack crujiente frutos turron mini= sticks cacahuete grageas praline yogur lentejas figura moneda lacasito pretzel | chocolate; tableta de chocolate | max=0.6
🍫 Chocolate negro | 0.1 kg;1 tableta/tabletas | ^chocolate negro | almendra avellana rellen galleta taza bombon barrita polvo fundir postre naranja menta nuez 0% sin_azucar caramelo frutos turron sal_ mini= frambuesa pistacho arandano cobertura reposteria | chocolate puro | max=0.6
🍫 Chocolate para fundir | 0.2 kg;1 tableta/tabletas | ^chocolate fundir/postre/cobertura/reposteria || ^cobertura chocolate | blanco leche_ sin_azucar pepitas liquid | chocolate para postres; chocolate de repostería | max=0.6
🍬 Turrón blando | 0.25 kg | ^turron blando/jijona | sin_azucar 0% helado cacahuete caramel chocolate coco yema nata trufa | turrón de jijona; turrón
🍬 Turrón duro | 0.25 kg | ^turron duro/alicante | sin_azucar 0% helado cacahuete caramel chocolate | turrón de alicante
🍬 Turrón de chocolate | 0.2 kg | ^turron chocolate | sin_azucar 0% helado licor |
🍫 Bombones | 0.2 kg;1 caja/cajas | ^bombon || ^caja bombon | helad licor sin_azucar menorquina donut lacasito | bombón; caja de bombones; bombones surtidos | nofrio
""",
"🧂 Especias": """
🌶️ Pimienta negra | 1 env;1 bote/botes | ^pimienta negra | rosa blanca salsa queso pate | pimienta; pimienta molida
🌶️ Pimentón dulce | 1 env;1 bote/botes | ^pimenton | picante chorizo | pimentón; pimentón de la vera
🌶️ Pimentón picante | 1 env;1 bote/botes | ^pimenton picante | | 
🌿 Orégano | 1 env;1 bote/botes | ^oregano | pizza queso | orégano seco
🟤 Canela | 1 env;1 bote/botes | ^canela | te= galleta azucar yogur | canela molida; canela en rama
🟤 Comino | 1 env;1 bote/botes | ^comino | queso | cominos; comino molido
🟡 Curry | 1 env;1 bote/botes | ^curry | salsa pollo pasta noodle lenteja garbanzo verdura | curry en polvo
🧄 Ajo en polvo | 1 env;1 bote/botes | ^ajo= polvo/molido/granulad | sal= | ajo molido; ajo granulado
🌿 Laurel | 1 env;1 bote/botes | ^laurel || ^hoja laurel | | hojas de laurel
🌿 Tomillo | 1 env;1 bote/botes | ^tomillo | | 
🌿 Romero | 1 env;1 bote/botes | ^romero | miel aceite | 
🟤 Nuez moscada | 1 env;1 bote/botes | ^nuez moscada | | 
🟡 Colorante o azafrán | 1 env;1 envase/envases | ^colorante alimenta || ^azafran || ^sazonador paella/amarillo | marisco verdura congelad caldo oetker | azafrán; colorante; colorante para paella
""",
"🥜 Aperitivos y frutos secos": """
🥔 Patatas fritas | 0.15 kg;1 bolsa/bolsas | ^patata_frita || ^patata frita/lisa/ondulad/churreria/chips/sal/clasica || ^patata lay || ^chips patata | congelad prefrit #frio horno jamon queso campesina barbacoa vinagre pimienta trufa tubo stick paja light limon huevo onion crema mostaza kebab boletus bravas york vegetales lima sin_sal jalap precocinad gajo microondas picante | patatas chips; patatas de bolsa; bolsa de patatas; patatas fritas de bolsa
🌽 Nachos | 0.2 kg | ^nacho/^tortilla_chips/^triangulo_maiz || ^aperitivo maiz nacho | salsa kit queso_ helado | nachos de maíz; doritos
🍿 Palomitas | 0.27 kg | ^palomita || ^maiz palomita | caramelo dulce chocolate maiz_para | palomitas para microondas; palomitas de maíz
🥜 Almendras | 0.2 kg | ^almendra | chocolate bebida turron harina molida laminad granillo crema leche helado aceite palito miel cruda_ lamina almendrado | almendras fritas; almendras tostadas
🌰 Nueces | 0.2 kg | ^nuez/^nuece | moscada macadamia chocolate pecana brasil cascara pan helado queso caramel | nueces peladas; nuez
🥜 Cacahuetes | 0.25 kg | ^cacahuete | chocolate crema miel cobertura mantequilla recubiert salsa picante caramel | cacahuetes fritos
🥜 Pistachos | 0.2 kg | ^pistacho | chocolate crema helado turron | pistacho
🥜 Anacardos | 0.15 kg | ^anacardo | chocolate crema pollo miel | anacardo
🌰 Avellanas | 0.15 kg | ^avellana | chocolate crema bebida helado molida | avellana
🌻 Pipas | 0.2 kg | ^pipa | calabaza helado pelada | pipas de girasol; pipas con sal
🥜 Mezcla de frutos secos | 0.2 kg | ^coctel/^mezcla/^mix fruto || ^coctel_frutos || ^frutos_secos || ^surtido fruto || ^mix/^cocktail/^coctel aperitivo/fruto | bosque chocolate ensalada zumo rojo #frio marisco gamba infusion yogur | frutos secos; cóctel de frutos secos
🍇 Pasas | 0.2 kg | ^pasa=/^pasas= || ^uva pasa | chocolate ron pan | uvas pasas
🌴 Dátiles | 0.2 kg | ^datil | bacon vinagre | dátil
🟣 Ciruelas pasas | 0.2 kg | ^ciruela pasa/seca/hueso/california || ^ciruela sin_hueso | mermelada zumo yogur | ciruelas pasas sin hueso
""",
"🍎 Fruta": """
🍌 Plátanos | 1 kg | ^platano/^banana | macho batido yogur pan papilla chips snack zumo deshidrat #frio | plátano; bananas; plátanos de canarias | pz=0.17 peso
🍎 Manzanas | 1 kg | ^manzana | asada compota zumo deshidrat chips pure cortada vinagre infusion sidra postre papilla bolsita | manzana; manzanas golden; manzanas rojas; manzana fuji | pz=0.2 peso
🍐 Peras | 1 kg | ^pera=/^peras= | almibar zumo compota gominola licor | pera; peras conferencia | pz=0.18 peso
🍊 Naranjas | 2 kg | ^naranja | refresco amarga confitad mermelada exprimid licor chocolate helado gajos deshidrat | naranja; naranjas de zumo; naranjas de mesa | pz=0.25 peso
🍊 Mandarinas | 1 kg | ^mandarina/^clementina | zumo almibar gajos licor | mandarina; clementinas | pz=0.1 peso
🍋 Limones | 0.5 kg | ^limon=/^limones= | zumo refresco exprimid limpia helado cerveza concentrad | limón; limon | pz=0.15 peso
🍇 Uvas | 0.5 kg | ^uva=/^uvas= | pasa mosto zumo lata pelada doce_ | uva; uva blanca; uvas blancas; uva sin semillas | peso
🥝 Kiwis | 0.5 kg | ^kiwi | zumo batido deshidrat amarillo_ | kiwi; kiwis verdes | pz=0.1 peso
🍓 Fresas | 0.4 kg | ^fresa=/^fresas=/^freson | #frio mermelada yogur batido zumo helado gominola deshidrat | fresones; fresón; fresa | peso
🔵 Arándanos | 0.125 kg | ^arandano | deshidrat seco mermelada zumo rojo #frio yogur | arándano | peso
🍇 Frambuesas | 0.125 kg | ^frambuesa | #frio mermelada yogur zumo | frambuesa | peso
🥑 Aguacates | 0.4 kg | ^aguacate | aceite guacamole untable crema mitades hamburguesa #frio | aguacate | pz=0.2 peso
🍍 Piña | 1.5 kg;1 piña/piñas | ^pina | rodaja trocead jugo almibar lata zumo colada deshidrat cortada pelada carpaccio refresco helado #frio troceada | piña natural; piña entera | pz=1.6 peso min=0.9
🍈 Melón | 2.5 kg;1 melón/melones | ^melon/^medio_melon | cortad trocead zumo rodaja jamon | melón piel de sapo | pz=2.8 peso
🍉 Sandía | 3 kg | ^sandia/^media_sandia | cortad zumo trocead helado gazpacho | sandia | pz=4 peso
🥭 Mango | 0.4 kg;1 mango/mangos | ^mango | zumo batido helado deshidrat trocead chutney salsa #frio yogur sorbete | mangos | pz=0.4 peso
🟠 Caquis | 0.5 kg | ^caqui/^kaki | zumo | kakis; kaki; caqui | pz=0.25 peso
🔴 Granada | 0.35 kg;1 granada/granadas | ^granada | zumo grano desgranada infusion | granadas | pz=0.35 peso
🍑 Melocotones | 1 kg | ^melocoton/^paraguayo | almibar zumo jugo yogur lata mitad mermelada nectar deshidrat celorrio vis condis_ postre extra_ almivar | melocotón; paraguayos | pz=0.17 peso
🍑 Nectarinas | 1 kg | ^nectarina | zumo | nectarina | pz=0.15 peso
🍒 Cerezas | 0.4 kg | ^cereza/^picota | almibar mermelada licor chocolate marrasquino yogur zumo confitad #frio | cereza; picotas | peso
🟣 Ciruelas | 0.5 kg | ^ciruela | pasa seca hueso california mermelada zumo borges almibar deshidrat sin_hueso pinyol sense | ciruela | pz=0.07 peso
""",
"🥬 Verdura y hortalizas": """
🍅 Tomates | 1 kg | ^tomate/^rama_tomate/^rama | frito triturad cherry seco rallad salsa ketchup zumo conserva pelado natural concentrad untar deshidrat trocead mermelada gazpacho sofrito tamizad rellen entero kumato anhel rosa mallorca sal= aliñad alinad lata receta albahaca ajo cebolla mini= | tomate; tomates de ensalada; tomates rama; tomate en rama; tomates pera | pz=0.14 peso
🍅 Tomates cherry | 0.25 kg | ^tomate cherry || ^cherry tomate | seco conserva lata confit | cherry; cherrys; tomatitos | peso
🥬 Lechuga | 1 ud;1 lechuga/lechugas | ^lechuga | cortad lavad hojas trocead pack_ | lechuga iceberg; lechuga romana; cogollos | pz=0.35
🥗 Ensalada en bolsa | 0.2 kg | ^ensalada mezcla/brote/gourmet/estaciones/canonigo/rucula/mezclum/tierna/variada || ^lechuga cortad/lavad || ^mezclum || ^primeros_brotes || ^canonigo || ^brotes | pasta cesar queso pollo atun cangrejo patata col= rusa barqueta bol salsa california soja kit casa legumbre quinoa arroz | mezclum; brotes tiernos; canónigos; ensalada
🌿 Rúcula | 0.05 kg;1 bolsa/bolsas | ^rucula | pizza mezcla canonigo |
🧅 Cebollas | 1 kg | ^cebolla | tierna frita caramelizad polvo #frio crujiente morada roja dulce encurtid chalota francesita platillo confitad aros picada deshidrat pochada cebolleta trocead sofrit figueras | cebolla; cebollas secas | pz=0.17 peso
🧅 Cebolla tierna | 1 ud;1 manojo/manojos | ^cebolla tierna || ^cebolleta/^cebollino_tierno | vinagre encurtid #frio | cebolletas; cebolleta | pz=0.3
🧅 Cebolla morada | 1 kg | ^cebolla morada/roja | #frio encurtid caramelizad | cebolla roja | pz=0.17 peso
🧄 Ajos | 0.2 kg | ^ajo=/^ajos= | negro polvo tierno picad #frio molido granulad perejil pasta pelado aceite | ajo; cabeza de ajos | pz=0.05 peso
🥔 Patatas | 3 kg | ^patata | frita chips #frio prefrit bravas cocid microondas pure guarnicion asar= asada rellena ondulad sabor lisa paja gajo horno snack tortilla baston corte campesina churreria light jamon gourmet deluxe artesana aceite sal= vapor ajo_ salsa ali ensalada dulce bolsa_160 mini= sin_ sticks tubo | patata; patatas para cocer; patatas para freír | pz=0.2 peso
🍠 Boniato | 1 kg | ^boniato/^batata | microondas frit chips #frio pure | boniatos; batata | pz=0.35 peso
🥕 Zanahorias | 1 kg | ^zanahoria | rallad palito mini= baby bote conserva zumo #frio cocid pure pastel tarro trocead encurtid | zanahoria | pz=0.1 peso
🌶️ Pimiento rojo | 0.5 kg | ^pimiento rojo | asado piquillo tira bote morron frito conserva polvo seco #frio lata tricolor crema | pimientos rojos | pz=0.3 peso
🌶️ Pimiento verde | 0.4 kg | ^pimiento verde/italiano/freir | asado tira bote conserva #frio lata tricolor padron frito rojo | pimientos verdes; pimiento italiano | pz=0.13 peso
🌶️ Pimientos de Padrón | 0.2 kg | ^pimiento padron | #frio | pimientos padrón | peso
🥒 Calabacín | 0.5 kg | ^calabacin | espagueti crema #frio rellen espiral microondas chips flor | calabacines | pz=0.35 peso
🍆 Berenjena | 0.4 kg | ^berenjena | rellen crema asada encurtid #frio caviar empanad frit chips | berenjenas | pz=0.35 peso
🥒 Pepino | 0.4 kg | ^pepino= || ^pepinos= | crema champu agua encurtid ginebra vinagre facial | pepinos | pz=0.25 peso
🥦 Brócoli | 0.45 kg | ^brocoli/^brecol/^brocol | crema #frio microondas rallad | brocoli; brecol | pz=0.45 peso
🥬 Coliflor | 1 kg;1 coliflor/coliflores | ^coliflor | crema #frio microondas rallad arroz | | pz=1.1 peso
🥬 Repollo o col | 0.8 kg | ^repollo/^medio_repollo || ^col= | bruselas #frio lombarda china ensalada fermentad crispy | col; repollo | pz=1.2 peso
🌱 Judías verdes | 0.4 kg | ^judia verde | #frio bote lata frasco conserva trocead cocid tarro patata | judía verde; judías; alubias verdes | peso
🥬 Espinacas | 0.3 kg | ^espinaca | #frio crema canelon garbanzo ajillo bechamel hamburguesa | espinacas frescas; espinaca | peso
🥬 Acelgas | 0.3 kg | ^acelga | #frio bote conserva tarro frasco | acelga | pz=0.5 peso
🍄 Champiñones | 0.25 kg | ^champinon | lata bote conserva #frio crema rellen ajillo sopa tarro frasco pate | champiñón; champis | peso
🍄 Setas | 0.25 kg | ^seta=/^setas= | lata bote #frio ajo_ crema deshidrat conserva perejil shiitake frasco | setas de ostra | peso
🧅 Puerros | 0.45 kg | ^puerro | crema #frio conserva bote lata vinagreta | puerro | pz=0.15 peso
🥬 Apio | 0.5 kg | ^apio= | sal cortad caldo | rama de apio | pz=0.6 peso
🎃 Calabaza | 0.6 kg | ^calabaza/^media_calabaza | crema pipas semilla pan #frio pure cabello decorat halloween | | pz=1.2 peso
🌱 Espárragos verdes | 0.25 kg | ^esparrago verde/triguero | bote lata #frio conserva frasco crema tortilla findus | espárragos trigueros; trigueros | peso
🌸 Alcachofas | 0.5 kg | ^alcachofa | bote lata #frio conserva frasco corazon frit crema tarro ajillo | alcachofa | pz=0.19 peso
🌿 Perejil | 0.04 kg;1 manojo/manojos | ^perejil | seco bote molido #frio ajo hoja_ |
🥬 Remolacha cocida | 0.4 kg | ^remolacha | gazpacho chips rallad encurtid zumo azucar hummus fresca granel | remolacha
🥕 Verduras para caldo | 0.7 kg | ^verdura caldo || ^hierba caldo || ^preparado verdura escudella || ^preparado verdura caldo || ^verdura escudella | brik liquid sobre pastilla | verdura para caldo
""",
"🍗 Carne": """
🍗 Pechuga de pollo | 0.5 kg | pechuga/filete ^pechuga/^filete/^pollo pollo | empanad marinad adobad rellen loncha fiambre asad cocid brasead taco tiras tiernos nugget ahumad cesar pavo muslo contramuslo congelad rebozad pan= finas= plancha solomillo corral lata natural_ york empanat la_tabla | pechugas de pollo; filetes de pollo; pollo pechuga | peso
🍗 Muslos de pollo | 1 kg | ^muslo/^jamoncito/^cuarto/^traser/^pollo/^contramuslo pollo muslo/jamoncito/cuarto/traser/contramuslo | confitad asad empanad deshuesad adobad marinad pato pavo filete congelad pechuga salsa barbacoa sin_piel rellen york | muslo de pollo; jamoncitos de pollo; cuartos traseros; traseros de pollo; contramuslos | peso
🍗 Contramuslos deshuesados | 0.5 kg | ^muslo/^contramuslo/^filete/^solomillo pollo deshuesad || ^contramuslo pollo sin_piel || ^filete contramuslo/muslo pollo | asad empanad adobad marinad pavo barbacoa | contramuslos de pollo; muslos deshuesados | peso
🍗 Alitas de pollo | 0.6 kg | ^ala/^alita/^alas pollo | adobad barbacoa picante horno #frio asad brasa cocinad | alas de pollo; alitas | peso
🐔 Pollo entero | 1.7 kg;1 pollo/pollos | ^pollo entero || ^pollo campero/corral/amarillo/limpio/payes || ^pollo= | trocead asad picanton medio pechuga muslo rellen ala nugget brocheta empanad curry marinad kebab salsa lomo contramuslo tiras taquito hamburguesa caldo arroz adobad cesar asado loncha arandano queso castana | pollo | peso min=1
🥩 Carne picada | 0.4 kg | picada ^preparado/^carne/^picada/^mixta cerdo/mixta/vacuno/ternera | pollo pavo hamburguesa albondiga salsa vegetal ajo_ cebolla_ soja | carne picada mixta; picada mixta; preparado de carne picada | peso
🥩 Carne picada de ternera | 0.4 kg | picada ^preparado/^carne/^picada/^ternera/^vacuno vacuno/ternera/angus | cerdo mixta pollo hamburguesa albondiga vegetal | carne picada de vacuno; ternera picada; picada de ternera | peso
🥩 Lomo de cerdo | 0.5 kg | ^filete/^lomo/^cinta/^bistec lomo/cinta/^lomo/^cinta cerdo | iberic adobad embuchad empanad sajonia curad loncha marinad cabeza rellen trozo pieza queso sin_hueso_ | filetes de lomo; cinta de lomo; filetes de lomo de cerdo; lomo; filetes de cerdo | peso
🥩 Chuletas de cerdo | 0.5 kg | ^chuleta cerdo || ^chuleta aguja/lomo | sajonia iberic adobad cordero pavo ahumad | chuletas | peso
🍖 Costillas de cerdo | 0.6 kg | ^costilla/^costillar/^costillas | iberic adobad barbacoa asad cocinad ternera cordero vacuno miel ahumad horno | costilla de cerdo; costillas | peso
🥩 Solomillo de cerdo | 0.5 kg | ^solomillo cerdo | iberic marinad adobad rellen pimienta medallon roquefort | solomillo | peso
🥓 Panceta | 0.4 kg | ^panceta/^tocino | curad ahumad loncha adobad bacon iberic taco cocid | panceta de cerdo; tocino | peso
🥩 Filetes de ternera | 0.5 kg | ^filete/^bistec/^ternera/^babilla/^tapa ternera/vacuno/vaca/buey/anojo | higado marinad empanad picada hamburguesa guisar tierno entrecot solomillo cerdo albondiga rellen caldo | bistec de ternera; filetes de vacuno; ternera; bistecs | peso
🥩 Entrecot | 0.4 kg | ^entrecot/^chuleton/^entrecotte/^lomo_alto || ^entrecot ternera/vacuno | cerdo iberic salsa pavo pollo | chuletón | peso
🍲 Carne para guisar | 0.5 kg | ^taco/^carne/^ternera/^trozo/^ragout/^guiso/^morcillo/^vacuno guisar/estofar/estofado/cocido/morcillo vacuno/ternera/anojo || ^carne guisar | cerdo cordero pollo plato lata perro gato salsa sobre | ternera para guisar; carne de guiso; morcillo; carne para estofar | peso
🍔 Hamburguesas | 0.35 kg;1 bandeja/bandejas | ^hamburguesa/^burger/^burguer ternera/vacuno/mixta/cerdo/vaca/buey/anojo/angus || ^hamburguesa= | pollo pavo vegetal vegan pan bollo salmon atun queso mini= cordero iberic conejo cebolla bacon ajo espinaca lentej garbanzo salsa kit #frio cereales espelta merluza pescado | hamburguesa; burgers | peso
🍔 Hamburguesas de ternera | 0.35 kg;1 bandeja/bandejas | ^hamburguesa/^burger/^burguer ternera/vacuno/vaca/buey/anojo/angus | cerdo mixta pollo pavo vegetal vegan pan= bollo queso mini= cordero cebolla bacon ajo espinaca salsa kit #frio | burger de ternera; hamburguesa de ternera | peso
🍔 Hamburguesas de pollo | 0.35 kg;1 bandeja/bandejas | ^hamburguesa/^burger/^burguer pollo/pavo | mini= vegetal crunchy empanad queso espinaca #frio pan | hamburguesas de pavo; burger de pollo | peso
🧆 Albóndigas | 0.45 kg | ^albondiga | salsa vegetal merluza bacalao soja jardinera lata plato pollo #frio tomate sepia vegan caldo guisad guisante pesol | albóndigas de ternera; albondigas | peso
🌭 Butifarra o salchicha fresca | 0.4 kg | ^butifarra fresca/cruda/pages/payes/cerdo || ^salchicha/^longaniza fresca/magro/cerdo/criolla/blanca | negra catalana cocid pavo pollo loncha huevo frankfurt curad seca iberic roja viena queso ahumad | butifarra; longaniza; salchichas frescas | peso
🦃 Pechuga de pavo fresca | 0.5 kg | ^filete/^pechuga pavo filete/fresc | marinad adobad fiambre loncha cocid brasead asad contramuslo sal= rellen finas= | filetes de pavo; pavo fresco | peso min=0.3
🐇 Conejo | 0.7 kg | ^conejo/^medio_conejo/^paletilla_conejo | burger hamburguesa pate paella rellen gato perro | conejo troceado | peso
🐑 Cordero | 0.5 kg | ^cordero/^chuleta/^chuletita/^pierna/^paletilla/^trozo cordero/lechal | perro gato hamburguesa salsa cerdo kebab higado rinon | chuletas de cordero; pierna de cordero | peso
""",
"🥓 Embutidos y fiambres": """
🍖 Jamón cocido | 0.2 kg | ^jamon cocido/york/dulce || ^fiambre jamon cocido || ^york | pavo pollo pizza taco croqueta cinta iberic serrano ensalada sandwich_ asado_ pata trufa hierbas maple miel duroc | jamón york; jamón dulce; jamon york | peso max=1.2
🦃 Pechuga de pavo | 0.2 kg | ^pechuga_pavo || ^pavo cocid/fiambre/loncha/brasead || ^fiambre pavo || ^pechuga pavo | adobad fresca filete taco marinad empanad salchicha burger curad tierno rellen solomillo plancha_ entera jamon fresc | pavo; fiambre de pavo; lonchas de pavo; pavo en lonchas | peso max=1.2
🍖 Jamón serrano | 0.1 kg | ^jamon serrano/curado/gran_reserva/reserva/bodega/duroc | iberic cocid york taco virutas pavo pato pizza croqueta hueso cebo pieza deshuesad sin_sal caldo centro | jamón; jamón curado; jamón salado | peso max=1
🍖 Jamón ibérico | 0.1 kg | ^jamon iberic/cebo/bellota || ^paleta iberic/cebo/bellota | cocid pate hueso croqueta taco york deshuesad pieza entera | paleta ibérica; jamón de bellota | peso max=1
🌶️ Chorizo | 0.2 kg | ^chorizo | iberic vegan pavo perro criollo fresco oread barbacoa aperitivo pollo pate cocer asturiano untar parrilla mini= asar bellota snack heura | chorizo de lonchas; chorizo sarta; chorizo extra | peso max=0.8
🥩 Salchichón | 0.15 kg | ^salchichon | iberic pavo snack mini= perro bellota | salchichon | peso max=0.8
🥩 Fuet | 0.15 kg | ^fuet/^espetec/^secallona/^longaniza_payes/^longaniza pages/payes | iberic pavo mini= snack fresca bites pimienta queso perro | espetec; longaniza curada; secallona | peso max=0.8
🥩 Mortadela | 0.2 kg | ^mortadela | pavo_ perro vegan | mortadela con aceitunas | peso max=1
🥩 Lomo embuchado | 0.1 kg | ^lomo embuchad/curad/cebo/iberic/loncha/bellota || ^cana_lomo | filete adobad fresco solomillo queso cabeza cerdo_extra empanad atun bacalao salmon merluza asado cocid pavo | caña de lomo; lomo curado | peso max=0.8
🧀 Sobrasada | 0.2 kg | ^sobrasada | queso empanad vegan snack | sobrassada | max=0.6
🥫 Paté | 0.15 kg | ^pate | vegeta salmon atun anchoa oliva aceituna queso cabracho merluza perro gato vegan pato oca sardina alcachofa | paté de cerdo; pate; foie gras | max=0.5
🥓 Bacon | 0.15 kg | ^bacon/^beicon/^tiras_bacon || ^panceta ahumad || ^cinta bacon || ^mybacon | queso snack pizza salsa patata pavo vegan datil | beicon; panceta ahumada; bacon en lonchas | peso max=0.8
🥓 Taquitos de jamón | 0.15 kg | ^taquito/^taco/^jamon jamon taquito/taco/dados/virutas | cocid iberic york bacon croqueta | tacos de jamón; virutas de jamón | max=0.5
🌭 Salchichas | 0.35 kg | ^salchicha/^frankfurt | fresca pollo pavo queso vegetal vegan cerveza mini= jumbo iberic parrillera criolla blanca cocktail coctel toscana vienesa_ alemana_ bratwurst trufa perro gato lata_ longaniza magro cerdo_ajo carne_ | salchichas frankfurt; frankfurt; salchichas de cerdo
🌭 Salchichas de pavo | 0.35 kg | ^salchicha pavo/pollo | fresca queso vegetal mini= perro | salchichas de pollo
🖤 Morcilla | 0.3 kg | ^morcilla || ^butifarra negra | hamburguesa croqueta | butifarra negra | peso
🌶️ Chistorra | 0.2 kg | ^chistorra | huevo hojaldre | | peso
""",
"🐟 Pescado y marisco": """
🐟 Merluza | 0.45 kg | merluza ^filete/^lomo/^merluza/^porcion/^rodaja/^medallon/^centro/^cola/^tronco/^pescadilla/^suprema | varita rebozad empanad croqueta salsa rellen palito potito surimi romana huevas delicia figurita gato perro andaluza barrita gallineta crujiente | filetes de merluza; merluza congelada | peso
🐟 Bacalao | 0.4 kg | bacalao ^filete/^lomo/^bacalao/^porcion/^centro/^suprema/^miga | rebozad empanad croqueta salsa rellen bunuelo brandada carpaccio ahumad crema tortilla pil huevas dorado gato frito | lomos de bacalao; bacalao desalado | peso
🐟 Salmón | 0.3 kg | salmon ^filete/^lomo/^salmon/^porcion/^centro/^suprema/^rodaja/^medallon | ahumad pate hamburguesa marinad tartar croqueta atun sushi pasta gato perro ensalada sashimi huevas crema rosado poke empanad rellen carpaccio dados ahum listo verdura natural= | salmón fresco; lomos de salmón; filetes de salmón | peso
🐟 Dorada | 0.4 kg;1 dorada/doradas | ^dorada/^filete_dorada | rellen gato filete_dorada filet_dorada aceite | doradas | pz=0.4 peso
🐟 Lubina | 0.4 kg;1 lubina/lubinas | ^lubina/^filete_lubina | rellen gato filete_lubina filet_lubina aceite | lubinas | pz=0.4 peso
🐟 Atún fresco | 0.3 kg | ^atun/^rodaja/^filete/^lomo atun rodaja/fresco/aleta/filete/lomo/tataki/#frio | aceite claro natural lata conserva escabeche ensalada tomate pate empanad ahumad gato salsa | atún en rodajas; atun congelado | peso
🐟 Boquerones | 0.4 kg | ^boqueron | vinagre alinad aceite tempura rebozad harina anchoa lata #frio | boquerones frescos; boquerón | peso
🐟 Boquerones en vinagre | 0.08 kg;1 tarrina/tarrinas | ^boqueron vinagre/alinad | | boquerones aliñados
🐟 Sardinas frescas | 0.4 kg | ^sardina limpia/limpiar/fresca/entera | aceite tomate escabeche lata ahumad anchoad salad | sardina fresca | peso
🐟 Rape | 0.4 kg | ^rape= || ^cola rape || ^rodaja rape | caldo sopa | cola de rape | peso
🐟 Emperador o pez espada | 0.4 kg | ^emperador/^rodaja/^filete/^medallon emperador || ^pez_espada || ^rodaja/^filete/^medallon pez_espada | ahumad perro gato | emperador; pez espada | peso
🐙 Pulpo | 0.35 kg | ^pulpo | patata gallega lata ensalada aceite ajillo | pulpo cocido | peso
🐚 Almejas | 0.45 kg | ^almeja | natural_ lata salsa marinera aceite gourmet | almeja | peso
🐟 Trucha | 0.35 kg | ^trucha | ahumad perro gato | truchas | peso
🐟 Lenguado | 0.25 kg | ^lenguado || ^filete lenguado | rellen | lenguados | peso
🍤 Gambas o langostinos | 0.4 kg | ^langostino/^gamba/^gambon/^cola gamba/langostino/gambon/^langostino/^gamba | gabardina rebozad croqueta ajillo salsa empanad sabor pan snack arroz surimi pelad tortilla brocheta cristal chips gyoza tempura | gambas; langostinos; gambones; gamba; langostino cocido | peso
🍤 Gambas peladas | 0.2 kg | ^langostino/^gamba/^cola/^camaron pelad | gabardina rebozad croqueta ajillo salsa empanad tempura | langostinos pelados; colas de gamba | peso
🦑 Calamares | 0.4 kg | ^calamar/^anilla/^poton/^tubo/^chipiron | romana rebozad tinta salsa rellen enharinad aceite lata plancha_ andaluza empanad americana cebolla goma fresa | calamar; anillas de calamar; chipirones | peso
🦪 Mejillones frescos | 1 kg | ^mejillon vivo/fresco/malla/bolsa/gallego/roca/rueda || ^mejillon especial | escabeche lata natural ajillo salsa cocid carne conserva picant jugo tomate rellen chile pate | mejillones; mejillón | peso
🐟 Salmón ahumado | 0.08 kg | ^salmon ahumad | pate crema queso trucha ensalada | salmon ahumado
🦀 Palitos de cangrejo | 0.25 kg | surimi/palitos_mar/palitos_cangrejo/muslitos/anna_mar ^palito/^surimi/^barrita/^muslito/^delicia/^palitos/^bocas | ensalada salsa rallad gula pasta angula aceite ajillo | surimi; palitos de surimi; muslitos de mar; barritas de surimi
🐟 Gulas | 0.2 kg | ^gula || angula ^sucedaneo || ^angurina | ajillo gamba salsa croqueta huevo | gulas del norte; angulas
🦑 Sepia | 0.4 kg | ^sepia/^sepion | tinta albondiga salsa lata croqueta | sepia limpia | peso
""",
"🧊 Congelados y platos": """
🟢 Guisantes congelados | 0.5 kg | ^guisante | lata bote jamon conserva frasco snack seco pure tarro pasta cocid | guisantes; guisantes finos | frio
🌱 Judías verdes congeladas | 0.5 kg | ^judia verde | bote lata frasco patata ajo | judías congeladas | frio
🥬 Espinacas congeladas | 0.4 kg | ^espinaca | pasas ajillo crema bechamel garbanzo queso canelon | | frio
🥦 Brócoli congelado | 0.45 kg | ^brocoli/^brecol | crema queso salteado mezcla | | frio
🥕 Menestra de verduras | 0.5 kg | ^menestra || ^verdura/^mezcla/^salteado verdura/^verdura | lata bote crema caldo hamburguesa croqueta arroz rebozad palito sofrito asad sofregit | menestra; verduras congeladas; salteado de verduras | frio
🥗 Ensaladilla rusa congelada | 0.5 kg | ^ensaladilla | mayonesa | ensaladilla para hacer; verduras para ensaladilla | frio
🍟 Patatas congeladas | 1 kg | ^patata | tortilla rellen bravas croqueta pure gratin salsa cebolla preparado jamon queso | patatas para freír congeladas; patatas prefritas; patatas fritas congeladas | frio
🍕 Pizza | 0.33 kg;1 pizza/pizzas | ^pizza | masa base salsa mini= gluten bocado perro queso_rallado kit harina tomate_ snack bites pan porcion cono | pizzas; pizza congelada; pizza de jamón y queso; pizza margarita | max=1.3
🍕 Masa de pizza | 0.25 kg | ^masa pizza || ^base pizza || ^masa_fina pizza | gluten kit integral | base de pizza; masa para pizza
🥐 Masa de hojaldre | 0.23 kg | ^masa hojaldre || ^hojaldre masa/rectangular/redond/lamina || ^lamina hojaldre | gluten crema chocolate salchicha palmera | hojaldre; lámina de hojaldre
🥟 Masa de empanada | 0.25 kg | ^masa empanada || ^masa_quebrada || ^masa brisa || ^masa empanadilla || ^oblea | gluten atun chocolate brisa quebrada | masa brisa; masa quebrada; obleas de empanadilla
🥟 Croquetas | 0.45 kg | ^croqueta | perro gato gluten vegan mini= | croquetas de jamón; croquetas de pollo; croqueta
🍗 Nuggets de pollo | 0.3 kg | ^nugget | vegetal vegan queso salsa pescado merluza heura | nuggets
🥟 Empanadillas | 0.45 kg | ^empanadilla | masa oblea gluten | empanadillas de atún
🐟 Varitas de merluza | 0.35 kg | ^varita/^palito/^barrita/^dedito merluza/pescado | surimi cangrejo mar= | palitos de merluza; varitas de pescado
🦑 Calamares a la romana | 0.35 kg | ^calamar/^anilla/^rabas romana/rebozad/enharinad/andaluza || ^anilla romana || ^rabas | tinta | calamares rebozados; rabas
🍚 Arroz tres delicias | 0.6 kg | ^arroz tres_delicias/delicias/3_delicias | vasito microondas_ | arroz 3 delicias | 
🥨 Churros | 0.5 kg | ^churro/^porra | chocolate relleno azucar_ | porras
🍝 Lasaña | 0.5 kg | ^lasana bolonesa/carne/atun/verdura/boloñesa/ternera/salmon | placa lata | lasaña de carne; lasaña boloñesa
🍝 Canelones | 0.4 kg | ^canelon carne/atun/espinaca/rustido/pollo/gratin/bechamel/asad | placa | canelones de carne
🥚 Tortilla de patatas | 0.5 kg;1 tortilla/tortillas | ^tortilla patata | chips mini= pincho #frio preparado | tortilla; tortilla de patata; tortilla española
🍦 Helado | 0.9 l | ^helado/^tarrina_helado/^barra_helado | cono bombon sandwich mini= palo gato perro proteina 0% tarta sin_azucar cucurucho bites polo sorbete magnum congelar flash flasch | helado de vainilla; helado de chocolate; tarrina de helado
🍨 Conos y bombones helados | 0.6 l;1 caja/cajas | ^helado/^mini_helado/^super_helado bombon/cucurucho/cono/sandwich/almendrad/palo || ^cono/^cucurucho/^bombon helad || ^helado magnum/cornetto/maxibon | tarrina lindor ferrero obleas sirope barquillo congelar flash | conos de helado; bombón helado; helados de palo; cucuruchos; helados | min=0.2
🧊 Hielo | 2 kg;1 bolsa/bolsas | ^hielo || ^cubo/^cubito/^bolsa hielo | sabor bandeja molde nevera | hielos; cubitos de hielo; bolsa de hielo
🥙 Hummus | 0.2 kg | ^hummus | remolacha aguacate chips pesto mini= | humus
🥑 Guacamole | 0.2 kg | ^guacamole | chips salsa_ mini= kit |
🌱 Tofu | 0.25 kg | ^tofu | ahumad marinad hamburguesa salsa |
""",
"🥤 Bebidas": """
💧 Agua mineral | 6 l | ^agua= | con_gas gasificad oxigenad destilad micelar coco sabor limon colonia azahar termal infantil bebe perfumad planch mar= tonica rosas vichy lavanda gas= hialuronic maquillaje demineral aromatizad bateria | agua; garrafa de agua; botella de agua; agua mineral natural | min=0.9
💧 Agua en botellas (pack) | 9 l;1 pack/packs | ^agua= | con_gas gasificad oxigenad destilad micelar coco sabor limon colonia azahar termal infantil bebe planch vichy gas= demineral | pack de agua; botellas de agua; agua 1,5 l; agua embotellada | min=8.5 max=9.5
💧 Agua con gas | 1 l | ^agua con_gas/gasificad/gas= || vichy_catalan | sabor limon lima | agua mineral con gas; vichy
🥤 Refresco de cola | 2 l | ^refresco cola= || ^cola= || coca_cola || ^pepsi | zero light sin_azucar sin_cafeina cherry cereza vainilla blanca pegamento loca rape gambon langostino | cola; coca cola; cocacola; coca-cola; pepsi
🥤 Refresco de cola zero | 2 l | ^refresco cola= zero/light/sin_azucar/zerozero || ^cola= zero/light/zerozero || coca_cola zero/light/zerozero || ^pepsi max/zero/light | cherry cereza vainilla limon rape gambon langostino | coca cola zero; cocacola zero; cola zero; coca-cola zero; cola light; coca cola light
🍊 Refresco de naranja | 2 l | ^refresco naranja || ^fanta naranja || ^naranja refresco || ^kas naranja | zumo zero sin_azucar light | fanta de naranja; fanta; refresco naranja
🍋 Refresco de limón | 2 l | ^refresco limon || ^fanta limon || ^kas limon || ^schweppes limon | zumo zero sin_azucar light te= lima cola= isotonic | fanta de limón; refresco limon
🥤 Gaseosa | 1.5 l | ^gaseosa/^casera | tinto limon vino | la casera; casera
🥤 Tónica | 1 l | ^tonica || ^refresco tonica || ^agua_tonica | facial zero light capilar locion rosa pink hibiscus | tonica; agua tónica
🥤 Bebida isotónica | 1.5 l | ^bebida isotonica || ^isotonic || ^aquarius || ^refresco isotonic || ^bebida refrescante_limon isotonic || ^gatorade/^powerade | polvo zero sin_azucar | aquarius; bebida para deportistas; isotónico
⚡ Bebida energética | 0.5 l | ^bebida energetica || ^energetica || red_bull || ^monster | zero sin_azucar light | red bull; monster; energética
🍺 Cerveza | 1.98 l;6 latas/latas | ^cerveza | sin_alcohol sinalcohol radler limon negra trigo tostada ipa artesan doble_malta sin_gluten reserva 00 clara abadia blanca tostad ale= stout caldero levadura gengibre jengibre extra_ | cervezas; pack de cervezas; latas de cerveza
🍺 Cerveza sin alcohol | 1.98 l;6 latas/latas | ^cerveza sin_alcohol/sinalcohol/0,0/free/00 | limon radler tostada negra gluten | cerveza 0,0; cervezas sin alcohol; cerveza sin
🍷 Vino tinto | 0.75 l;1 botella/botellas | ^vino tinto || ^vino negro | cocinar sinalcohol sin_alcohol sangria vinagre verano glaseado | vino; botella de vino; vino de mesa
🍾 Vino blanco | 0.75 l;1 botella/botellas | ^vino blanco || ^vino verdejo/albarino | cocinar sinalcohol sin_alcohol vinagre espumoso dulce | verdejo
🌸 Vino rosado | 0.75 l;1 botella/botellas | ^vino rosado | sinalcohol sin_alcohol espumoso | rosado
🥂 Cava | 0.75 l;1 botella/botellas | ^cava | sinalcohol sin_alcohol salsa trufa benjamin mini= | cava brut; champán; espumoso
🍸 Vermut | 1 l;1 botella/botellas | ^vermut/^vermouth | sinalcohol sin_alcohol aceituna patata mejillon | vermú; vermouth; martini
🥃 Ginebra | 0.7 l;1 botella/botellas | ^ginebra | strawberry fresa sweet watermelon tonica lata blackberry pink sin_alcohol | gin
🥃 Whisky | 0.7 l;1 botella/botellas | ^whisky/^whiskey | cola crema lata miel | güisqui
🥃 Ron | 0.7 l;1 botella/botellas | ^ron= | cola crema miel lata pasas | ron blanco; ron añejo
🥃 Vodka | 0.7 l;1 botella/botellas | ^vodka | caramelo lata limon fresa ice | vodca
🍎 Sidra | 0.7 l;1 botella/botellas | ^sidra | vinagre sinalcohol sin_alcohol |
🍹 Sangría o tinto de verano | 1.5 l | ^sangria || ^tinto_verano || ^tinto verano | sinalcohol sin_alcohol | tinto de verano; sangría
🍊 Zumo de naranja | 1 l | ^zumo naranja || ^nectar naranja || ^naranja exprimid | zanahoria mango pina melocoton leche mandarina uva manzana platano mini= soja nectar light | zumo; zumo naranja
🍍 Zumo de piña | 1 l | ^zumo pina || ^nectar pina | coco naranja mango leche mini= melocoton | zumo piña
🍑 Zumo de melocotón | 1 l | ^zumo melocoton || ^nectar melocoton | naranja leche mini= mango pina manzana_ | zumo melocotón; néctar de melocotón
🧃 Zumos pequeños | 1.2 l;6 briks/briks | ^zumo/^nectar mini=/pack-6/200_ml/6x200/multipack || ^zumo/^nectar melocoton/pina/naranja/multifruta | leche licuado detox proteina | zumitos; briks de zumo; zumos | min=0.55 max=2.1 packs
🍇 Mosto | 1 l | ^mosto || ^zumo uva | mini= melocoton pina manzana naranja pera | zumo de uva
🥛 Horchata | 1 l | ^horchata | helado chufa_en polvo | horchata de chufa
""",
"🧽 Limpieza": """
🧻 Papel higiénico | 12 ud;12 rollos/rollos | ^papel_higienico | humed portarrollo ambientador infantil | papel wc; papel del váter; rollos de papel; papel | min=2
🧻 Papel de cocina | 2 ud;2 rollos/rollos | ^papel_cocina/^rollo_cocina/^rollo_papel_cocina || ^papel/^rollo cocina | horno aluminio film portarrollo vegetal | rollo de cocina; papel absorbente
🧻 Servilletas | 100 ud | ^servilleta | tela portaservillet navidad | servilletas de papel | min=20
🤧 Pañuelos de papel | 10 ud;10 paquetes/paquetes | ^panuelo papel/bolsillo/paquete/mini || ^panuelo= || ^kleenex | caja tocador facial tissue bebe | pañuelos; kleenex; clínex | min=2
🧺 Detergente para lavadora | 30 lv;30 lavados/lavados | ^detergente/^gel_detergente/^capsula_detergente ropa/lavadora/liquido/capsula/gel/polvo/maleta/basico/marsella/color/universal/lavados | lavavajilla vajilla mano delicad lana negra bebe platos | detergente; detergente líquido; detergente ropa; cápsulas detergente; jabón para la ropa | min=10 dosis=0.05
🧴 Suavizante | 40 lv;40 lavados/lavados | ^suavizante | cabello capilar pelo champu toallita leche | suavizante ropa; mimosín | min=10 dosis=0.02
🍽️ Lavavajillas a mano | 0.65 l | ^lavavajilla mano || ^friegaplato || ^lavavajilla concentrad/liquido/ultra/limon/aloe/original | maquina pastilla capsula abrillantador sal= gel_maquina limpiamaquina ambientador tabs polvo todo_en | fairy; jabón de platos; jabón para los platos; lavavajillas; friegaplatos
🍽️ Pastillas para el lavavajillas | 25 ud;25 pastillas/pastillas | ^lavavajilla/^pastilla/^capsula/^detergente lavavajilla/^lavavajilla pastilla/capsula/tabs/todo_en/tableta/maquina | mano abrillantador sal= gel limpiamaquina ambientador liquido ropa | lavavajillas pastillas; pastillas lavavajillas; cápsulas lavavajillas; pastillas para lavavajillas | min=10 pz=0.018
✨ Abrillantador | 0.5 l | ^abrillantador lavavajilla || ^abrillantador | suelo mueble madera parquet inox metal | abrillantador lavavajillas
🧂 Sal para lavavajillas | 2 kg | ^sal= lavavajilla | | sal lavavajillas
🧴 Lejía | 2 l | ^lejia | ropa_ detergente color neutrex gel pistola spray bano densa | lejia
🧼 Friegasuelos | 1 l | ^friegasuelo/^fregasuelo/^limpiasuelo || ^limpiador suelo/hogar || ^limpiahogar | madera parquet toallita tarima recambio tiras | fregasuelos; limpiasuelos; limpiador de suelos
🧴 Limpiador multiusos | 0.7 l | ^limpiador multiuso/multisuperficie/universal/general || ^multiuso | toallita bano recambio | multiusos; limpiador
✨ Limpiacristales | 0.7 l | ^limpiacristal || ^limpiador cristal | gafas toallita recambio parabrisas coche | limpiacristales spray; cristasol
🧴 Quitagrasas | 0.7 l | ^quitagrasa/^desengrasante || ^limpiador quitagrasa/desengrasante/cocina/grasa | toallita horno recambio vitro | desengrasante; kh7; kh-7
🚿 Limpiador de baño | 0.7 l | ^limpiador/^antical/^limpiabano bano/antical/cal/^antical/^limpiabano | wc toallita recambio lavadora inodoro | antical; limpiador baño
🚽 Limpiador WC | 0.7 l | ^limpiador/^gel/^desincrustante/^pato wc/inodoro | pastilla bloque colgador toallita recambio | gel wc; pato wc; limpiador de inodoro
🧴 Amoníaco | 1 l | ^amoniaco | tinte | amoniaco
🗑️ Bolsas de basura | 20 ud;20 bolsas/bolsas | ^bolsa basura | perro compost jardin 5l 10l 50l 100l | bolsa de basura; bolsas basura 30 litros; bolsas | min=5
🧽 Estropajos | 3 ud;3 estropajos/estropajos | ^estropajo || ^fregador | bano corporal acero_ nanas aluminio guante | estropajo; esponjas de cocina; scotch-brite
🧽 Bayetas | 3 ud;3 bayetas/bayetas | ^bayeta | cristal suelo gamuza_coche rollo | bayeta; paños de cocina
🧤 Guantes de fregar | 1 env;1 par/pares | ^guante | latex_desechable nitrilo vinilo horno jardin desechabl crema exfoliant examen capuch | guantes; guantes de goma
🧻 Papel de aluminio | 1 env;1 rollo/rollos | ^papel_aluminio || ^aluminio | bandeja molde tapa recipient | aluminio; papel albal; papel de plata
🎞️ Film transparente | 1 env;1 rollo/rollos | ^film || ^papel_film | solar movil | film de cocina; papel film
📜 Papel de horno | 1 env;1 rollo/rollos | ^papel_horno || ^papel_vegetal || ^papel horno | bandeja molde | papel vegetal
🔋 Pilas AA | 4 ud;4 pilas/pilas | ^pila aa=/lr06/lr6 | aaa= boton recargable | pilas; pilas alcalinas aa
🔋 Pilas AAA | 4 ud;4 pilas/pilas | ^pila aaa=/lr03/lr3 | boton recargable | pilas aaa
🧹 Fregona | 1 env;1 fregona/fregonas | ^fregona | recogedor cubo palo_ | recambio de fregona
🧹 Escoba | 1 env;1 escoba/escobas | ^escoba | palo_ exterior recogedor | 
🦟 Insecticida | 1 env;1 bote/botes | ^insecticida mosca/mosquito | electrico recambio aparato | matamoscas; matamosquitos
🌸 Ambientador | 1 env;1 envase/envases | ^ambientador spray/aerosol/automatico || ^ambientador | coche recambio electrico wc inodoro armario | ambientador spray
""",
"🧴 Higiene y cuidado": """
🚿 Gel de ducha | 0.7 l | ^gel bano/ducha/dermo/corporal/piel/hidratante || ^gel_bano | intimo mano hidroalc facial fijador dental infantil bebe limpiador exfoliante afeitar wc nino aloe_ | gel; gel de baño; jabón de ducha
🧴 Champú | 0.35 l | ^champu | seco infantil bebe anticaspa perro gato color solido tinte anticaida nino mascota alfombra coche repelente kids tratante_ sobre viaje | champu; champú cabello normal
🧴 Acondicionador | 0.35 l | ^acondicionador || ^suavizante cabello/capilar/pelo | ropa spray infantil barba solido | suavizante de pelo; acondicionador de pelo
🧴 Mascarilla de pelo | 0.25 l | ^mascarilla cabello/capilar/pelo/repair/nutritiva/reparadora | facial tela quirurgica ffp2 noche | mascarilla capilar; mascarilla
🌬️ Desodorante | 1 env;1 envase/envases | ^desodorante | pies calzado viaje wc zapato mini= | desodorante roll-on; desodorante spray
🦷 Pasta de dientes | 1 env;1 tubo/tubos | ^pasta_dientes || ^pasta_dental || ^dentifrico || ^crema_dental || ^pasta dental/dentifrica | infantil nino junior protesis adhesiv viaje kids mini= anos | dentífrico; pasta dental; colgate
🦷 Cepillo de dientes | 1 ud;1 cepillo/cepillos | ^cepillo_dientes || ^cepillo_dental || ^cepillo dientes/dental/medio/suave/duro | electrico recambio infantil interdental viaje nino junior ropa pelo cabezal bebe protesis | cepillo dental; cepillos de dientes
💧 Enjuague bucal | 0.5 l | ^enjuague || ^colutorio || ^elixir | infantil nino viaje | colutorio; listerine; elixir bucal
🧼 Jabón de manos | 0.3 l | ^jabon mano || ^jabon liquido/dermo || ^gel mano || ^crema_lavamanos | pastilla intimo hidroalcoholic afeitar platos lagarto facial ropa | jabón líquido; jabón
🧼 Jabón en pastilla | 0.25 kg | ^jabon pastilla/tocador/glicerina/natural || ^pastilla jabon | lagarto ropa lavavajilla caldo liquido marsella_ropa | pastilla de jabón
🩸 Compresas | 12 ud;12 compresas/compresas | ^compresa | incontinencia perdida postparto salvaslip orina discreta | compresas con alas | min=6
🩸 Tampones | 16 ud;16 tampones/tampones | ^tampon | tinta dosificador | tampón | min=6
🩸 Salvaslips | 30 ud;30 salvaslips/salvaslips | ^protegeslip/^salvaslip/^protege_slip || ^protector diario | incontinencia | protegeslips; salva slips | min=14
🪒 Maquinillas de afeitar | 4 ud;4 maquinillas/maquinillas | ^maquinilla || ^cuchilla desechabl | electrica recambio cargador pelo recargable | cuchillas de afeitar; gillette; maquinillas desechables; maquinillas; cuchillas
🧴 Espuma de afeitar | 1 env;1 bote/botes | ^espuma afeitar || ^gel afeitar || ^crema afeitar | viaje mini= mujer after | gel de afeitar; crema de afeitar
🧴 Crema corporal | 0.35 l | ^crema corporal/hidratante_corporal || ^leche corporal || ^locion corporal || ^body | solar facial manos exfoliante bebe infantil anticelul reafirm autobronc aceite depilat | crema hidratante; leche corporal; body milk; crema para el cuerpo
🧴 Crema de manos | 0.08 l;1 tubo/tubos | ^crema mano | lavamanos pies | crema para las manos
⚪ Discos de algodón | 80 ud;80 discos/discos | ^disco algodon/desmaquill || ^algodon disco || ^discos_desmaquillantes | reutilizable ojos | algodón; discos desmaquillantes; algodon | min=30
👂 Bastoncillos | 100 ud;100 bastoncillos/bastoncillos | ^bastoncillo | infantil bebe | bastoncillos de los oídos; cotonetes | min=50
🧻 Toallitas húmedas | 60 ud;60 toallitas/toallitas | ^toallita/^papel_higienico_humedo/^papel_higienico wc/humed/bano/inodoro | limpiador cristal hogar bebe gafas desmaquill muebl multiuso lavadora intim | papel higiénico húmedo; toallitas wc | min=20
""",
"👶 Bebé y mascotas": """
👶 Pañales talla 3 | 40 ud;40 pañales/pañales | ^panal talla3 | nadar bano adulto talla2 | pañales talla 3 | min=10
👶 Pañales talla 4 | 40 ud;40 pañales/pañales | ^panal talla4 | nadar bano adulto talla3 | pañales; pañales talla 4 | min=10
👶 Pañales talla 5 | 40 ud;40 pañales/pañales | ^panal talla5 | nadar bano adulto talla4 | pañales talla 5 | min=10
👶 Pañales talla 6 | 30 ud;30 pañales/pañales | ^panal talla6 | nadar bano adulto talla5 | pañales talla 6 | min=10
👶 Toallitas de bebé | 70 ud;70 toallitas/toallitas | ^toallita bebe/infantil/sensitive/recien || ^toallitas_bebe | limpiador wc higienic hogar desmaquill gafas suelo mopa cristal ropa | toallitas; toallitas para bebé | min=20
🐶 Pienso para perro | 4 kg | ^pienso/^alimento/^comida/^croqueta perro | gato lata humed snack tarrina premio cachorro_ mini= salchicha | pienso perro; comida para perro; comida de perro | min=0.8
🐶 Comida húmeda para perro | 0.8 kg | ^alimento/^comida/^lata/^tarrina/^bocadito/^pate/^perro perro humed/lata/tarrina/bocadito/pate/salsa/gelatina/trozos/ragout/cocinad | gato pienso seco snack premio | latas para perro
🐱 Pienso para gato | 1.5 kg | ^pienso/^alimento/^comida/^croqueta gato | perro lata humed snack tarrina sobre premio salsa gelatina pate mousse arena bocadito | pienso gato; comida para gato; comida de gato | min=0.3
🐱 Comida húmeda para gato | 0.4 kg | ^alimento/^comida/^lata/^tarrina/^bocadito/^pate/^gato/^mousse gato humed/lata/tarrina/bocadito/pate/salsa/gelatina/sobre/mousse/filete/trocitos | perro pienso seco snack | latas para gato; sobres para gato
🐱 Arena para gatos | 5 kg | ^arena/^lecho gato || ^arena aglomerante/absorbente/silice | playa juguete pala | arena de gato; arena gato
""",
}

LECHE = ("polvo condensad evaporad cabra oveja fermentad crecimiento continuacion lactante peques almendra avena soja arroz batido "
         "chocolate cacao cereal proteina infantil bebe corporal facial calcio omega limpiadora junior galleta coco inicio etapa nativa nidina")
UNIDADES = {"kg": "kg", "g": "kg", "l": "l", "ml": "l", "ud": "ud", "lv": "lv", "env": "env"}
QUITAR = {"de", "del", "la", "el", "los", "las", "y", "d", "al", "i"}
CADENAS = re.compile(r"\b(hacendado|deliplus|bosque verde|condis|consum|eroski|bonpreu|esclat|carrefour|alcampo|auchan|plusfresc|ametller|bonarea|alteza|compy|dia lactea|seleqtia)\b")
NO_COMIDA = re.compile(r"mascota|animal|perro|gato|bebe|infantil|potito|papilla|panal|parafarmacia|fitoterapia|cuidado|cosmet|perfum|higiene|maquillaje|"
                       r"limpieza|hogar|lejia|lavado|lavavajilla|limpia|insecticida|jardin|depila|afeitado|corporal|ambientador|celulosa|drogueria|bazar|menaje|juguet")
FRIO = re.compile(r"congela[dt]|helado")
# categorías donde no hay fruta, verdura o carne fresca, aunque el nombre lo parezca ("Tomate frito", "Judías verdes" de bote)
NO_FRESCO = re.compile(r"conserv|encurtid|zumo|refresco|postre|mermelada|melmelada|congela[dt]|salsas|fruita seca|almivar|plats|llegums|brous|platos preparad|snack|aperitiv|aceituna|especia|bebida|aguas|infusion|cereal|dulce|azucar|"
                       r"bodega|licor|yogur|helado|caldo|cremas|dietetic|panes|bolleria|arroz|legumbres|aceite|gaseosa|secos|cervez")
NO_CARNE = re.compile(r"conserv|platos|plats|precuinat|^(?!carne).*charcut|pizza|caldo|pasta|snack|salsas|sushi|precocinad")
NO_CONSERVA = re.compile(r"^(?!.*(conserv|encurtid)).*\b(verdura|hortaliza|fruta|frescos)")  # champiñón fresco: no es el de lata
NO_CATEGORIA = {"🥫": NO_CONSERVA, "🍎": NO_FRESCO, "🥬": NO_FRESCO, "🍗": NO_CARNE, "🐟": NO_CARNE}
NO_GRANEL = re.compile(r"\b(\d+([.,]\d+)?\s?(kg|kilos?|g|gr|grs)\b|malla|bolsa|caja|bandeja|paquete|pack|bote|lata|saco|unidad|uds?\b)")
MEDIDA_PIEZA = re.compile(r"\bal corte\b|\bmas \d+ ?g\b|\bpieza \d a \d ?kg\b")  # "calamar de más de 400 g": es a precio por kilo
PIEZA_GRANDE = re.compile(r"\bxxl\b|\bformato (ahorro|familiar)\b|\bcuartos\b|\bmitades\b|\benter[oa]s?\b|\bpieza \d a \d ?kg\b")  # va a precio por kilo, pero no te venden 300 g
LAVADOS = re.compile(r"(\d{2,3})\s*(?:lavado|lav\b|dosis|ld\b|cacito)")
NUM_UD = re.compile(r"(\d+)\s*(?:x\s*)?(?:unidad|uds?\b|u\b|un\b|pastilla|capsula|rollo|bolsita|sobre|compresa|panal|toallita|disco|filtro|infusion|servilleta|bolsa|pieza|paquete)")


def _parte(p: str, anclas: bool = True) -> tuple[bool, re.Pattern]:
    """'^pan_molde' -> (empieza, r'pan molde'); 'sal=' -> palabra completa."""
    ini = p.startswith("^")
    p = p.lstrip("^")
    fin = r"(?![a-z0-9])" if p.endswith("=") else ""
    p = re.escape(p.rstrip("=").rstrip("_")).replace("_", " ")
    return ini, re.compile((r"^" if ini else r"(?<![a-z0-9])") + p + fin)


# sinónimos que son marcas: quien escribe "coca cola" quiere esa marca, no el refresco de cola más barato
MARCAS = set("""cacaolat; activia; actibi; la lechera; el caserio; philadelphia; queso philadelphia; levadura royal; cola cao; colacao; nesquik; nocilla; nutella; avecrem;
nescafé; nescafe; chocapic; cereales chocapic; choco krispies; special k; doritos; coca cola; cocacola; coca-cola; pepsi; coca cola zero; cocacola zero; coca-cola zero; coca cola light;
fanta de naranja; fanta; fanta de limón; la casera; casera; vichy; aquarius; red bull; monster; martini; mimosín; fairy; cristasol; kh7; kh-7; pato wc; scotch-brite; papel albal; colgate;
listerine; gillette""".replace("\n", " ").split("; "))


def _incluye(txt: str) -> list[list[list[tuple[bool, re.Pattern]]]]:
    return [[[_parte(a) for a in w.split("/")] for w in alt.split()] for alt in txt.split("||") if alt.strip()]


def _slug(s: str, plain) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", plain(s)))


def cargar(plain) -> list[dict]:
    """Lee la tabla. `plain` quita acentos y pasa a minúsculas."""
    out, ids = [], set()
    for grupo, filas in GRUPOS.items():
        for fila in filas.strip().splitlines():
            c = [x.strip() for x in re.split(r"(?<!\|)\|(?!\|)", fila)]
            c += [""] * (6 - len(c))
            emoji, nombre = c[0].split(" ", 1)
            cant = [x.strip() for x in c[1].split(";")]
            m = re.fullmatch(r"([\d.]+) (\w+)", cant[0])
            q, u = float(m[1]), m[2]
            if u in ("g", "ml"):
                q /= 1000
            lab = n0 = None
            for x in cant[1:]:
                if x.startswith("x"):
                    n0 = int(x[1:])
                elif mm := re.fullmatch(r"(\d+) (.+)/(.+)", x):
                    lab = [int(mm[1]), mm[2], mm[3]]
            op = dict((o.split("=") + [True])[:2] for o in c[5].split())
            exc = c[3].replace("LECHE", LECHE).split()
            g = {"id": _slug(nombre, plain), "name": nombre, "emoji": emoji, "group": grupo, "q": round(q, 4), "u": UNIDADES[u], "lab": lab, "n0": n0 or 1,
                 "inc": _incluye(plain(c[2])), "exc": [_parte(e)[1] for e in plain(" ".join(exc)).split() if not e.startswith("#")],
                 "frio": True if "frio" in op else False if "#frio" in exc or "nofrio" in op else None,
                 "syn": [s.strip() for s in c[4].split(";") if s.strip()], "pz": float(op["pz"]) if "pz" in op else None, "peso": "peso" in op,
                 "min": float(op["min"]) if "min" in op else None, "max": float(op["max"]) if "max" in op else None, "packs": "packs" in op,
                 "comida": not grupo.startswith(("🧽", "🧴", "👶")), "nocat": NO_CATEGORIA.get(grupo[0]), "entero": grupo[0] in "🍎🥬",
                 "dosis": float(op["dosis"]) if "dosis" in op else None}
            assert g["id"] not in ids, g["id"]
            ids.add(g["id"])
            out.append(g)
    return out


class Textos:
    """Nombre de un producto listo para comparar: sin marca, sin acentos, en castellano y sin 'de', 'la'…"""

    def __init__(self, plain, strip_brand, ca_es):
        self.plain, self.strip_brand, self.ca = plain, strip_brand, ca_es

    def limpia(self, s: str, catalan: bool) -> str:
        s = CADENAS.sub(" ", s)
        w = [self.ca.get(x, x) if catalan else x for x in re.findall(r"[a-z0-9ñ%+.,&-]+", s)]
        s = " ".join(x.strip(".,-") for x in w if x.strip(".,-") and x not in QUITAR)
        return re.sub(r"\bqueso(.*)\bsemidesnatada\b", r"queso\1semicurado", s)

    def __call__(self, r: dict, brand: str, catalan: bool) -> tuple[str, str, str]:
        cat = self.plain(f"{r.get('category') or ''} {r.get('subcategory') or ''}") + (" congelado" if r["store"] == "lasirena" else "")  # todo es congelado, aunque no lo diga
        sin, _ = self.strip_brand(r["name"], brand or r.get("brand"))
        return self.limpia(sin, catalan), self.limpia(self.plain(r["name"]), catalan), cat


def vale(g: dict, t: str, full: str, cat: str) -> bool:
    """¿Es este producto el genérico g? t = nombre sin marca; full = nombre completo; cat = categoría de la cadena."""
    if (g["comida"] and NO_COMIDA.search(cat)) or (g["nocat"] and g["nocat"].search(cat)):
        return False
    frio = bool(FRIO.search(full) or FRIO.search(cat))
    if g["frio"] is not None and g["frio"] != frio:
        return False
    if g["entero"]:  # fruta y verdura: "Fanta naranja" sin la marca empieza por naranja, pero no es fruta
        t = full
    if not any(all(any((rx.search(t) or rx.search(full)) for _, rx in alts) for alts in regla) for regla in g["inc"]):
        return False
    return not any(rx.search(t) or rx.search(full) for rx in g["exc"])


def medida(g: dict, r: dict, full: str) -> tuple[float, bool] | None:
    """Cantidad del envase en la unidad del genérico y si se vende al peso. None si no se puede saber."""
    u, size, su, ppu, price = g["u"], r.get("size"), r.get("size_unit"), r.get("price_per_unit"), r["price"]
    ref = r.get("reference_unit")
    if r.get("packaging") == "granel" and not g["peso"]:  # "nuggets" o "croissants" de mostrador, a precio por kilo: no sabemos cuánto te llevas
        return None
    packs = int(m[1]) if (m := re.fullmatch(r"Pack-(\d+)", r.get("packaging") or "")) else 1
    if not size and ppu and ref in ("kg", "l"):
        size, su = round(price / ppu, 3), ref
    if u == "env":
        return float(packs), False
    if u == "lv":
        if m := LAVADOS.search(full):
            return float(m[1]), False
        if ref in ("lv", "ud") and ppu and 10 <= price / ppu <= 200:  # cápsulas: una por lavado
            return float(round(price / ppu)), False
        if size and su in ("kg", "l") and g["dosis"]:  # sin dato de lavados: se calcula por la cantidad
            return float(round(size / (g["dosis"] * (0.55 if "concentrad" in full and g["dosis"] > 0.03 else 1)))), False
        return None
    if u == "ud":
        if ref in ("docena", "dc", "dz") and ppu:
            n = price / ppu * 12 if ref == "docena" else size if su == "ud" else None
            return (float(round(n)), False) if n else None
        if su == "ud" and size and size > 1:
            return float(size), False
        m = NUM_UD.search(full)
        if m and int(m[1]) > 1:
            return float(m[1]), False
        if ref == "ud" and ppu and price / ppu > 1.5:  # "0,19 €/ud": 20 cápsulas
            return float(round(price / ppu)), False
        if su == "ud" and size:
            return float(size), False
        if size and su == "kg" and g["pz"]:
            return max(1.0, float(round(size / g["pz"]))), False
        return None
    if su == "ud" and size:
        return (round(size * g["pz"], 3), False) if g["pz"] else None
    if not size or su not in ("kg", "l"):
        return None
    granel = r.get("packaging") == "granel" or g["peso"] and su == "kg" and r["store"] != "mercadona" and ("granel" in full or (size == 1 and not NO_GRANEL.search(MEDIDA_PIEZA.sub("", full))))
    if granel and g["q"] < 1 and PIEZA_GRANDE.search(full):
        granel = False  # como mínimo, 1 kg
    return float(size), granel


def clasificar(rows: list[dict], brands: list[str], plain, strip_brand, ca_es, catalanas: set[str]) -> tuple[list[dict], dict]:
    """Para cada genérico, los productos que valen: [(índice, cantidad, al peso)]."""
    gens, textos = cargar(plain), Textos(plain, strip_brand, ca_es)
    prep = [textos(r, b, r["store"] in catalanas and not r.get("flyer")) for r, b in zip(rows, brands)]
    for g in gens:
        g["p"] = []
        pre = re.compile("|".join(rx.pattern for regla in g["inc"] for _, rx in regla[0]))  # descarte rápido: sin su primera palabra no hay nada que mirar
        for i, r in enumerate(rows):
            t, full, cat = prep[i]
            if not (pre.search(t) or pre.search(full)) or not vale(g, t, full, cat) or g["id"] in r.get("no_es", ()):   # no_es: corregido a mano
                continue
            m = medida(g, r, full)
            if not m or not m[0] or (g["min"] and m[0] < g["min"] and not m[1]) or (g["max"] and m[0] > g["max"] and not m[1]):
                continue
            if g["packs"] and not re.fullmatch(r"Pack-\d+", r.get("packaging") or "") and not re.search(r"\b\d+\s?(x|unidad|uds?|briks?|botellas?)", full):
                continue
            g["p"].append((i, m[0], m[1]))
    return gens, {i: p[0] for i, p in enumerate(prep)}


def cadenas_raras(gens: list[dict], rows: list[dict], minimo: int = 20) -> dict[str, float]:
    """Cadenas cuyos precios no cuadran con los de las demás (un lector que confunde el precio del envase con el del kilo).

    Compara el precio por kilo, litro o unidad de cada genérico con la mediana del resto de cadenas."""
    ratios: dict[str, list[float]] = {}
    for g in gens:
        por: dict[str, float] = {}
        for i, medida, _ in g["p"]:
            s, u = rows[i]["store"], rows[i]["price"] / medida
            por[s] = min(u, por.get(s, u))
        for s, u in por.items():
            otros = [v for t, v in por.items() if t != s]
            if len(otros) >= 2:
                ratios.setdefault(s, []).append(u / median(otros))
    return {s: round(m, 2) for s, r in ratios.items() if len(r) >= minimo and not 0.5 <= (m := median(r)) <= 2}


def para_web(gens: list[dict], rows: list[dict]) -> tuple[list[dict], list[str]]:
    """Genéricos en el formato compacto de catalog.json (lo lee web/motor.js) y nombres de los grupos."""
    grupos, out = list(GRUPOS), []
    for g in gens:
        d = {"i": g["id"], "n": g["name"], "e": g["emoji"], "g": grupos.index(g["group"]), "u": g["u"], "q": g["q"],
             "s": [x for x in g["syn"] if x not in MARCAS], "p": [i for i, _, _ in g["p"]]}
        if b := [x for x in g["syn"] if x in MARCAS]:
            d["b"] = b
        if g["pz"] and g["peso"]:
            d["k"] = g["pz"]  # kilos de una pieza: "6 manzanas"
        if g["lab"]:
            d["l"] = g["lab"]
        if g["n0"] > 1:
            d["d"] = g["n0"]
        if z := {str(k): round(m, 3) for k, (i, m, _) in enumerate(g["p"]) if m != rows[i].get("size") or rows[i].get("size_unit") != g["u"]}:
            d["z"] = z  # cantidad en la unidad del genérico, cuando no es la del producto
        if w := [k for k, (_, _, granel) in enumerate(g["p"]) if granel]:
            d["w"] = w  # al peso
        out.append(d)
    return out, grupos
