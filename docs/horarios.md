# Barcelona · Horarios de toda la estancia

12 de diciembre de 2026 · [Datos de referencia](entrega-web-05.md) · [Revisión continua](adr/0002-revision-continua.md)

El filtro de horario permite buscar tramos cuya franja publicada queda completamente fuera de la estancia. El filtro de posible gratuidad limita aún más esa selección. En ambos casos hay que comprobar la señal de la acera, las reservas y los cambios temporales. La aplicación mantiene independientes el precio, el permiso y la ocupación.

## Pruebas que se pueden repetir

Cifras actualizadas con los [contrastes de las entregas 13 a 20](entrega-web-13-20.md).

En la simulación con datos abiertos, elige Visitante con distintivo C, Ali Bei, 42 y 500 m. Son horas de Barcelona y se excluye el instante de salida. Los 210 tramos del radio incluyen reservas. En el conjunto de la ciudad hay 10.469 tramos. La medición usa el corte de calle `b033d6f48549` sin complementos privados ni avisos de prueba. Cada ID cuenta una sola vez.

| Estancia | Fuera del horario publicado a 500 m | Posible gratuidad a 500 m | Posible gratuidad en Barcelona |
|---|---:|---:|---:|
| Sábado 12/12/2026, 10:00–11:00 | 133 | 0 | 0 |
| Domingo 13/12/2026, 10:00–11:00 | 195 | 108 | 5.807 |
| Lunes 14/12/2026, 19:30–20:30 | 2 | 0 | 0 |
| Lunes 14/12/2026, 22:00 al martes 15/12/2026, 08:00 | 201 | 108 | 5.807 |

Los dos tramos del lunes al atardecer son reservas DUM. En otros 199 tramos se cruza un cambio de horario, cinco están dentro y cuatro quedan por verificar. La consulta nocturna y la del domingo muestran 108 verdes mixtos, 33 azules y 54 DUM fuera del horario publicado. Por la noche se añaden tres exclusivas de horario parcial y tres reservas de autocar. A las 08:01 quedan 33 azules fuera y 168 tramos pasan a mixtos. Solo las 108 verdes tienen indicio de gratuidad. Para comprobar los cálculos, las [pruebas de horarios](../tests/test_timing.py) crean una base temporal y deshabilitan el catálogo privado del Mac.

| Ejemplo | Resultado |
|---|---|
| Ali Bei, 42 · tramo 19, lunes 19:30 al martes 08:30 | Coinciden con el horario publicado los primeros y los últimos 30 minutos. La franja intermedia dura 12 horas. El primer cambio es a las 20:00. El total queda pendiente. |
| Roger de Flor, 79 · tramo 7, lunes 10:00–11:01 | A las 11:00 se alcanza el límite del cálculo. El último minuto queda separado. El máximo real depende de la señal. |
| Pau Claris, 166 · tramo 8999, sábado 10:00–11:00 | El desacuerdo B02/B08 impide elegir una franja. Se conservan ambos textos. |
| Montbau · tramo 6602, lunes 20:00–22:00 | Hay que contrastar un horario especial con la señal. Se omiten el cálculo y el indicio. |
| Tramo 4934, domingo 10:00–11:00 | B02 incluye domingos y festivos. El cálculo ordinario para turismo C da 3,00 €. |

## Cómo se interpreta el horario

[El planificador](../services/app/planner.py) obtiene las ventanas semanales literales del [inventario de Barcelona B01, B02 y B08](auditoria/fuentes.json), atribuido a Ajuntament de Barcelona y BSM bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [El desglose](../services/app/timing.py) las recorta a la consulta, de hasta 168 horas reales. Cuenta los minutos transcurridos en UTC y expresa fechas con el desfase local. Rechaza horas de entrada o salida ambiguas e inexistentes. Si una frontera horaria resulta ambigua, el desglose queda pendiente.

El resumen de calle en `/api/compare` distingue cuatro estados de `timing.state`. Son `inside` cuando el horario publicado cubre toda la estancia, `outside` cuando queda enteramente fuera, `mixed` cuando la cobertura es parcial y `unknown` si falta evidencia. `timing.first` recoge el primer cambio dentro de la estancia. En `/api/option`, `timing.parts` cubre cada minuto una vez. La marca `limit` identifica la parte que excede el límite prudencial de cálculo acumulado en las franjas reguladas conocidas. No se presupone que una pausa o una pernocta reinicien el contador. [Los importes](entrega-web-05.md#fuentes-alcance-y-mantenimiento) se calculan por separado y mantienen sus comprobaciones originales.

El desglose distingue franjas sin cobertura ante una obra, reserva superpuesta, aviso activo, discrepancia, cambio estacional, texto ilegible o días sin [calendario revisado](auditoria/of-312.json). Una fecha dudosa conserva el cálculo parcial previo. Una estimación posterior aislada queda como referencia. Un festivo requiere mención expresa en B02. Una salida a medianoche deja fuera el día posterior. El desglose aporta contexto y no activa ninguna regla de acceso.

## Posible gratuidad y excepciones

- **Verde de uso mixto.** [AREA Verde](https://areaverda.cat/es/informacion/tipos-de-plazas/area-verde) indica, en su explicación general, que el estacionamiento fuera de regulación es libre y menciona excepciones por zona. [Aviso de BSM](https://bsmsa.cat/es/aviso-legal-i-privacidad). Se enlaza la orientación y se conserva la referencia de la consulta del 12/12/2026. La [evidencia archivada](auditoria/of-312.json) identifica la página y su huella. No se reproduce el tarifario. ParkAgent restringe el indicio a turismos, claves de tarifa y horario reconocidas y estancias completas fuera tanto de B02 como de una franja precautoria de lunes a sábado de 08:00 a 22:00. Excluye candidatos del piloto VH. Este criterio conservador puede omitir casos reales. `free_hint` nunca cambia `cents`, la ordenación por precio, el ahorro ni el permiso.
- **Piloto VH.** El [anuncio de BSM del 21/05/2025](https://areaverda.cat/es/noticias/nuevo-horario-de-regulacion-para-no-residentes-en-la-zona-vh) y la [publicación municipal del 26/05/2025](https://bcnroc.ajuntament.barcelona.cat/jspui/bitstream/11703/141858/6/Butlleti-Barcelona-Mobilitat_2025-06__06.pdf#page=1) sitúan el inicio previsto el 02/06/2025. En Montbau y Sant Genís dels Agudells, 160 tramos verdes del inventario de referencia indican hasta las 20:00. El anuncio menciona hasta las 22:00 para no residentes en laborables de lunes a viernes. [La ficha de control](auditoria/horarios.json) registra la publicación, la descarga y su significado. El barrio permite detectar candidatos, sin asignar aceras. Las consultas que tocan la franja en duda de lunes a viernes quedan en conflicto incluso sobre cortes antiguos. [El detector](../services/ingestion/area.py) conserva la evidencia en nuevos cortes, con claves como `BCN:6602:hours_vh`. El alta del ZIP de B02 el 01/10/2026 es posterior al anuncio y el CSV se repite desde 2025 T1. Sigue sin constar qué horario está vigente en el bordillo. Archivar el caso mantiene la precaución.
- **Azul, reservas y DUM.** [AREA Azul](https://areaverda.cat/es/informacion/tipos-de-plazas/area-azul) recoge diferencias por zona y día. [AREA DUM](https://areaverda.cat/es/informacion/tipos-de-plazas/area-de-distribucion-urbana-de-mercancias) prevé validación y excepciones. En ambas categorías y en las reservas de residentes y bus queda pendiente cualquier indicación de gratuidad. Consultar el horario de una reserva tampoco identifica las reglas que pueden aplicarse al terminar.
- **Calles sin regulación inventariada.** El [Plan de movilidad urbana 2024](https://bcnroc.ajuntament.barcelona.cat/jspui/bitstream/11703/128157/1/Pla%20de%20Mobilitat%20Urbana_bcn_2024.pdf#page=161) aporta contexto agregado. La capa [B07](inventario-15.md#estacionament-lliure) permite localizar 843 líneas etiquetadas como libres, pendientes de acreditar horario y vigencia por acera. Las vías sin evidencia directa permanecen sin cobertura.

## Aparcamientos de intercambio

La [capa 0 de intercambio de AMB](https://geoportal.amb.cat/geoserveis/rest/services/aparcaments_intercanvi/MapServer/0) aporta ocho puntos de estación y 904 plazas de capacidad nominal en la descarga del 12/12/2026. Se excluye la capa de terceros. La [consulta GeoJSON](https://geoportal.amb.cat/geoserveis/rest/services/aparcaments_intercanvi/MapServer/0/query?where=1%3D1&outFields=%2A&outSR=4326&f=geojson) se conserva [sin cambios](../services/regional/interchange.json). La [lectura](../services/regional/interchange.py) valida SHA-256, conserva el identificador de registro y presenta nombre, corredor de transporte, coordenadas y capacidad. La fecha de descarga no acredita vigencia. El punto identifica la estación y no confirma dónde se entra en coche.

**CC-BY 4.0 amb.cat** · Àrea Metropolitana de Barcelona. Fórmula de atribución del campo `AccessConstraints` del [servicio WFS](https://geoportal.amb.cat/geoserveis/services/aparcaments_intercanvi/MapServer/WFSServer?SERVICE=WFS&REQUEST=GetCapabilities), según las [condiciones de IDEAMB](https://www.amb.cat/s/web/area-metropolitana/dades-espacials/sobre-la-plataforma.html) y la [licencia CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Los metadatos de capa identifican la creación del registro técnico, sin fecha de publicación de los datos. El visor selecciona campos y normaliza espacios.

Las [condiciones de uso de AMB P+R](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcaments-d-intercanvi-p-r/condicions-d-us) y las [preguntas frecuentes](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcaments-d-intercanvi-p-r/preguntes-frequents) explican el registro, el uso del transporte público, la validación y posibles condiciones locales. Se enlazan sin importar fichas de la aplicación. La capa geográfica carece de precios, uso acreditado del transporte, estado de servicio y disponibilidad en directo. Conviene reconsiderar el cálculo y la ocupación cuando haya condiciones y observaciones fechadas con ID de recinto y licencia de reutilización. Para actualizar, contrastar las capas con los términos, revisar IDs y geometrías, sustituir el original y la huella únicamente tras comprobar el corte y repetir `.venv/bin/python -m unittest tests.test_interchange tests.test_timing`. Una descarga distinta queda sin activar hasta esa revisión.
