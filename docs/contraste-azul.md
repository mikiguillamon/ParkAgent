# Barcelona · Horarios de las señales azules y verdes

12 de diciembre de 2026 · [Inventario](inventario-15.md) · [Contraste reproducible](../services/ingestion/curbs.py) · [Pruebas](../tests/test_area_signs.py)

**En 949 tramos la señal próxima discrepa del horario, presenta otro uso o deja dudas.** Son 687 verdes mixtos y 262 azules. Una discrepancia impide destacar una franja gratuita según AREA. Cuando las horas coinciden sigue sin acreditarse el lado, la vigencia, la disponibilidad ni el permiso.

## Evidencia y límites

La [explicación de AREA Azul](https://areaverda.cat/es/informacion/tipos-de-plazas/area-azul) da la franja ordinaria de 09 a 20 h y describe ampliaciones de días en el centro y las playas. [La de AREA Verde](https://areaverda.cat/es/informacion/tipos-de-plazas/area-verde) distingue residentes y no residentes, con variantes hasta las 22 h. La [información del parquímetro móvil](https://areaverda.cat/es/mobi/operar-amb-mobil/preguntesfreqents0) distingue adelantar una operación del instante en que comienza a cobrarse. Estas orientaciones requieren comprobar la señal específica del tramo.

El contraste enlaza [tramos B01](https://opendata-ajuntament.barcelona.cat/data/dataset/trams-aparcament-superficie) con [horarios B02](https://opendata-ajuntament.barcelona.cat/data/dataset/horaris-aparcaments-superficie) por los identificadores publicados. Por separado, relaciona cada [señal B04](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-senyals) con su [soporte B05](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-inventari-suports) y su [tipo BCN-TIP](https://opendata-ajuntament.barcelona.cat/data/dataset/infraestructures-tipologia-senyals). Solo en el último paso se consideran soportes situados a 6 m o menos de la línea B01. Se parte de los originales B04 y B05. Solo se admiten panel y soporte de alta el día del corte, con el mismo identificador de soporte y una separación entre sus puntos de 1 m o menos. Una flecha, el ámbito entre señales o el cambio de acera pueden resolver una discrepancia aparente.

Open Data BCN · Ajuntament de Barcelona · Ecologia, Urbanisme i Mobilitat y B:SM · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ParkAgent selecciona registros y agrupa únicamente horas y días. Con las cinco huellas SHA-256 de los [manifiestos de AREA](auditoria/fuentes.json) y [vía pública](auditoria/via-publica.json), identifica 4.463 señales distintas. El [extracto](../services/ingestion/area-signs.json) conserva identificadores municipales, clase de horario, alta, tipo, distancia y las descripciones genéricas de BCN-TIP cuando son inequívocas. Se excluyen los textos libres, coordenadas y datos de contacto. Una fuente cambiada, un ID desconocido o una asociación entre tipo y leyenda que no conste en el extracto deja el acuerdo sin acreditar.

El cruce anterior filtraba los soportes por tipo de aparcamiento reconocido en el diccionario. El nuevo adaptador vuelve a recorrer los postes aislados y las variantes sin descripción catalogada. De 5.005 relaciones entre panel y tramo, 4.080 faltaban en aquella selección. Se conservan A-25 y A-27 con sus variantes, A-28 de residentes exclusivos, antiguos códigos de control A-21 a A-24 y señales de uso alterno, eventos o excepciones de residentes. La revisión contempla además las reservas próximas a los exclusivos. Ningún exclusivo B01 se incorpora como candidato gratuito.

### Cuando el tipo azul y la leyenda discrepan

Esta selección de tres tipos ilustra por qué importa la leyenda individual. Son 154 señales distintas en 160 cruces con tramos azules. En 150 de los cruces coinciden las horas ordinarias de la leyenda y B02.

| Tipo del catálogo | Descripción del tipo | Leyenda individual normalizada en B04 |
|---|---|---|
| A-25a | De lunes a sábado, 08–20 h | 124 paneles indican laborables de lunes a sábado, 09–20 h. Un panel combina días distintos. |
| A-25b | De lunes a viernes, 08–20 h y sábado, 09–14 h | Seis paneles indican de lunes a viernes, 09–20 h y sábado, 09–14 h. Cuatro carecen de leyenda. |
| A-25c | Todos los días excepto festivos, 09–14 y 16–20 h | Los 19 paneles indican de lunes a domingo, 09–20 h, festivos incluidos. |

El ZIP de B02 se publicó el 01/10/2026. La modificación indicada en catálogo para B04, B05 y BCN-TIP es del 08/06/2021, aunque hay señales dadas de alta en fechas posteriores. Se recuperaron los datos el 12/12/2026. La comparación conserva cada fecha con su significado. La referencia de catálogo más reciente no acredita la fecha efectiva del horario vigente.

## Recuento e identificadores de prueba

La comparación toma el ID y el texto literal de ambas referencias B02. Para un acuerdo deben coincidir el color, los días y las horas ordinarias. Un código obsoleto o de fin de zona, una leyenda vacía o una excepción sin interpretar deja pendiente la conclusión. No se elige por mayoría ni se fusionan señales de un mismo soporte.

| B01 | Tramos con paneles | Todos los horarios ordinarios coinciden | Al menos una duda | De ellos, visibles en el mapa |
|---|---:|---:|---:|---:|
| Verde mixta | 3.248 | 2.561 | 687 | 677 |
| Azul | 437 | 175 | 262 | 260 |
| Total | 3.685 | 2.736 | 949 | 937 |

En 78 tramos adicionales coinciden todas las leyendas con B02, pero hay un desacuerdo entre el tipo descrito en el diccionario y la leyenda azul. Se abren 1.027 expedientes de contraste en total. Hay 700 relaciones con leyenda vacía, 36 sin interpretar y 387 con código obsoleto o de fin de zona. Las categorías pueden solaparse. Las franjas partidas 09–14 y 16–20 h aparecen en 190 relaciones. No se convierte la pausa en un periodo gratuito.

### Verde mixta, sábados y noches

- Se identifican 159 paneles A-27 con horario de 08 a 22 h de lunes a viernes en la ciudad. A 6 m de las líneas hay 92 relaciones con 82 tramos. De los 81 visibles, 42 son de Montbau y 39 de Sant Genís dels Agudells. El otro carece de barrio confirmado. En [Natzaret, 100](http://127.0.0.1:8773/revision#BCN%3A6600%3Aarea_sign) B02/13 acaba a las 20 h y B04/2091336 alcanza las 22 h. La ausencia de una señal cercana tampoco descarta el [aviso de VH](auditoria/horarios.json).
- En los verdes 196, 514, 598, 639, 671, 953 y 1585 se observa un sábado que falta en B02/13. En [Nàpols, 122](http://127.0.0.1:8773/revision#BCN%3A196%3Aarea_sign) el panel 2101500 alcanza el sábado para no residentes, y el 2129647 del mismo poste acaba el viernes. La leyenda que distingue residentes conserva ambas condiciones.
- En 49 relaciones con exclusivas A-28 el color o uso disiente de B01. Se mantienen aparte los paneles de uso tras la DUM, como B04/2120126 en el verde 6164, y los de eventos de Montjuïc, como el de 1642. El cruce no atribuye una reserva al tramo ni determina cuándo tendrá lugar un evento.
- En 19, Alí Bei 42, y 7, Roger de Flor 79, no hay una de estas señales AREA en el radio. En el verde 100, Nàpols 96, hay una A-27a a 5,42 m que conserva las horas de lunes a viernes hasta las 20 h. El verde 84 tiene además otro panel sin leyenda. El acuerdo de un panel no suple los datos del otro.

### Ejemplos azules

| B01 | Horario del tramo y evidencia próxima |
|---|---|
| 5033 y 15771 | B02/82 acaba el viernes. B04/2015907 y 2050516 incluyen el sábado de 09 a 20 h. |
| 4621, 5087 y 18737 | B02/83 termina el sábado a las 14 h. B04/1742346, 1682640 y 2129649 prolongan el sábado hasta las 20 h. En 18737 otro panel, 2164739, coincide con B02. |
| 5087, 17360, 18268 y 18671 | No hay leyenda en B04/2172957, 2123936, 2170687 y 2169730. En 5087 el mismo soporte también contiene 1682640. |
| 18040 | B04/2086187 contiene dos límites de días, viernes y sábado. No se selecciona uno. |

Ejemplos de control en la simulación local. En [Méndez Núñez, 4](http://127.0.0.1:8773/revision#BCN%3A14%3Aarea_sign) el panel 1697279 está a 2,51 m. La leyenda y B02/81 comienzan a las 09 h y el tipo genérico comienza a las 08 h. Hay además reservas próximas. En [Gas, 2](http://127.0.0.1:8773/revision#BCN%3A12563%3Aarea_sign) B02/85 y B04/1958241 cubren el mediodía. Tomar el descanso que describe BCN-TIP produciría un falso cero. En [Maragall, 383](http://127.0.0.1:8773/revision#BCN%3A5087%3Aarea_sign) se conservan ambos paneles del soporte 1126691.

## Actualización del inventario

El [histórico de CSV](auditoria/metricas.json) repite el contenido de los cortes disponibles de 2025 T1 a 2026 T3. Los avisos de [la Zona 36](https://areaverda.cat/es/noticias/zona-36-de-estacionamiento-regulado-en-el-distrito-de-sant-andreu), [la Zona 35](https://areaverda.cat/es/noticias/nueva-zona-35-de-estacionamiento-regulado) y [la ampliación de la Zona 21](https://areaverda.cat/es/noticias/ampliacion-de-la-zona-de-estacionamiento-regulado-zona-21) describen cambios posteriores al primer CSV idéntico. Son referencias para volver a revisar la cobertura. Carecen de una relación inequívoca de paneles y extremos de cada tramo. En particular, el aviso de la Trinitat Vella prevé la activación del 09/11/2026. El corte visible de B01 allí carece de verde mixta y azul. Las 42 líneas de B07 etiquetadas como estacionamiento libre en ese barrio no acreditan el régimen actual. Un barrio entero tampoco identifica las plazas convertidas.

## Revisión y reproducción

Cada uno de los 1.027 casos sigue [ADR 0002](adr/0002-revision-continua.md) con clave `BCN:<tramo>:area_sign`. Se compara B02 con la leyenda si hay una discrepancia y con la tipología en los casos exclusivos de diccionario. La ficha adjunta los restantes testimonios con ID, alta y distancia. Un archivo nunca confirma el derecho a estacionar. Si la huella o las fuentes del extracto ya no coinciden se retira la clasificación y un corte nuevo abre un aviso local de cobertura.

En una simulación limpia con la edición documental de siete conflictos se obtienen 2.669 expedientes antes de incorporar parkings o avisos del usuario. A los 1.641 que detalla el [inventario](inventario-15.md) se suman los 1.027 de paneles y la diferencia de capacidad del plano de AREA en 19. Una discrepancia únicamente de capacidad se conserva separada de una discrepancia de horario.

Si una base de revisión ya había importado el último corte antes de estos detectores, una sincronización explícita permite agregar los expedientes ausentes. Para las señales se exige la huella previa de vía pública o la pareja exacta de AREA y vía pública de la semilla distribuible. Para el plano se exige la identidad del corte AREA. Los metadatos suplementarios se adjuntan a cada caso nuevo. La repetición sobre versiones superadas deja intacto el historial.

Para verificar la semilla, ejecutar `.venv/bin/python -m unittest tests.test_area_signs`. Con los originales locales se reconstruye el índice completo y se compara byte a byte. El comando `.venv/bin/python -m services.ingestion.curbs` vuelve a contrastar además el inventario y los recuentos. El generador `build_sign_index()` devuelve los bytes y no sustituye el extracto fijado. Las pruebas utilizan bases temporales.
