# Barcelona · Qué se puede deducir de la acera y el inventario

12 de diciembre de 2026 · [Normativa](normativa.md) · [Corte AREA](auditoria/fuentes.json) · [Contraste DUM](auditoria/dum.json) · [Vía pública](auditoria/via-publica.json) · [Flujo de revisión](adr/0002-revision-continua.md)

**La pausa entre franjas puede cambiar el uso de una plaza.** En tres azules con horario de tarde aparece evidencia de una DUM de mañana. En otros tramos se observan indicios de reparto nocturno o de espacio reservado a motos. La aplicación conserva horarios e hipótesis indicando su alcance. Ningún enlace por proximidad acredita el sentido, el bordillo o la vigencia. Se requiere revisión independiente antes de emitir un permiso.

## Qué se ha vuelto a comprobar

La [API municipal CKAN](https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_list) enumeró 558 conjuntos. Se revisaron las fichas y los diccionarios de B01 a B10 y de la tipología de señales. Los once SHA-256 de los metadatos coinciden con los manifiestos fijados arriba. Son distribuciones de acceso sin cuenta y [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Créditos a Open Data BCN, B:SM y Ajuntament de Barcelona, en particular Ecologia, Urbanisme i Mobilitat y Agenda 2030, Transició Digital i Esports. ParkAgent selecciona, cruza, compara y reproyecta observaciones. Las consultas y los cálculos se hicieron en el ordenador, sin fotografías nuevas ni solicitudes a terceros.

La [serie auditada](auditoria/metricas.json) contiene siete cortes de [tramos B01](https://opendata-ajuntament.barcelona.cat/data/dataset/trams-aparcament-superficie), [horarios B02](https://opendata-ajuntament.barcelona.cat/data/dataset/horaris-aparcaments-superficie) y [tarifas B03](https://opendata-ajuntament.barcelona.cat/data/dataset/tarifes-aparcament-superficie). De 2024 T4 a 2025 T1 hay 49 altas de ID, 61 bajas, 11 cambios de geometría, 586 cambios de atributo, un horario nuevo, dos tarifas añadidas y tres modificadas. Los seis cortes disponibles desde 2025 T1 hasta 2026 T3 repiten los CSV. Falta 2026 T2. El alta del ZIP de 2026 T3 el 1 de octubre fecha la publicación. La vigencia individual queda sin acreditar.

Los 10.596 ID de B01 agrupan 17.275 líneas. La vista consultable retiene 10.469 tras los controles de geometría, barrio y dirección. En este corte los dos ID de horario coinciden en cada tramo. Hay una referencia irresoluble en el azul 8448. La segunda tarifa de los 6.266 verdes mixtos enlaza con B03/52. La de los azules, exclusivos, DUM y bus está vacía. No se puede deducir otro uso de un campo vacío.

## Los dos indicadores DUM

El [diccionario de B02](https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_show?id=horaris-aparcaments-superficie), campo 06, describe si se puede aparcar exclusivamente en la franja. Omite la correspondencia numérica y el significado del nulo. Hay 71 horarios con 0 y 34 con 1, sin nulos. El [diccionario de B08](https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_show?id=estacionaments-dum), campo 01.03.04.02, sí identifica 1 como verdadero y 0 como falso para la misma pregunta. En el [registro diario](https://opendata-ajuntament.barcelona.cat/data/dataset/estacionaments-dum) hay 2.699 ceros y 371 unos. Se rechazan indicadores inesperados, nulos e identificadores ambiguos en el contraste. Una coincidencia de ceros deja pendientes las restantes restricciones y el régimen exterior.

La clave de B08, campo 01.03.01, se cruza con el prefijo numérico de `ADREÇA` de B01 exclusivamente en DUM. El tramo y la zona conservan sus identificadores. No hay duplicados de zona tras agrupar las partes por tramo. Los 3.009 ID DUM del original incluyen 357 con indicador 1. En los 3.005 visibles son 356.

| B02 del tramo | B08 igual a 0 | B08 igual a 1 | Sin B08 |
|---|---:|---:|---:|
| 0 | 2.597 | 11 | 44 |
| 1 | 4 | 328 | 25 |

Hay 2.940 coincidencias de zona y 130 zonas diarias sin tramo. Las 15 diferencias de indicador están **todas** entre las 162 de texto. Las 207 diferencias de capacidad también se solapan con otros grupos. Son 353 zonas comunes con algún desacuerdo. El día informado por B08, 11 de diciembre de 2026, es posterior al alta del ZIP B02. Ambas distribuciones se recuperaron el 12. Se conserva cada fecha con su significado.

Los 3.009 DUM enlazan con B03/58, CYD. Los 3.070 registros de B08 indican fracción por minutos, importes de fracción y máximo iguales a cero y un máximo ordinario de 30 minutos. Se contrasta el literal completo con B03 y sus campos, evitando deducir las unidades a partir del número. Un cambio se conserva en `dum_tariff`. El importe observado no resuelve el vehículo admitido, la operación de reparto, el tique, las prórrogas o los periodos entre reservas. Los tiques del día anterior tampoco miden ocupación. Los 2.759 puntos de [B09](https://opendata-ajuntament.barcelona.cat/data/dataset/zones-carrega-descarrega) carecen de horario y su última modificación por fila llega al 15 de abril de 2025.

## La tercera referencia y los casos difíciles

El [contraste de reservas](../services/ingestion/curbs.py) exige una sola DUM a 3 m o menos y solape de al menos el 60 % en ambas direcciones con extremos planos. De las 1.068 alineaciones, 1.066 contienen horario. Se comparan días y horas ordinarios completos. El adaptador conserva el literal, incluidos signos dudosos y límites. No traduce formato desconocido, días festivos o excepciones a una licencia de uso.

En 28 discrepancias entre B02 y B08 hay una línea DUM alineada con horario en [B07](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-reserves). Las franjas de B07 coinciden en 21 casos con B08, en tres con B02 y en uno con ninguno. En otros tres queda el texto sin interpretar. Se adjunta al mismo expediente de horario. Entre las demás alineaciones se abren 31 casos `dum_reservation` por 28 diferencias y tres posibles excepciones. El 8975 ya tenía una diferencia de capacidad. La fecha de alta de la reserva se conserva aparte de la fecha de modificación de la ficha.

| Expediente o tramo | Contraste reproducible y límite |
|---|---|
| `BCN:8999:dum_text` · Pau Claris, 166 | B02/26, lunes a viernes de 08 a 20 h. B08/1429 añade el sábado completo, 720 minutos de diferencia semanal. B07/122014, a 0,37 m y de alta el 04/05/2026, también incluye el sábado. En B04/1828799, poste 1133864, el tipo B-22 apunta a lunes a viernes y hay otras señales. La respuesta sigue en conflicto. |
| 9884 · Tuset, 24 | El sábado de 08 a 14 h en B08/2314 falta en B02/26. B07/108382 está a 0,16 m, pero falla el solape. Se conserva la discrepancia. |
| 9418 · Vila i Vilà, 68 | B02/26 de 08 a 20 h, valor 0. B08/1848 de 09:30 a 16 h, valor 1. Se mantienen los dos expedientes. La obra B10/03-2023G0070 intersecta la línea y su ficha da 20/11/2023 a 29/01/2027. Falta delimitar la afección. |
| 8662 | B02/114 de 08 a 12 y de 14 a 16 h. B08/1092 acaba a las 12 h. B07/123007, alta 03/03/2026, describe de 08 a 16 h. La pausa es especialmente dudosa. |
| 8620, 13250, 18947 | B07/122561 menciona motos fuera de horario. B07/116541 tiene días sin separador inequívoco. B07/117891 menciona uso nocturno de 20 a 08 h. Se excluyen del recuento de coincidencias interpretadas. |
| 8707 · Comerç, 6 | B02/28 y B08/1137 indican de lunes a sábado, 08 a 20 h y valor 0. Cerca hay un B-25 y también un R-307. Ni la distancia ni el fin de la franja acreditan uso ordinario nocturno. |
| 8507 · Pg. de Gràcia, 19 | B02/27 y B08/1001, valor 1, lunes a sábado de 08 a 11 y de 15 a 17 h. Entre 11 y 15 h falta acreditar el siguiente uso. Las reservas próximas de motos son de acera. |

### Otros usos alineados con AREA

Hay **123 tramos** con una reserva B07 de otro uso que cumple los dos umbrales de distancia y solape. Son 54 DUM, 47 verdes mixtos, 13 azules y 9 exclusivos. En los tramos DUM, las alineaciones con otra DUM se tratan en el contraste de horarios anterior. Hay 72 reservas de motos, 20 DUM, 9 de taxi, 8 PMR, 7 de bicicletas, 2 de entorno escolar y 5 de otros tipos. En 103 falta un horario. La ausencia de franja deja el alcance de la reserva por determinar.

El expediente `reservation_overlap` reúne por tramo todas las reservas alineadas con su categoría, horario literal si existe, alta, distancia y referencia documental. En [París, 97](http://127.0.0.1:8773/revision#BCN%3A736%3Areservation_overlap), el verde mixto B01/736 coincide a 0,98 m con B07/95507, DUM con alta del 12/09/2022 y horario de laborables de lunes a viernes de 08 a 20 h. El alta del ZIP de B01 es posterior a la fecha de modificación que publica el catálogo para B07. Ninguna de esas fechas resuelve qué uso está vigente en el bordillo.

### Tres azules con posible alternancia

Los tres azules comparten B02/99999888 de lunes a viernes de 14 a 20 h y B03/46 tarifa A. Los tres DUM próximos tienen B02/99999999 de 08 a 14 h y B03/58. En ambos grupos se repite el horario en la segunda pareja sin tarifa secundaria. Los seis tienen indicador 1. El texto de los paneles B-7ab describe el paso a azul después de carga y descarga y un máximo de dos horas. En los dos primeros consta expresamente el tique. Se mantiene el límite prudencial de cálculo de tarifa A mientras se desconozca el ámbito real.

| Azul · DUM B01 · zona B08 | Distancia mínima B01 | Señal B04 · soporte B05 · distancia al azul | Reserva B07 · alta |
|---|---:|---|---|
| 555 Viladomat, 174 · 15524 · 4070 | 7,5 m | 2130053 · 1407825 · 6,32 m | 117387 · 24/03/2026 |
| 5272 Aragó, 41 · 15523 · 4069 | 8,4 m | 2141563 · 1118836 · 9,20 m | 109146 · 13/02/2025 |
| 11028 Vilamarí, 60 · 15522 · 4068 | 11,1 m | 2131496 · 1120033 · 7,39 m | 101036 · 02/08/2023 |

La consulta específica amplió el radio de búsqueda de postes **solo para investigar** esas tres excepciones. Las [señales B04](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-senyals) y [soportes B05](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-suports) figuran de alta el 07/03/2022 en el primer caso y el 01/01/2000 en los otros. El [catálogo de tipos](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-tipologia-senyals) no resuelve B-7ab. En 1407825 hay flechas en ambos sentidos y una referencia multiuso obsoleta. En 1118836 el tipo de la señal 2141560 sugiere horario partido hasta el sábado, mientras su leyenda menciona laborables de lunes a viernes de 08 a 14 h. En 1120033 coexisten códigos de horarios distintos y obsoletos. B07/109146 y 101036 dan direcciones de otras calles. Las distancias, los extremos y el sentido no autorizan a fundir los tramos. La nota de la ficha se suspende al cambiar cualquiera de las siete distribuciones fijadas. La hipótesis se conserva en los expedientes `blue_hours_only`.

[El mobiliario B06](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-senyalitzacio) no resuelve los paneles. Las [obras B10](https://opendata-ajuntament.barcelona.cat/data/dataset/obres) se cruzan con la forma completa, el estado de ejecución y ambos extremos de fecha incluidos en el corte. Un polígono no permite inferir una prohibición por acera.

## Estacionament lliure

[Extracto mínimo B07](../services/ingestion/b07.json) · [Generador y controles](../services/ingestion/unregulated.py). Las 844 líneas incluyen una sin calle ni barrio, 121122. Se muestran 843 candidatas. En 840 consta capacidad nominal, con una suma de 6.103. La etiqueta del inventario carece de confirmación de régimen y disponibilidad. Solo la 111323, en Doctor Marañón, indica un horario de 20 a 08 h. El registro, de alta el 30/10/2024, declara 23 plazas. Carece de calendario, señal vinculada y fecha de efecto.

Hay 18 líneas cerca de B01, 352 a 3 m o menos de alguna reserva distinta en B07 y 44 con intersección de obra. Los grupos se solapan. De las 352, nueve cumplen el umbral de alineación, ocho con motos y una con bicicletas. Se identifican 457 líneas con calle y barrio sin ninguna de esas proximidades ni intersecciones. Este filtrado no demuestra permiso. El resto de vías sin evidencia directa permanece fuera de cobertura.

Se controla el hash del extracto y su correspondencia con B07. Si cambia B01 o B10 se deja desconocido su respectivo recuento de contexto. Si cambia B07 se suspende la capa hasta volver a contrastar el inventario. La cola usa el espacio independiente `L-<id_sit>`, con expedientes para las nueve alineaciones, las 44 posibles afecciones de obra, el único horario y la ausencia de identificación. Ninguna línea se asigna a un tramo por distancia.

## Reservas, vados y recarga

- B07 contiene, entre otros, 7.540 registros de PMR, 439 de taxi, 105 de vehículo eléctrico, 62 de bus escolar y 48 de bus o autocar. Se necesita el tipo de reserva y su panel, franja, vehículo y acreditación antes de incluir una estancia. B01 aporta 22 ID de bus, 18 visibles. En 17, B02/72 indica 08–20 h y en uno, B02/97 indica 08–15 h, todos los días incluidos festivos. El desacuerdo de color queda abierto. La familia declarada, los dos horarios y la tarifa permiten mostrar la ventana de reserva y advertir del cambio, sin inferir permiso exterior. [Zona Bus municipal](https://www.barcelona.cat/infobarcelona/ca/barcelona-desplega-la-zona-bus-4-0-per-millorar-la-convivencia-entre-operadors-dautocars-visitants-i-veinat_1582623.html) y las [condiciones operativas](https://zonabus.cat/es/tarifas) distinguen el permiso diario de autocar, el registro en SPRO y los entornos con reserva, con una excepción para los intermodales. Se enlaza la orientación sin importar precios. La [ficha de Zonas BUS](https://opendata-ajuntament.barcelona.cat/data/dataset/zones-estacionament-zona-bus) documenta puntos y capacidad. Su descarga respondió HTTP 500. Los [recibos de vados](https://opendata-ajuntament.barcelona.cat/data/dataset/rebuts-quota-padro-guals) son agregados por distrito, categoría fiscal y dimensión.
- El cruce del 12/12/2026 entre [ubicaciones de recarga](https://opendata-ajuntament.barcelona.cat/data/dataset/informacio-punts-recarrega-electric) y [estados de puertos](https://opendata-ajuntament.barcelona.cat/data/dataset/estat-ports-recarrega-electric) usa el ID compuesto de ubicación, estación y puerto. Hay 135 ubicaciones, 90 en calle, 884 estaciones y 1.379 puertos en la ficha. El segundo conjunto tiene 1.420 puertos. Los 1.379 comunes coinciden en estado. [Las 41 ausencias](../services/ingestion/ev-coverage.json) se conservan como `ev_coverage` con sus claves y la actualización de estado. Las descargas de las 19:09 UTC son instantáneas de observación. Las actualizaciones van desde 1970 hasta la fecha de consulta. Incluso un conector indicado como disponible carece de evidencia sobre aparcamiento ordinario. La [serie anterior](https://opendata-ajuntament.barcelona.cat/data/dataset/punts-recarrega-vehicles-electrics) está interrumpida.
- El [comparador de puertos](../services/ingestion/charging.py) descarta las fichas de contacto y admite solo identificadores, estados y fechas con desfase. Reconsiderar el servicio al disponer de una relación con la plaza, titularidad del uso, pagos, horarios y caducidad verificable. La próxima revisión debe actualizar ambos cortes conjuntamente. No se activa un servicio de consulta en vivo.

## Cómo se revisan los cambios

La [vigilancia documental](../services/review/policy.py) se ejecuta en el panel interno local al abrir la cola, la ficha o una decisión y al arrancar la herramienta local. Contrasta la [matriz](../services/app/normativa.json) con su huella fijada en el código. Registra independientemente los desacuerdos normativos, las diferencias entre ediciones, la retirada de una fuente y el plazo de mantenimiento en hora de Barcelona. No rastrea webs de forma automática. Una descarga nueva por sí sola no acredita que el texto haya cambiado. Se preserva la última edición íntegra ante pérdida o corrupción. El planificador comprueba la huella y la fecha también en las consultas.

Con la edición 2026-12-12.2, una base temporal recién cargada con AREA, vía pública y la matriz, sin parkings ni observaciones de usuario, contiene 1.641 expedientes. Incluye siete dudas normativas, 20 comprobaciones de temporada y los 123 tramos alineados con reservas de otro uso. El caso de Pau Claris mantiene la identidad original. Se ordenan los desacuerdos de horario por minutos semanales divergentes dentro de cada nivel de prioridad. En los textos con un cero sobrante es un cálculo hipotético. El archivo conserva la cautela y las ausencias y reapariciones siguen [ADR 0002](adr/0002-revision-continua.md). Un corte antiguo ya importado conserva su historial. Los nuevos detectores espaciales se aplican al importar un corte nuevo o crear una simulación limpia.

El [lector de señales](../services/review/signs.py) solo propone horas cuando puede separar los periodos. Señala en ES y CA las posibles excepciones, flechas discrepantes, días mezclados y solapes. La flecha es una sugerencia visual sin selección automática de acera ni de sentido. Los ensayos emplean texto y dibujos sintéticos. Ningún resultado de OCR aprueba reglas.

### Reproducción local

Con los originales locales, los tres primeros comandos contrastan las tablas y el extracto sin modificar los originales. Las pruebas usan bases temporales. En una instalación portátil con la semilla bastan las pruebas de `test_curbs` y `test_policy` para los casos nuevos.

```sh
.venv/bin/python -m services.ingestion.dum --verify
.venv/bin/python -m services.ingestion.curbs
.venv/bin/python -m services.ingestion.unregulated
.venv/bin/python -m unittest tests.test_curbs tests.test_policy tests.test_street tests.test_ingestion tests.test_signs tests.test_reviews tests.test_delivery
.venv/bin/python -m tests.simulation --open-data
```

En la simulación se pueden abrir [Pau Claris](http://127.0.0.1:8773/revision#BCN%3A8999%3Adum_text), [Viladomat](http://127.0.0.1:8773/revision#BCN%3A555%3Ablue_hours_only), [Doctor Marañón](http://127.0.0.1:8773/revision#BCN%3AL-111323%3Afree_timed) o [las dudas sobre PMR](http://127.0.0.1:8773/revision#BCN%3ANORM-pmr-dum%3Anorm_conflict). Las próximas fuentes que cambiarían la respuesta serían una relación versionada entre panel y extremos de acera, fechas efectivas, horarios de uso sustitutivo y suspensiones específicas por tramo. Revisar al publicarse esos campos o si dos cortes posteriores mantienen incertidumbres decisivas. No se han enviado avisos ni peticiones.
