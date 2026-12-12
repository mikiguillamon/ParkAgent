# ParkAgent · Segunda entrega web

12 de diciembre de 2026 · Barcelona · Piloto local para Visitante y Reparto · [Arranque](../README.md) · [Primera entrega](entrega-web.md)

## Hacer una consulta

1. Abre [Explorar](http://127.0.0.1:8767/). Sustituye el ejemplo Ali Bei, 42 por una dirección, un barrio, unas coordenadas o un enlace. Puedes usar tu posición una vez o pulsar en el mapa. Comprueba el punto que ha interpretado el buscador. Un barrio, un tramo del callejero y el centro de un recinto son aproximaciones.
2. Elige «Ahora» o indica fecha y hora de llegada. Fija la salida o pulsa una duración. En móvil, toca la línea del horario para editarlo. Se usa la hora de Barcelona, hasta 168 horas reales de estancia. Si una hora se repite o desaparece por el cambio horario, elige otra.
3. En «Mi vehículo», selecciona distintivo y perfil. Si haces reparto, declara la autorización DUM y si vas en turismo cuando corresponda. La altura es opcional, en centímetros. El perfil se recuerda en el navegador solo si marcas la casilla.
4. Compara calle y parking en el mismo radio, de 150 m a 1 km. El mapa destaca la opción seleccionada en la lista. Elige precio o cercanía. La distancia es en línea recta al tramo o al punto del recinto. No se estiman minutos a pie. El recuento incluye opciones por comprobar y deja fuera las descartadas, que puedes consultar aparte.
5. En la ficha, comprueba los avisos, las fuentes y el desglose. Cambia las horas para recalcular y conservar la entrada elegida. «Explorar» permite elegir un plan B sin repetir la búsqueda. Abrir la ruta no inicia el estacionamiento.
6. Tras estacionar, pulsa «He aparcado aquí». «Mi aparcamiento» guarda el lugar en este navegador, muestra tiempo restante y permite ir a pie al destino o volver al coche. Cuando termines, finaliza la sesión. Los recordatorios requieren que la aplicación esté activa.

**Comprueba siempre la señal, las condiciones del recinto y el importe antes de pagar.** El mapa no confirma el permiso en calle, el acceso efectivo, el precio final ni una plaza libre. El [simulador](entrega-web.md) sigue utilizando ejemplos ficticios. La calculadora y las observaciones reales no publican reglas del motor.

## Ejemplos reproducibles

En una copia limpia se incluye el inventario municipal. Las tarifas y observaciones complementarias privadas del Mac no se distribuyen. Los recuentos de la segunda entrega describen esa instalación local. En el repositorio hay 70 centros con indicio municipal de rotación y 13 incidencias municipales de recintos. La ausencia de una tarifa se presenta como importe desconocido.

La prueba de navegador usa precios y accesos inventados mediante `python -m tests.simulation`. No utilices esa simulación para planificar un trayecto real. Comprueba el cambio de duración, la entrada seleccionada, el tope diario de la calculadora privada y el conflicto del sábado en el tramo 8999.

## Cobertura y fuentes

| Medida | Corte local |
|---|---|
| Vía pública | 10.469 tramos en 67 barrios. En la consulta de ejemplo al evaluar **toda la ciudad**, 6.881 dan una estimación, 5.996 verdes y 885 azules. Ninguna estimación acredita permiso. |
| Inventario de recintos | 555 registros municipales distintos. Se muestran 478 con acceso general y turismos en 50 barrios. Se separan acceso y titularidad. |
| Rotación | 74 con indicio municipal o tarifa de rotación observada. Los otros 404 requieren comprobación. |
| Horarios | 379 de los 478 tienen una plantilla reconocida sin alerta municipal. Quedan fuera del cálculo automático los horarios complejos o con avisos. |
| Tarifas | 34 precios publicados para turismos, 25 de BSM y 9 de Saba. En la hora de ejemplo hay otros 39 centros de rotación sin tarifa utilizable y uno con horario indeterminado. |
| Entradas | 34 direcciones de vehículo en 25 recintos. En 11 coincide calle y número con un único punto municipal. Para las otras 23 se envía la dirección. Ninguna rampa se ha inspeccionado. |
| Salidas peatonales y ocupación | Sin ubicación peatonal acreditada ni fuente abierta de plazas libres integrada. Para volver a pie se avisa cuando se usa el recinto. La capacidad no informa de la ocupación. |

El [catálogo municipal de aparcamientos B11](https://opendata-ajuntament.barcelona.cat/data/dataset/aparcaments-bcn), publicado por el Ayuntamiento de Barcelona, se usa bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). El [manifiesto](auditoria/parkings/2026-12-12/b11.json) registra atribución, URL, identificadores, licencia, tamaños y huellas SHA-256. Se comprobaron CSV y JSON. Se normalizó el JSON por su detalle de direcciones, atributos y clasificaciones. El [extracto](auditoria/parkings/2026-12-12/inventario.json) omite contactos y campos ajenos a la consulta. La distribución indica modificación en octubre de 2023. El JSON descargado el 12/12/2026 mide 36.956.387 bytes frente a los 36.890.508 del catálogo. Se conserva la huella de los bytes recibidos. Ni esa fecha de distribución ni la modificación individual ni la descarga acreditan vigencia.

Se identifica cada instalación por `register_id`. Se exigen las etiquetas de acceso general y turismos, se excluyen el acceso restringido y la ficha específica de bus. Se busca la indicación de rotación o evidencia de tarifa de turismo del mismo centro. No se fusionan centros cercanos ni se asignan las direcciones secundarias como entradas por proximidad.

Las observaciones privadas de operadores contienen datos puntuales con URL y momento de consulta. Se guardó la huella de las fichas BSM descargadas. Para las consultas manuales a Saba se conservan la referencia y el dato observado. Se consultaron las condiciones de [BSM](https://bsmsa.cat/es/aviso-legal-i-privacidad) y [Saba](https://www.saba.es/es/aviso-legal). No se presume licencia abierta para sus contenidos. No se publican las páginas ni se contratan servicios. Se descartó la ocupación de SMOU al no disponer de un canal abierto verificado para este uso. Se excluyen del comparador las ofertas de reserva, bonos, abonos y descuentos condicionados. Quedan documentadas las [lagunas y mejoras posibles](datos-pendientes.md).

## Criterios de cálculo

- **Calle.** Los identificadores y códigos de B03 se cruzan con las tarifas de no residentes de [AREA Azul](https://areaverda.cat/es/informacion/tipos-de-plazas/area-azul) y [AREA Verde](https://areaverda.cat/es/informacion/tipos-de-plazas/area-verde), el distintivo y el [calendario municipal](https://ajuntament.barcelona.cat/calendarifestius/es/) de 2026 y 2027. Se conserva la observación fechada en local. Se prorratea una franja íntegra sin recargos. Ante el máximo ambiguo de azul A se calcula hasta 60 min. Azul B, MA2 y MB2 admiten hasta 120 min en el modelo, MA1 hasta 60. Los huecos, los conflictos, las reservas y las obras que afectan a la estimación dejan el total indeterminado. Un hueco nunca se interpreta como gratuidad.
- **Recintos.** Se evalúan entrada y salida por separado con el horario publicado y se exige apertura continua para estimar una pernocta. Si hay alturas distintas, se filtra por la menor conocida. Para 60 min se usa el precio publicado para esa duración. Para otras estancias se aplica el precio por minuto del mismo centro y producto, suponiendo tarifa constante sin mínimos, recargos ni topes. Se muestra como estimación.
- **Calculadora privada.** Usa la estancia de la ficha y los valores que escribas. Cobra cada fracción iniciada una vez aplicado el mínimo. Con tope diario reinicia fracciones, mínimo y tope a medianoche de Barcelona. Sin tope calcula un periodo continuo. No guarda la tarifa ni cambia el orden de resultados.
- **Precisión.** El [calculador](../services/app/prices.py) mide minutos transcurridos en UTC y redondea una vez al céntimo más cercano, con medio céntimo hacia arriba. Admite cambios de tarifa entre intervalos contiguos. Si hay un intervalo sin cubrir devuelve importe desconocido.

## Compartir y navegar

El [lector local](../services/app/ui/locations.js) admite texto, coordenadas en orden latitud y longitud, destinos de rutas y enlaces con pin o dirección. Reconoce fichas de negocio de Google cuando incluyen datos localizables. Distingue el pin de Google del centro de la vista. Comprueba el punto contra los polígonos municipales y pide elegir si se reciben varios puntos. Los enlaces acortados y los identificadores opacos sin dirección útil requieren pegar el enlace largo, una dirección o elegir en el mapa. No sigue redirecciones ni consulta un geocodificador externo.

El [manifiesto](../services/app/ui/manifest.webmanifest) declara [Web Share Target](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest/Reference/share_target) para instalaciones compatibles. Al recibir texto o URL se limpia la barra de direcciones. El servidor escucha en el propio Mac. La búsqueda funciona sin enviar el destino a los navegadores externos. Solo al abrir un enlace se visita el proveedor elegido.

Los enlaces de conducción usan [Waze](https://developers.google.com/waze/deeplinks), [Google Maps](https://developers.google.com/maps/documentation/urls/get-started) y [Mapas de Apple](https://developer.apple.com/documentation/mapkit/unified-map-urls). Se puede copiar la ubicación. Google y Apple ofrecen los trayectos a pie al destino original y de vuelta al vehículo. Se mantiene la entrada para volver en coche. La integración con el menú del sistema, el GPS y la apertura real en aplicaciones de iOS o Android quedan pendientes de prueba física. El piloto no requiere instalar atajos ni exponer el Mac a la red.

## Revisión e inventario

El [flujo de revisión](adr/0002-revision-continua.md) incorpora 90 incidencias de recintos. Hay 12 accesos contradictorios, una dirección con coordenadas fuera del ámbito, 33 precios con distinto alcance, 25 diferencias entre hora y minuto, 9 discrepancias de altura y 10 de capacidad. Por ejemplo, el [expediente de Cambó](http://127.0.0.1:8767/revision#BCN%3AP-92086029366%3Aparking_height_cm) distingue modificación municipal de consulta del operador. Comunidad admite avisos locales y retirada. Los avisos y el archivo mantienen separadas las reglas revisadas.

`python -m services.ingestion.parking` lee el extracto incluido. Con `--extract`, usa el original local verificado en `Data/raw/BCN/sha256` y rechaza sustituir un extracto distinto. Para analizar un corte futuro, prepara otro directorio fechado con manifiesto y observaciones, conserva el original por huella y pasa `--directory ruta/AAAA-MM-DD --extract`. El comando calcula métricas sin activar el corte. Revisa los cambios del esquema, las licencias y las pruebas antes de actualizar la referencia `CUT`. La versión de recintos se calcula con el manifiesto, el extracto y las observaciones de operador. El histórico de la calle conserva su versión aparte.

## Pruebas ejecutadas

El 12/12/2026 pasaron 74 pruebas de Python, 6 de JavaScript, las dos comprobaciones de Ruff y la reproducción binaria del extracto. Desde la raíz, con los datos preparados según el [README](../README.md) y Node.js 24, se pueden repetir con estos comandos.

```sh
.venv/bin/python -m services.ingestion.parking --extract
.venv/bin/python -m unittest discover
.venv/bin/ruff check services tests
.venv/bin/ruff format --check services tests
node --test tests/locations.test.mjs
```

[Playwright](../tests/web.playwright.js) recorrió la aplicación en Chrome a 1420 × 900, 390 × 844 y 320 × 680, con castellano y catalán. Comprobó fechas, cálculo manual, cambio de entrada, plan B, perfiles, altura, enlaces de negocio y navegación, ubicación compartida, sesión, Pau Claris, revisión, Comunidad y cobertura. Se inspeccionaron los destinos generados sin abrir aplicaciones externas. No se detectaron peticiones externas ni errores de página en el recorrido. Se puede repetir en este Mac con dos terminales y una sesión de navegador limpia.

```sh
mkdir -p output/playwright/v2
.venv/bin/python -m tests.simulation
```

```sh
cd output/playwright/v2
export PLAYWRIGHT_CLI_SESSION=parkagent02
PWCLI="$HOME/.codex/skills/playwright/scripts/playwright_cli.sh"
"$PWCLI" open http://127.0.0.1:8772/ --browser chrome
"$PWCLI" run-code --filename=../../../tests/web.playwright.js
"$PWCLI" close
```

Las capturas quedan en la carpeta de la prueba. Detén el servidor de simulación con Control+C. Las pruebas de escritura usan bases temporales o de simulación. La base de trabajo queda reservada para la ingesta real y las revisiones del equipo.
