# Aparcamiento y plazas recientes en otros municipios

La [consulta regional](https://park-stage.mikiguillamon.com/municipios) permite filtrar por nombre o calle y ordenar por distancia en línea recta al activar el GPS. La ubicación se usa en la pestaña. Abre una fila para enviar a Waze, Google Maps o Mapas de Apple las coordenadas del lugar elegido. Los puntos son aproximados. Comprueba el acceso, la señal, las condiciones y el horario.

Los tres inventarios se consultan sin cuenta y conservan sus identificadores de origen. Se mantienen independientes del motor temporal de Barcelona. Las cantidades de plazas del inventario son capacidades. Solo las lecturas recientes de Vigo muestran plazas libres. Ninguno de estos recuentos entra en el orden de precios ni confirma permiso o plaza a la llegada.

| Vista | Cobertura del extracto del 12/12/2026 | Prueba |
|---|---|---|
| [AMB · P+R](https://park-stage.mikiguillamon.com/municipios?city=AMB) | 8 estaciones de intercambio, con el corredor de transporte y la capacidad nominal. | Busca Cornellà y comprueba las condiciones de validación. |
| [Girona](https://park-stage.mikiguillamon.com/municipios?city=GIR) | 378 registros seleccionados de 1.049 geometrías. | Selecciona «Gratuitas» y busca «8 de març». Cambia a zona azul o verde tras vaciar la búsqueda. |
| [Vigo](https://park-stage.mikiguillamon.com/municipios?city=VGO) | 12 parkings del inventario municipal de ocupación. | Pulsa «Actualizar plazas» y prueba «Con plazas libres». Si caducan los datos desaparecerán los recuentos. |

## Fuentes y términos

**Àrea Metropolitana de Barcelona · CC-BY 4.0 amb.cat.** La [capa 0 de estaciones](https://geoportal.amb.cat/geoserveis/rest/services/aparcaments_intercanvi/MapServer/0) se reutiliza según [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se seleccionan campos y se normalizan espacios. Véanse la [evidencia y las condiciones de uso del servicio](horarios.md#aparcamientos-de-intercambio).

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

La [ingesta de Girona y Vigo](../services/regional/catalog.py) genera candidatos. Comprueba las licencias y el esquema antes de sustituir un extracto. Para revisar una nueva descarga en el Mac, usa el [flujo local de revisión](adr/0002-revision-continua.md).

```sh
.venv/bin/python -m services.regional.review GIR --refresh
.venv/bin/python -m services.regional.review VGO --refresh
.venv/bin/python -m services.regional.review GIR
```

El [adaptador de revisión](../services/regional/review.py) compara el inventario proyectado con el extracto distribuido y usa un registro `Ledger` independiente por municipio en `Data/review/regional-<código>.sqlite3`. Los originales quedan en `Data/raw/<código>/<sha256>`. Cada expediente conserva el ID municipal, los dos registros o su ausencia, procedencia, huellas y fechas de descarga. El candidato descargado después carece de precedencia normativa. `--inspect ID` muestra el historial y `--action take --revision N` inicia la revisión del expediente indicado con `--inspect`. Para archivar se exige además `--reason` según los motivos de revisión. Un cambio material o una reaparición reabre el mismo expediente. La desaparición vuelve a revisión. El archivo, la descarga y las observaciones de plazas nunca activan un catálogo ni una regla. Los cambios de ID requieren comprobar la equivalencia por separado.

Las respuestas web no escriben expedientes. Un lote dinámico incompatible queda rechazado. Para contrastar la identidad hay que ejecutar la revisión local sobre una nueva descarga. La capa de Vigo no se reanuda con un ID desconocido hasta revisar el inventario. La renovación publicable requiere reconstruir `places.json` mediante `extract` y `encode`, revisar los cambios y sustituir la huella `PIN` en la misma revisión de código. AMB tiene su [propio lector y huella](../services/regional/interchange.py).

Las pruebas portátiles funcionan sin consultar las fuentes. El [recorrido de navegador](../tests/regional.playwright.js) usa una respuesta simulada en el servidor temporal de datos abiertos de 8773.

```sh
.venv/bin/python -m unittest tests.test_regional tests.test_interchange
.venv/bin/ruff check services/regional tests/test_regional.py
.venv/bin/ruff format --check services/regional tests/test_regional.py
```

## Qué queda por contrastar

La [descarga de Terrassa](https://opendata.terrassa.cat/es/dataset/mapa-aparcaments-de-terrassa) devolvió una comprobación interactiva. La [capa de Sant Boi](https://cartoweb.santboi.cat/server/rest/services/OD/Mobilitat_aparcaments/FeatureServer/1) presenta datos de aparcamientos, pero no se confirmó la licencia del recurso. En [València](https://opendata.vlci.valencia.es/es/dataset/parkings), las horas de los últimos datos de ocupación inspeccionados quedaban fuera del margen de frescura. No se incorporaron estas tres fuentes. Conviene retomarlas cuando exista una descarga automática reutilizable con alcance documentado y, para ocupación, marcas temporales recientes. Incorporarían destinos y permitirían distinguir plazas observadas de la capacidad publicada. En Barcelona y Girona siguen pendientes lecturas equivalentes por instalación. No se han enviado solicitudes.
