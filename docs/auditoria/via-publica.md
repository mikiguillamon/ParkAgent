# Barcelona · Procedencia de discrepancias y contraste en la calle

**Corte del 12 de diciembre de 2026.** ParkAgent conserva las dos versiones de cada desacuerdo. La referencia fechada más reciente sirve para orientar la revisión. Ninguna de las fechas disponibles demuestra por sí sola el horario que rige en un bordillo.

[Comparar las incidencias de toda Barcelona](../../Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/discrepancias.html) · [Mapa de los dos barrios](../../Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/mapa.html) · [CSV de discrepancias](../../Data/derived/BCN/b033d6f48549/discrepancias.csv) · [Cruce de horarios DUM](../../Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/contraste-dum.csv)

## Cómo revisar un caso

Busca `8999` en la vista de discrepancias. Corresponde a Pau Claris, 166. Las dos fuentes enlazadas por el identificador de zona DUM discrepan sobre el sábado.

| Procedencia | Dato publicado | Qué fecha conocemos |
|---|---|---|
| [B02 · B:SM](https://opendata-ajuntament.barcelona.cat/data/dataset/horaris-aparcaments-superficie), horario 26 | Lunes a viernes de 08:00 a 20:00 | Alta del ZIP el 01/10/2026. El CSV descomprimido ya era idéntico en 2025 T1. |
| [B08 · Registro diario DUM](https://opendata-ajuntament.barcelona.cat/data/dataset/estacionaments-dum), zona 1429 | Lunes a sábado de 08:00 a 20:00 | El registro del 11/12/2026 es la referencia posterior de las dos. No aporta la fecha del cambio. |
| [B07 · Reservas](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-reserves), ID 122014 | `Dill-Diss 8-20h`, a 0,37 m del tramo | Alta de la reserva el 04/05/2026. La coincidencia espacial requiere comprobar el bordillo. |
| [B04 · Señales](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-senyals), ID 1828799 | La tipología B-22 indica lunes a viernes de 08:00 a 20:00. El poste 1133864 está a 1,08 m. | Alta declarada el 01/01/2000. Se desconoce la fecha de la última inspección. El catálogo describe un tipo de señal. Falta confirmar el texto instalado y su alcance. |

En «Ver tramo en el mapa», usa «Ver entorno» para inspeccionar la geometría. La respuesta para ambos perfiles sigue siendo `unknown`. La revisión debe aclarar si el sábado se aplica a este lado y tramo. En Tuset, 24 (ID 9884), B07 está aún más cerca, a 0,16 m, pero su línea se solapa demasiado poco para asociarla.

## Qué se cuenta y cómo se comparan las fechas

El [registro completo](../../Data/derived/BCN/b033d6f48549/discrepancias.json) conserva **1.199 incidencias**. Hay 1.069 alertas repartidas entre 928 identificadores de tramo y otras 130 zonas exclusivas de B08 sin correspondencia en B01. Un tramo puede tener varios desacuerdos.

| Referencia posterior | Incidencias | Interpretación |
|---|---:|---|
| B08 | 384 | 207 diferencias de capacidad, 162 de texto de horario y 15 del indicador de uso exclusivamente en horario. El día observado es posterior al alta de los ZIP de B01 y B02. |
| B01 | 392 | El alta del ZIP de tramos es posterior a la modificación declarada del catálogo de colores del 11/06/2018. El color no determina el permiso. |
| Sin orden demostrado | 423 | 199 zonas ausentes de una de las dos fuentes y 224 controles de referencias, formato, capacidad o geometría sin dos valores comparables. |

Cada incidencia incluye el campo, los valores y las claves de origen. El registro de fuentes conserva organismo, ficha, descarga, SHA-256, fecha de recuperación UTC y tipo de fecha. Los identificadores `DUM-…` corresponden a zonas que solo aparecen en B08. En el CSV conviene importar los identificadores y los colores como texto para conservar los ceros iniciales.

- `newest_reference` ordena las fechas documentales al día. Para los ZIP usa el alta del recurso, para B08 el día declarado por la respuesta y para los auxiliares la modificación declarada en el catálogo. Si falta un valor o una fecha, o ambas fechas coinciden, se conserva un nulo. La descarga local nunca desempata.
- `first_identical_period` indica el primer CSV con el mismo SHA-256 entre los cortes observados. No fecha la creación de cada fila. Falta 2026 T2 en las series comunes.
- `newest_effective` queda vacío en todas las incidencias. Requiere fechas de inicio de vigencia acreditadas en ambas fuentes. Incluso entonces hay que comprobar alcance, fin de vigencia, excepciones y prioridad antes de aprobar una regla.
- B07 y B04 se muestran aparte como indicios espaciales. La modificación declarada de B07 es del 15/07/2025, pero hay altas hasta el 29/10/2026. B04 declara modificación en 2021 y contiene altas hasta el 18/07/2025. El campo de modificación del catálogo puede estar desfasado.

## Seis fuentes públicas adicionales

El [manifiesto](via-publica.json) recoge seis CSV y sus fichas. Se descargaron sin cuenta, clave ni solicitud. Junto con la [auditoría inicial](README.md), se han usado 13 conjuntos y 31 distribuciones. Se conserva el hash de los bytes recibidos. Los tamaños anunciados de B06 y B10 difieren de los descargados. Una restauración con otro hash se detiene.

| Datos | Resultado y límites |
|---|---|
| [B04 · Señales](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-senyals), [B05 · Soportes](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-suports) y [tipologías](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-tipologia-senyals) | De 262.293 señales y 151.065 soportes, 133.835 y 70.804 respectivamente tienen alta sin baja a la fecha de corte. Se agrupan por soporte con tolerancia de 1 m. Hay 28.813 postes con alguna descripción única relacionada con estacionamiento. Quedan sin interpretar 20.196 señales con código desconocido y 1.410 con descripción ambigua. El filtro por palabras puede omitir señales. |
| [B06 · Mobiliario](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-senyalitzacio) | 10.787 filas repartidas en 13 descripciones. Incluye aparcabicis y pilonas. Se perfila sin asignar restricciones. |
| [B07 · Reservas](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-reserves) | 36.240 líneas. De 3.104 DUM, 3.086 contienen horario y 549 tienen alta posterior al primer trimestre de 2025. Las 844 etiquetadas como «Estacionament lliure» se exportan [aparte](../../Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/libre-por-verificar.geojson) como `unknown`, sin afirmar gratuidad ni disponibilidad. |
| [B10 · Obras](https://opendata-ajuntament.barcelona.cat/data/dataset/obres) | 2.021 filas y 1.836 códigos. Se filtran 307 filas «En execució». Quedan fuera 46 por fechas y 4 por geometría. Se utilizan 257 polígonos correspondientes a 226 códigos. El polígono no demuestra una suspensión del estacionamiento. |

## Resultado del cruce espacial

Las distancias se calculan sobre la geometría completa en EPSG:25831. Los umbrales son hipótesis para priorizar revisiones. Se considera el día de alta y se excluye el de baja. Para las obras se incluyen ambos extremos del intervalo y se mantiene el polígono más cercano por código y tramo. Un tramo de B01 con geometría inválida queda fuera del cálculo.

| Tramos de B01 | Barcelona | La Dreta de l’Eixample | Sant Gervasi - Galvany |
|---|---:|---:|---:|
| Total | 10.596 | 394 | 408 |
| Poste seleccionado a 6 m o menos | 5.535 | 241 | 226 |
| Reserva a 3 m o menos | 4.986 | 257 | 221 |
| Obra a 30 m o menos | 1.273 | 28 | 35 |
| Intersección con obra | 296 | 5 | 10 |
| Desacuerdos de horario con una reserva DUM alineada y con horario | 28 | 5 | 0 |

De 3.009 tramos DUM, 1.911 tienen alguna línea DUM a 3 m o menos y 71 tienen varias. Se exige una única línea cercana y que al menos el 60 % de cada geometría esté dentro de la franja de 3 m de la otra, con extremos planos. Cumplen 1.068 tramos, de los que 1.066 tienen horario en B07. El filtro «Tres horarios para contrastar» muestra los casos con discrepancia previa y ese respaldo en los barrios piloto.

El CSV de contraste tiene 163 filas para los 162 tramos con discrepancias de texto. Hay 121 sin reserva DUM cercana, 40 con una y uno con dos. En la muestra de 200 visitas, 14 casos tienen una obra cerca y 5 la intersectan. Se conserva la selección inicial para evitar sesgos. Las visitas siguen pendientes.

## Qué horarios merece la pena comprobar

El [comparador de horarios](../../services/review/schedules.py) contrasta las franjas de cada día. Solo interpreta las expresiones catalanas reconocidas por el adaptador. Al encontrar `:000`, ensaya la hipótesis `:00` para clasificar el desacuerdo sin corregir los originales. Las demás expresiones no reconocidas pasan a revisión interna.

| Resultado sobre 162 tramos | Casos | Primera pregunta posible |
|---|---:|---|
| Diferencia de días u horas con formato válido | 71 | 57 sobre el lunes y 14 sobre el sábado |
| Diferencia que persiste incluso si sobra un cero | 39 | 27 sobre el lunes y 12 sobre el sábado |
| El cero adicional explicaría toda la diferencia | 52 | Revisar el formato antes de pedir ayuda |

Hay **110 preguntas posibles**. El [panel de revisión](../adr/0002-revision-continua.md) elige el primer día en que difieren las franjas y muestra al equipo todos los días afectados. Cada comprobación requiere habilitación interna. No se ha preguntado a usuarios reales.

[Resumen reproducible](resumen-via-publica.json) · [Evidencias por tramo](../../Data/derived/BCN/b033d6f48549/via/2026-12-12-631c845eb1c3/evidencias.json) · [Datos que mejorarían la aplicación](../datos-pendientes.md)

Open Data BCN · B:SM y Ajuntament de Barcelona. Las seis nuevas fichas indican [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ParkAgent selecciona, agrupa, reproyecta y cruza los datos para revisión interna. El manifiesto conserva la atribución individual y los enlaces a los originales.
