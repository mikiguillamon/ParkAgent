# Aparcamiento y plazas recientes en otros municipios

La [consulta regional](https://park-stage.mikiguillamon.com/municipios) permite filtrar por nombre o calle y ordenar por distancia en línea recta al activar el GPS. La ubicación se usa en la pestaña. Abre una fila para enviar a Waze, Google Maps o Mapas de Apple las coordenadas del lugar elegido. Los puntos son aproximados. Comprueba el acceso, la señal, las condiciones y el horario.

Los tres inventarios se consultan sin cuenta y conservan sus identificadores de origen. Se mantienen independientes del motor temporal de Barcelona. Las cantidades de plazas del inventario son capacidades. Solo las lecturas recientes de Vigo muestran plazas libres. Ninguno de estos recuentos entra en el orden de precios ni confirma permiso o plaza a la llegada.

| Vista | Cobertura del extracto del 12/12/2026 | Prueba |
|---|---|---|
| [AMB · P+R](https://park-stage.mikiguillamon.com/municipios?city=AMB) | 8 estaciones de intercambio, con el corredor de transporte y la capacidad nominal. | Busca Cornellà y comprueba las condiciones de validación. |
| [Girona](https://park-stage.mikiguillamon.com/municipios?city=GIR) | 378 registros seleccionados de 1.049 geometrías. | Selecciona «Gratuitas» y busca «8 de març». Cambia a zona azul o verde tras vaciar la búsqueda. |
| [Vigo](https://park-stage.mikiguillamon.com/municipios?city=VGO) | 12 parkings del inventario municipal de ocupación. | Pulsa «Actualizar plazas» y prueba «Con plazas libres». Si caducan los datos desaparecerán los recuentos. |

## Fuentes y términos

**Producte derivat de CC-BY 4.0 amb.cat · Àrea Metropolitana de Barcelona.** La [capa 0 de estaciones](https://geoportal.amb.cat/geoserveis/rest/services/aparcaments_intercanvi/MapServer/0) se reutiliza según [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se seleccionan campos y se normalizan espacios. Antes de cada descarga, ParkAgent comprueba la atribución indicada por `AccessConstraints` en los [metadatos WFS](https://geoportal.amb.cat/geoserveis/services/aparcaments_intercanvi/MapServer/WFSServer?SERVICE=WFS&REQUEST=GetCapabilities). Véanse las [condiciones de IDEAMB](https://www.amb.cat/s/web/area-metropolitana/dades-espacials/sobre-la-plataforma.html) y las [condiciones de uso de las estaciones](horarios.md#aparcamientos-de-intercambio).

**Ajuntament de Girona · UMAT.** La [cartografía de aparcamientos](https://umat.girona.cat/apps/api/descarrega/items/184/) incluye un servicio WFS. La [política de reproducción](https://umat.girona.cat/legal.html) declara de dominio público los datos municipales de elaboración propia. Se comprobó el número total de elementos antes de extraer un punto interior de cada polígono incluido y transformarlo de EPSG:25831 a longitud y latitud. La consulta conserva el `objectid`. La fecha del servicio WFS y la de descarga no acreditan el día de inspección o de vigencia de las señales.

- Hay 34 áreas de tipo `Grans bosses` con prioridad general, `cost=Gratuït` y `regulat=no`. Se incluyen únicamente las 30 de titularidad pública. El dato de gratuidad es una observación del catálogo. No se convierte en un precio de estancia.
- Se incluyen 140 registros azules de pago con prioridad general y 187 verdes de pago con preferencia de residentes. La selección exige titularidad pública y regulación indicada. Se omiten las combinaciones fuera de esos perfiles.
- Se muestran 21 aparcamientos de superficie o subterráneos de pago de uso general. La capacidad de dos de ellos queda sin determinar. Se excluyen reservas y aparcamientos sin rotación indicada como general. Para calcular una estancia habría que acreditar tarifa, destinatario y periodo aplicable por instalación o zona.

**Concello de Vigo.** Contiene información de [Datos en tiempo real de ocupación de parkings en la ciudad](https://datos-ckan.vigo.org/dataset/t-parking-real), disponible bajo [Open Data Commons Attribution License 1.0](https://opendatacommons.org/licenses/by/1-0/). Esta licencia se conserva para el extracto de Vigo. El [registro CKAN](https://datos-ckan.vigo.org/api/3/action/package_show?id=b497174d-71a8-40bc-93fc-e45ad9cd11e3) declara `odc-by` para el conjunto y el recurso `688617de-f51a-4253-9feb-929a7ca7d3e5`. Se contrastaron la [ficha de datos.gob.es](https://datos.gob.es/es/catalogo/l01360577-datos-en-tiempo-real-de-ocupacion-de-parkings-en-la-ciudad) y el [aviso municipal](https://datos.vigo.org/aviso-legal/). La adaptación ordena y selecciona los campos y presenta por separado el inventario y los recuentos. El portal general contempla distintas licencias según el recurso. Aquí se usa la indicada expresamente en las dos fichas del conjunto. La fecha del 06/11/2026 corresponde a metadatos. ParkAgent realiza la adaptación de forma independiente, sin patrocinio municipal.

## Cómo se valida una lectura

La lista inicial se carga desde el [extracto con huella](../services/regional/places.json). La petición a `/api/municipios?live=vigo` consulta desde el servidor el [JSON municipal](https://datos.vigo.org/data/trafico/parkings-ocupacion.json) con URL fija y sin datos del visitante. Límite de una descarga cada tres minutos por proceso, incluso si falla. La descripción de la ficha indica tres minutos y su campo de frecuencia indica un día. Por ello la vigencia operativa se evalúa registro a registro. La caché permanece solo en memoria y la respuesta incluye la huella y la fecha de recuperación.

1. Se exige el conjunto completo de identificadores revisados, sin duplicados. Se comprueban `id_parking`, `id`, nombre y coordenadas. Un error de formato, de transporte o de identidad suspende la capa dinámica. La web sigue mostrando el inventario local.
2. La hora `fechahora` carece de desfase. Se interpreta como hora civil de Vigo, Europe/Madrid. Se omiten horas repetidas, inexistentes, futuras o con seis minutos de antigüedad o más. El umbral es una decisión del piloto. Se vuelve a comprobar al entregar, al volver a la pestaña y al alcanzar la caducidad en pantalla.
3. Se muestra `plazaslibres` sobre `totalplazas` de la misma fila. El denominador puede variar entre lecturas. El porcentaje de ocupación publicado debe ser coherente con ambas cantidades, con tolerancia inferior a un punto porcentual por redondeo. Cero es un recuento explícito, un valor negativo queda sin lectura. Se excluyen las observaciones inválidas del filtro de plazas libres.
4. El 12/12/2026 a las 19:22:49 de Madrid, la comprobación del adaptador devolvió 11 lecturas recientes de 12. A las 19:26:59, la consulta del navegador devolvió 10 de 12 y 5 con disponibilidad positiva. Estos resultados describen comprobaciones pasadas y no permiten predecir la ocupación futura.

## Renovar y revisar

El [actualizador de ParkAgent](../services/delivery/update.py) comprueba semanalmente los inventarios de Girona, Vigo y AMB. En el primer ciclo sin historial regional también se ejecuta esta comprobación. Si una fuente falla, se conserva su revisión anterior, se completan las demás y se vuelve a intentar en el siguiente ciclo. El panel interno de operaciones muestra el resultado por fuente. El contador de diferencias incluye altas, bajas y modificaciones respecto al catálogo distribuido. La advertencia de cesión de Girona tiene su propio expediente.

La [ingesta](../services/regional/catalog.py) solo usa las URL públicas fijadas en el código, con HTTPS, límites de tiempo y tamaño y sin redirecciones. Girona y Vigo mantienen las condiciones documentadas y se contrasta su identidad con el extracto revisado. AMB exige un GeoJSON completo de puntos, `id` y `OBJECTID` coincidentes y únicos, nombre, corredor, coordenadas locales y capacidad positiva. Se detiene la importación de ese ámbito si el total recibido o la selección de registros cae más de un 10 % o crece más de un 25 % respecto al extracto. Estos umbrales de control ayudan a detectar respuestas truncadas.

La prueba del 12/12/2026 a las 21:38 de Madrid, en bases temporales, obtuvo 378 registros de Girona, 12 de Vigo y 8 de AMB. Los registros seleccionados coincidieron con los catálogos de referencia. Los recuentos en vivo de Vigo se tratan por separado.

Para adelantar una comprobación en el Mac o revisar la cola de un ámbito, usa el [flujo local de revisión](adr/0002-revision-continua.md).

```sh
.venv/bin/python -m services.regional.review GIR --refresh
.venv/bin/python -m services.regional.review VGO --refresh
.venv/bin/python -m services.regional.review AMB --refresh
.venv/bin/python -m services.regional.review GIR
```

El [adaptador de revisión](../services/regional/review.py) compara el inventario proyectado con el extracto distribuido y usa un registro `Ledger` independiente por municipio en `Data/review/regional-<código>.sqlite3`. Los originales quedan en `Data/raw/<código>/<sha256>`. Cada expediente conserva el ID municipal, los dos registros o su ausencia, procedencia, huellas y fechas de descarga. El candidato descargado después carece de precedencia normativa. `--inspect ID` muestra el historial y `--action take --revision N` inicia la revisión del expediente indicado con `--inspect`. Para archivar se exige además `--reason` según los motivos de revisión. Un cambio material o una reaparición reabre el mismo expediente. La desaparición vuelve a revisión. El archivo, la descarga y las observaciones de plazas nunca activan un catálogo ni una regla. Los cambios de ID requieren comprobar la equivalencia por separado.

Las respuestas web no escriben expedientes. Un lote dinámico incompatible queda rechazado. El ciclo semanal vuelve a contrastar los identificadores. La capa de Vigo no se reanuda con un ID desconocido hasta revisar el inventario. La renovación publicable requiere reconstruir `places.json` mediante `extract` y `encode`, revisar los cambios y sustituir la huella `PIN` en la misma revisión de código. AMB tiene su [propio lector y huella](../services/regional/interchange.py). Un expediente como `AMB:83:regional_record` conserva la capacidad y la ubicación de ambas versiones aunque se archive la tarea.

Las pruebas portátiles funcionan sin consultar las fuentes. El [recorrido de navegador](../tests/regional.playwright.js) usa una respuesta simulada en el servidor temporal de datos abiertos de 8773.

```sh
.venv/bin/python -m unittest tests.test_regional tests.test_regional_refresh tests.test_interchange tests.test_girona
.venv/bin/ruff check services/regional tests/test_regional*.py
.venv/bin/ruff format --check services/regional tests/test_regional*.py
```

## Qué queda por contrastar

La [descarga de Terrassa](https://opendata.terrassa.cat/es/dataset/mapa-aparcaments-de-terrassa) devolvió una comprobación interactiva. La [capa de Sant Boi](https://cartoweb.santboi.cat/server/rest/services/OD/Mobilitat_aparcaments/FeatureServer/1) presenta datos de aparcamientos, pero no se confirmó la licencia del recurso. En [València](https://opendata.vlci.valencia.es/es/dataset/parkings), las horas de los últimos datos de ocupación inspeccionados quedaban fuera del margen de frescura. No se incorporaron estas tres fuentes. Conviene retomarlas cuando exista una descarga automática reutilizable con alcance documentado y, para ocupación, marcas temporales recientes. Incorporarían destinos y permitirían distinguir plazas observadas de la capacidad publicada. En Barcelona y Girona siguen pendientes lecturas equivalentes por instalación. No se han enviado solicitudes.

## Girona en las entregas 13 a 20

Revisión de escritorio del 12/12/2026. Abre [Girona en el simulador de datos abiertos](http://127.0.0.1:8773/municipios?city=GIR) y pulsa **Consultar horarios y tasas de Girona**. Prueba el sábado 12 de diciembre de 16 a 17 h. El filtro **Gratis según ficha** sigue refiriéndose a la etiqueta cartográfica. El cálculo independiente contrasta cuatro regímenes de calle, sin asignarlos a una plaza por proximidad.

### Aparcamientos de superficie

Las 30 fichas públicas de uso general clasificadas como gratuitas carecen de horario en el [WFS de UMAT](https://umat.girona.cat/apps/api/descarrega/items/184/). Se mantuvo la atribución y se comprobaron las [condiciones de reproducción](https://umat.girona.cat/legal.html). Dos áreas llamadas Ribes del Ter, 43903 y 44148, tienen geometrías distintas, sin solape y separadas al menos 114,68 m según las coordenadas proyectadas. Se conservan por ID sin sumar capacidades por nombre.

El ID 43975 indica a la vez uso general y cesión al Girona FC en su dirección. Queda en **Todas**, sin navegación directa y fuera del filtro, que conserva 29 de los 30 registros. Las dos indicaciones proceden del mismo registro sin fechas de vigencia comparables. El [detector regional](../services/regional/review.py) conserva el expediente `GIR:43975:lot_scope` entre importaciones. Falta un documento municipal de condiciones de la cesión, acceso general y vigencia. Reconsiderar el filtro si se actualiza la ficha o se publica ese documento.

### Zona azul y verde

[Horarios municipales](https://web.girona.cat/mobilitat/aparcaments/zones/tarifes) · [Preguntas frecuentes](https://web.girona.cat/mobilitat/aparcaments/zones/faqs) · [Ordenanzas fiscales 2026, arts. 4–9, pp. 96–98](https://seu.girona.cat/cdn/dades/ordenances/ordfiscals2026.pdf#page=98) · [Circulación, arts. 15 y 18](https://seu.girona.cat/cdn/dades/ordenances/_descarrega/Ordenanca-Circulacio.pdf#page=14)

| Régimen para turismo no residente | Lunes a viernes | Sábado | 12/12 de 16 a 17 h |
|---|---|---|---|
| Azul general | 09:30–13 y 16–20 | 09:30–13 y 16–20 | 1,20 € y tique |
| Azul Sant Narcís | 09:30–13 y 17–20 | 09:30–13 | Fuera, sin tique |
| Verde Pedreres-Vista Alegre | 09:30–13 y 17–20 | 09:30–13 | Fuera, sin tique |
| Verde Güell-Devesa | 08–20 | 08–20 | 1,20 € y tique |

En este supuesto, el [calculador](../services/regional/girona.py) cobra a efectos orientativos 2 céntimos por minuto por móvil, con mínimo de 35 céntimos en azul y 40 en verde. Para el parquímetro hay que comprobar las fracciones. La FAQ municipal contempla cuota cero sin tique fuera del horario. El resultado depende del régimen concreto. Se corta el cálculo al superar dos horas reguladas o atravesar varias ventanas, sin suponer renovación. Se omiten escenarios que superen 72 h. La autoridad de circulación y la señal específica pueden imponer condiciones más restrictivas.

El [calendario propio](https://seu.girona.cat/portal/girona_ca/ajuntament/calendari/index.html?__locale=ca) excluye domingos y festivos, incluidos 25/07 y 29/10 locales en 2026. La Mercè de Barcelona no se traslada a Girona. Está incorporado el calendario de 2027, pero se suspende la estimación fiscal desde el 01/01/2027 hasta revisar el nuevo ejercicio. Se enlaza aparte la [zona de bajas emisiones](https://web.girona.cat/zbe/caracteristiques). Ninguna consulta acredita el acceso por una ruta ni la ocupación.

**Excepciones sin asignar.** La ordenanza fiscal contempla dos horas iniciales en PA11 en días efectivos de mercado de martes y sábado de 08 a 14 h. No se aplica por nombre de calle. Falta acreditar plaza y celebración. Los importes de residente en su zona de 0,35 €/día, 1,70 €/semana o 22,10 €/trimestre y los de otra zona de 0,65 €/h, mínimo de 0,30 € y máximo de seis horas, exigen distinguir matrícula, zona, periodo y acreditación. Se mantienen fuera de la simulación para visitantes. Revisar al publicar el municipio la zonificación por tramo, su calendario de excepciones o una modificación fiscal.

Las [pruebas locales](../tests/test_girona.py) cubren mínimos, sesión partida, sábado, calendario propio, horizonte de revisión y desaparición y reaparición de la cesión. El [recorrido de navegador](../tests/regional.playwright.js) comprueba las dos lenguas y que la ficha dudosa queda sin enlace de navegación.
