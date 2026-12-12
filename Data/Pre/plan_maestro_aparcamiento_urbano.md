---
title: "Asistente de estacionamiento urbano"
subtitle: "Plan maestro de producto, datos y desarrollo · Barcelona → España"
lang: es-ES
date: "12 de diciembre de 2026 · Versión 0.1"
---

## Guía de lectura

**Producto y mercado** · 1. Resumen ejecutivo · 2. Mercado, posicionamiento y validación · 3. Especificación del producto

**Viabilidad y ejecución** · 4. Auditoría Barcelona · 5. Motor de reglas · 6. Arquitectura técnica · 7. IA, seguridad y cumplimiento

**Negocio y expansión** · 8. Costes y métricas · 9. Hoja de ruta · 10. Expansión nacional · 11. Catálogo de fuentes · 12. Decisiones y preguntas

# 1. Resumen ejecutivo

**Decisión propuesta: iniciar una fase de viabilidad técnica y comercial en Barcelona antes de comprometer el desarrollo completo.** El producto será un asistente de estacionamiento en vía pública que responde, para una ubicación, vehículo, permiso y periodo de tiempo concretos, si existen opciones de estacionamiento compatibles, cuánto pueden costar y cuándo cambian sus condiciones. La principal ventaja competitiva será una base geoespacial de restricciones versionadas y verificables, con un motor de reglas explicable y una aplicación de uso sencillo.

La propuesta se inspira en SpotAngels, pero está adaptada al contexto español: estacionamiento azul, verde y mixto, residentes, DUM, reservas, vados, restricciones de acceso, diferencias municipales y prohibiciones temporales. No presupone disponer de plazas libres en directo ni pretende sustituir la señalización física o el pago en las aplicaciones autorizadas.

| Decisión inicial | Propuesta |
|---|---|
| Primera ciudad | Barcelona municipio; piloto acotado a barrios auditados. |
| Mercado inicial | Conductores particulares que visitan zonas desconocidas y profesionales itinerantes. |
| Producto | Mapa temporal, buscador, reglas por vehículo y permiso, escáner de señales y alertas. |
| Diferenciación | Planificar toda la estancia; indicar condiciones y evidencias; reconocer datos insuficientes. |
| Tecnología | PWA primero; API independiente, PostGIS, MapLibre, ingesta automatizada, app nativa después. |
| Negocio | Freemium B2C y profesional/B2B; pagos de aparcamiento fuera del MVP. |
| Expansión | Adaptadores por municipio; prioridad a calidad de datos, no tamaño de mercado por sí solo. |

**Hallazgo crítico de investigación.** Barcelona publica tres familias complementarias de datos: tramos, horarios y tarifas. En las fichas del catálogo nacional consultadas se muestran recursos del primer trimestre de 2026 publicados el 1 de abril de 2026. Las mismas fichas declaran una cobertura que termina en noviembre de 2025 y una frecuencia mensual; esa inconsistencia exige comprobar los recursos reales y contactar con B:SM antes de considerar actualizada la base. Existen además inventarios de señales, soportes, reservas y obras. Véanse B01–B12 en el catálogo del capítulo 11.

Este documento establece hipótesis y decisiones técnicas iniciales, no una garantía de cobertura ni una certificación jurídica. Los objetivos cuantitativos, tiempos y costes son propuestas de planificación, no resultados medidos. Los enlaces se han clasificado según la evidencia localizada; la descarga binaria, inspección de columnas y validación de campo quedan como trabajo de la fase 0.

# 2. Mercado, posicionamiento y validación

## 2.1 El problema que merece resolver

Hay cuatro problemas distintos: legalidad de estacionar, precio y duración, probabilidad de encontrar hueco y acceso al destino. No deben confundirse. Un tramo puede ser legal pero estar lleno; una plaza puede estar vacía pero reservada; el acceso por carretera puede estar restringido aunque el estacionamiento sea compatible; un permiso de aparcamiento no equivale a autorización de acceso ZBE.

El producto inicial debe resolver muy bien los dos primeros y ayudar a comprobar el tercero únicamente cuando existan datos autorizados y calibrados. La predicción de ocupación llegará después. La propuesta de valor: evitar búsquedas innecesarias, interpretar condiciones, reducir incertidumbre y ayudar a prevenir infracciones. Evitar la promesa comercial de «nunca más multas»: ni es verificable ni depende por completo del software.

Casos concretos:

- Visitante que llega a Barcelona el viernes por la noche y deja el coche hasta el sábado por la mañana. Quiere comparar el coste completo y evitar un cambio de regulación mientras duerme.
- Profesional que debe visitar cuatro clientes en distintos barrios y busca plazas compatibles con su vehículo, duración prevista y permiso de reparto, si lo tiene.
- Residente que estaciona fuera de su zona asignada; el motor no debe atribuirle automáticamente las condiciones de su barrio.
- Usuario que descubre una señal temporal por mudanza o una indicación especial en una plaza DUM. El escáner ayuda a entenderla, pero el resultado puede ser indeterminado si falta el resto del poste o no se conoce su ámbito.
- Conductor que necesita aparcamiento accesible: mostrar reservas verificadas y condiciones locales, sin inferir su derecho a utilizar una plaza a partir de una discapacidad declarada.

## 2.2 Competencia y sustitutos

Esta matriz es una guía de benchmarking funcional basada en las propuestas públicas de cada servicio. No sustituye una prueba de campo de sus versiones actuales. No debe inferirse que una función no existe simplemente porque no figure en su web.

| Producto | Qué aporta / qué debemos contrastar |
|---|---|
| [SpotAngels](https://www.spotangels.com/) | Referencia internacional: mapa, restricciones, aparcamiento gratuito, alertas y comunidad. Auditar cómo representa el lado de calle y la incertidumbre. |
| [Doobl](https://www.doobl.app/) | Competidor español prioritario: comprobar cobertura real de calles, predicción, zonas gratuitas, horarios, tarifas y filtros en Barcelona y alrededores. |
| [SMOU](https://www.smou.cat/) y [AREA](https://areaverda.cat/es) | Ecosistema oficial de Barcelona. Pago, información de estacionamiento y servicios de movilidad. Comparar especialmente el mapa y la planificación temporal. |
| [AMB Aparcament](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Pago y condiciones de zonas reguladas en municipios adheridos, incluso cuentas de empresa. Potencial aliado y competidor directo en información de tarifa. |
| [Parkopedia](https://www.parkopedia.com/) | Gran catálogo de aparcamientos; posible competidor de datos y de integración con navegadores. |
| [Parkunload](https://www.parkunload.com/) | Digitalización de zonas de carga, descarga y estacionamiento temporal regulado. Interés municipal y profesional. |
| [Parky.AI](https://apps.apple.com/es/app/parky-ai-intelligent-parking/id6446705281) | Lectura fotográfica de señales. Comparar respuesta ante catalán, paneles múltiples y excepciones. |
| [¿Y mi coche?](https://ymicoche.com/) y [tuzona](https://apps.apple.com/es/app/tuzona-aparcar-en-madrid/id6840090255) | Soluciones emergentes señaladas para Madrid; validar disponibilidad, cobertura y funcionalidades vigentes. |
| [Park4Dis](https://datos.gob.es/es/aplicaciones/park4dis) | Aparcamiento accesible y reglas locales; referencia para inclusión y acuerdos municipales. |
| EasyPark, Telpark, ElParking | Sustitutos habituales para el pago y parte de la planificación; no competir inicialmente en cobro de tasas. |

Protocolo competitivo: instalar las apps en iOS y Android; preparar 30 ubicaciones (azul, verde, DUM, no regulado, reservas, festivo, señal temporal); consultar los mismos vehículos y horas; medir cobertura, exactitud, tiempos de interacción, precio, alertas, explicación y comportamiento ante datos ausentes. Revisar también los términos de las APIs, no copiar ni extraer bases privadas. Guardar capturas propias y resultados en una matriz fechada.

## 2.3 Validación comercial antes de invertir

Entrevistar a 20–30 particulares y 10–15 profesionales. Reclutar tanto usuarios que ya utilizan SMOU como quienes aparcan sin aplicación. Preguntar por sus últimas tres experiencias reales, tiempo empleado, multas/incidentes, soluciones actuales, frecuencia y gastos; evitar preguntas hipotéticas sesgadas. Hacer una prueba de prototipo con 15 usuarios y ofrecer una beta con alerta o planificación real.

Probar dos landings: A, «encuentra dónde puedes aparcar durante toda tu estancia»; B, «planifica dónde estacionar en tus visitas de trabajo». Medir conversión a registro, activación y repetición, no solo clics. Presupuesto experimental orientativo: 300–800 € en campañas segmentadas, más captación orgánica y colaboraciones con gremios. Validar disposición a pagar con un plan de prueba o reserva sin cobro hasta contar con una versión operativa.

Hipótesis de éxito iniciales (no benchmarks del sector): al menos 60 % de entrevistados del segmento elegido describen un problema recurrente; 30 % de visitantes cualificados en prueba completan una consulta; 25 % de usuarios beta activados vuelven en cuatro semanas; al menos 3 de 10 empresas piloto aceptan seguir probando o pagar por valor demostrado. Revisar los umbrales según tamaño de muestra y observar intervalos de incertidumbre.

TAM/SAM/SOM: construir desde datos de parque móvil municipal, desplazamientos por motivo y población flotante, en lugar de multiplicar población por una suscripción. Fuentes: [INE](https://www.ine.es/), [DGT estadísticas](https://www.dgt.es/menusecundario/dgt-en-cifras/), [ATM Barcelona](https://www.atm.cat/), [IERMB / Institut Metròpoli](https://www.institutmetropoli.cat/). Evitar doble conteo de residentes y visitantes; separar demanda potencial de usuarios alcanzables.

# 3. Especificación del producto (PRD)

## 3.1 Flujos principales

**Buscar destino y estancia.** Dirección, ubicación actual o punto del mapa; fecha de llegada y de salida; vehículo y permisos opcionales. Mostrar tramos compatibles con toda la estancia, coste estimado, distancia peatonal y calidad de datos. Permitir filtrar por gratuidad, duración, pago, residentes, DUM (solo elegibles), tipo de vehículo y accesibilidad. No dibujar una plaza individual si la fuente solo describe un tramo o una zona.

**Consultar en la calle.** GPS con radio de precisión, selección manual del lado de la calle, ficha de regulación, siguiente cambio de condiciones y fuente con fecha. Si dos aceras cercanas tienen reglas diferentes, pedir selección; el GPS por sí solo no basta.

**Comprobar una señal.** Capturar el poste completo, paneles, flechas y contexto; pedir segunda foto si falta información. Mostrar texto interpretado, condiciones extraídas y lo que no se ha podido verificar. El usuario confirma dónde está aparcado; no se publica la extracción automáticamente.

**Estacionamiento activo.** Guardar ubicación localmente o sincronizarla si el usuario lo elige. Programar aviso antes del primer cambio relevante; permitir margen configurable, confirmar que se ha movido el vehículo, registrar finalización. Recalcular y comunicar cambios si entra una restricción validada. Explicar que las notificaciones no están garantizadas.

**Correcciones.** Botón para informar de señal ausente, cambio de tarifa, obras, error de lado, plaza inexistente o regulación incorrecta. Adjuntar fotografía opcional, fecha y ubicación; asignar expediente de moderación y comunicar estado. Un reporte no verificado puede activar una advertencia, nunca convertir una plaza en permitida automáticamente.

## 3.2 MVP y fases posteriores

| Prioridad | Funcionalidad / aceptación |
|---|---|
| P0 | Buscador y mapa de tramos auditados: consulta por fecha, estancia y perfil básico de vehículo. |
| P0 | Motor temporal determinista con estados permitido según datos, condicionado, prohibido, indeterminado y sin cobertura. |
| P0 | Ficha con horarios, coste si calculable, límite de estancia, motivo, procedencia, fecha y aviso de comprobar señal física. |
| P0 | Datos versionados; panel operativo de importaciones, anomalías, correcciones y desactivación de zonas. |
| P0 | Idiomas español y catalán; uso sin cuenta para consultar. Accesibilidad WCAG 2.2 AA como objetivo. |
| P1 | Sesión de aparcamiento, alertas locales/nativas y guardado de vehículo por perfil. |
| P1 | Escáner de señales con extracción estructurada, confirmación y revisión de conflictos. |
| P1 | Parkings alternativos y enlaces a aplicaciones oficiales de pago; coste y disponibilidad solo si la fuente los respalda. |
| P2 | Capa de plazas gratuitas verificadas, navegación, P+R, ZBE y acceso al itinerario como módulos separados. |
| P2 | Modo profesional, rutas de visitas, API comercial y expansión metropolitana. |
| P3 | Ocupación estimada, datos de flotas y predicción calibrada, acuerdos municipales, integración con operadores. |

Fuera de alcance de la primera versión: pago integrado, reserva de plazas públicas, cobertura nacional automática, asesoramiento legal individual, detección garantizada de todas las obras, navegación propia completa, publicación autónoma de datos generados por IA y visualización de plazas libres que no se hayan medido.

## 3.3 Diseño funcional y comunicación de confianza

Separar color de la categoría municipal y estado calculado: una plaza verde oficial no equivale a un resultado «permitido». Usar colores con texto/iconos, contraste suficiente y patrones para distinguir estados. En el mapa: permitido con condiciones conocidas, pago/acción necesaria, prohibido, desconocido y zona sin cobertura. El estado debe corresponder al perfil y periodo seleccionados.

La ficha del tramo muestra: tipo de zona, calle/lado, capacidad si consta, hora local, reglas aplicadas, coste estimado, instante límite, razones de incompatibilidad, qué permiso falta, fuente y fecha, posibles restricciones temporales no cubiertas, ruta peatonal y botón de reporte. Mostrar por separado «la plaza podría estar ocupada». No comunicar una confirmación absoluta cuando falten datos de señales temporales.

Ejemplo ficticio de salida: «Según la regulación registrada, compatible de 21:00 a 07:59. A las 08:00 comienza una reserva DUM que no admite tu perfil. No conocemos todas las prohibiciones temporales; comprueba el poste y las marcas antes de estacionar». Si la fuente solo dice que termina el pago, no concluir que a partir de entonces se permite aparcar: puede coexistir otra prohibición.

# 4. Fase 0: Barcelona, auditoría de datos y prueba de viabilidad

## 4.1 Qué fuentes descargaremos primero

Los recursos de B:SM se publican de forma separada. Importar las tres familias del mismo corte temporal, conservar los originales y resolver las claves reales mediante inspección. No asumir el nombre de las columnas, el CRS ni una relación uno-a-uno antes de descargar.

| ID | Recurso prioritario | Evidencia y tarea |
|---|---|---|
| B01 | Tramos AREA | ZIP 2026_1T, publicado 01/04/2026, 3,02 MB según catálogo. Identificar tramo, geometría, zona y códigos de horario/tarifa. |
| B02 | Horarios | ZIP 2026_1T, 8,7 KB. Determinar días, intervalos, excepciones y claves de unión. |
| B03 | Tarifas | ZIP 2026_1T, 2,73 KB. Clasificar categorías, precios, máximos, bonificaciones y vigencia. |
| B04–B07 | Señales, soportes, señalización y reservas | Evaluar relación entre poste, panel, código, geometría, orientación y extensión. No presumir que incluyen el texto de placas complementarias. |
| B08–B09 | DUM y carga/descarga | Cruzar geometría con tramos, determinar si representan reservas o sesiones históricas; deduplicar. |
| B10 | Obras | Ubicación y temporalidad; obra próxima no equivale por sí sola a prohibición de estacionar. |
| B11 | Aparcamientos | Alternativas fuera de vía pública; no convertir puntos de parking en plazas de calle. |
| B12–B18 | AREA, ordenanzas, ZBE, calendario, cartografía | Reglas normativas, festivos, límites, referencias geográficas y verificación operativa. |

La fecha de publicación de un fichero no es la fecha efectiva de las restricciones. A fecha de este documento, los catálogos consultados de tramos, horarios y tarifas no permiten demostrar que el corte de abril refleje diciembre de 2026. Consultar CKAN en directo y solicitar el último extracto operativo a B:SM.

## 4.2 Protocolo reproducible de auditoría

1. Inventariar cada fuente y distribución (URL, identificador estable, licencia, responsable, fecha de consulta, fecha de modificación, periodo efectivo). Descargar con timeout, reintentos, límites de tamaño y validación de MIME; conservar bytes originales y SHA-256. No ejecutar macros ni código contenido en descargas.
2. Abrir ZIP con protección contra Zip Slip y bombas de descompresión. Detectar BOM, codificación, separador, decimal, cabeceras, columnas, valores nulos, recuento, claves candidatas, dominios y cambios de esquema. El catálogo no prueba la estructura interna.
3. Determinar CRS a partir de documentación y rangos de coordenadas. Reproyectar a WGS84 para el intercambio y a ETRS89/UTM 31N (EPSG:25831) para análisis métrico local cuando corresponda. Nunca asignar SRID a ciegas; comprobar orden de ejes y correspondencia con calles conocidas.
4. Inspeccionar geometrías en QGIS: puntos, líneas, polígonos, lado de calzada, longitud, duplicados, cruces, desplazamientos, elementos fuera del municipio, falsos matches en vías paralelas y cambios históricos. Un punto de señal no equivale a alcance de señal.
5. Identificar cardinalidad de relaciones entre tramos/horarios/tarifas; obtener porcentaje de tramos sin regla, referencias inexistentes y conflictos; resolver códigos con documentación o consulta a la administración. Validar combinaciones de días, festivos, permisos y cambio de hora.
6. Comparar al menos dos snapshots equivalentes (2025_4T y 2026_1T o más nuevos que se localicen): altas, bajas, geometrías, horarios y tarifas. Un aumento o caída masiva debe bloquear publicación y generar alerta.
7. Generar un mapa de calidad, una tabla de campos realmente observados, informe de licencias y una lista de huecos por barrio. Publicar solo datos con origen y evidencia suficientes; poner en cuarentena el resto.
8. Crear una suite de casos dorados a partir de señales/ordenanzas contrastadas por dos revisores. Ejecutar el mismo motor y datos que se utilizarían en producción. Guardar fecha de visita, lado, coordenadas, contexto, texto y fotos anonimizadas.

Comandos de referencia para iniciar la prueba (ejecutar desde un entorno con acceso a red; no son resultados ya ejecutados):

```bash
mkdir -p raw/BCN/2026Q1
# Usar las URL directas B01-B03 del capitulo 11.
curl --fail --location --retry 3 --max-time 120 \
  "$TRAMS_URL" -o raw/BCN/2026Q1/trams.zip
sha256sum raw/BCN/2026Q1/trams.zip
unzip -l raw/BCN/2026Q1/trams.zip
```

Para metadatos de CKAN, probar `https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_show?id=trams-aparcament-superficie`, `id=horaris-aparcaments-superficie` y `id=tarifes-aparcament-superficie`. Son rutas candidatas según el patrón CKAN; validar respuesta y método de acceso antes de automatizarlas. Seleccionar recursos por fecha efectiva y nombre, no por posición en la lista.

## 4.3 Muestra de campo y criterios de paso

Piloto sugerido: Eixample (variedad de regulación y densidad), Gràcia (calles estrechas, residentes), Sant Martí (mezcla de tejido residencial, comercial y DUM) y una zona periférica de contraste. No extender el permiso del piloto a toda Barcelona. Seleccionar 200 tramos estratificados por tipo, barrio y fuente, incluyendo calles sin regulación registrada, intersecciones, señales temporales y cambios de horario. Auditar ambos lados donde proceda; si no es posible verificar un tramo, registrar como no evaluable. Separar muestra de ajuste y muestra ciega de evaluación.

| Métrica de viabilidad | Umbral inicial propuesto |
|---|---|
| Lectura/importación | 100 % de recursos P0 descargados, trazables y reproducibles. |
| Integridad | Al menos 99 % de referencias tramo-horario/tarifa resolubles en el subconjunto elegible; sin imputación silenciosa. |
| Geometría | Al menos 98 % de correspondencia correcta con lado/tramo en muestra ciega de datos publicados. |
| Falsos permitidos | Ningún falso «permitido» observado en los casos críticos y prueba ciega inicial; estimar intervalo, ampliar muestra. |
| Exactitud temporal/tarifa | Al menos 95 % en casos evaluables; los fallos críticos bloquean publicación aunque se alcance el porcentaje. |
| Cobertura útil | Objetivo: al menos 70 % de consultas de la zona piloto contestables con evidencia suficiente, sin inflar la cobertura por respuestas desconocidas. |
| Frescura | Política explícita por fuente, contacto municipal y tratamiento del dato vencido aprobado. |

Cero falsos permitidos en 200 casos no significa riesgo cero: el límite superior aproximado al 95 % para una proporción con cero fallos sería 3/200 = 1,5 % si la muestra fuera independiente y representativa. Aumentar casos críticos y no liberar áreas con dudas estructurales. Si falta acceso a una fuente actual de tramos o no se puede reconstruir el ámbito de las señales, limitar el MVP a la información AREA verificable, o pivotar al escáner local y planificación de zonas, en vez de falsear una cobertura exhaustiva.

# 5. Motor de reglas y modelo de dominio

## 5.1 Principio de diseño

La IA propone observaciones; el motor de reglas resuelve. Las decisiones se basan en hechos versionados, geografía, normativa, vigencia y perfil del conductor. Debe ser posible reproducir qué habría respondido la app a una consulta pasada con la versión de reglas y datos de aquel momento.

| Entidad conceptual | Contenido principal |
|---|---|
| Municipality | Código INE, jurisdicción, zona horaria IANA, límites, idiomas y versiones de normativa. |
| Road / curb segment | Referencia a vía, geometría de borde o segmento, lado definido respecto al sentido digitalizado, extremos, capacidad y precisión. |
| Parking zone | Zona regulada, sector de residente, categoría municipal original, polígono o relación con tramos. |
| Observation / sign | Código de señal, soporte, ubicación, orientación, paneles, texto, fecha, fuente y ámbito propuesto. |
| Rule | Efecto, ámbito espacial, vehículo/permiso, condiciones temporales, vigencia, prioridad jurídica, motivo y evidencia. |
| Schedule / calendar | Día de semana, periodos, excepciones por fechas, tipos de día y festivos locales, regionales y nacionales. |
| Tariff | Moneda, cuantía decimal o céntimos, intervalos, redondeo, máximos, bonificaciones y vigencia. |
| Source / snapshot | Publicador, URL, licencia, fecha efectiva/observada, hash, versión de importador, calidad y evidencia original. |
| Vehicle / entitlement | Categoría, dimensiones si proceden, distintivo ambiental, permisos por jurisdicción y sector; declarar/verificar por separado. |
| Restriction event | Prohibición o modificación temporal con inicio/fin, ámbito y estado de validación. |
| Decision / session | Consulta, versión de reglas, estados por intervalo, acciones requeridas y próxima transición. Sesiones privadas separadas. |
| Report / review | Aportación, evidencias anonimizadas, conflicto, moderador, resolución, historial y caducidad. |

PostGIS es la base transaccional; objetos crudos y evidencias se guardan en almacenamiento S3 compatible. Mantener el vocabulario municipal y un enum canónico (paid_rotation, resident_only, mixed, loading, accessible_reserved, free_verified, no_parking, no_stopping, unknown, etc.) en campos separados. Una nueva categoría municipal debe poder añadirse sin redefinir el modelo de permisos entero. Los segmentos pueden tener simultáneamente varias reglas, que se resuelven según alcance y periodo.

## 5.2 Algoritmo de evaluación

Entradas: punto o segmento seleccionado, llegada y salida, zona horaria, tipo de vehículo, distintivo, permisos declarados, dimensiones cuando correspondan y versión del dataset. Validar que la salida es posterior a la llegada y que el vehículo pertenece a un tipo soportado.

1. Seleccionar candidatos por proximidad espacial, lado y accesibilidad. Si la precisión no permite asignar un único borde, devolver candidatos; nunca tomar el más cercano automáticamente como cierto.
2. Obtener reglas aplicables por ámbito, jurisdicción, vigencia y perfil. Evaluar prohibiciones generales (vados, pasos, intersecciones, carriles reservados, etc.) solo si hay evidencia suficiente de su ámbito.
3. Construir todos los puntos de transición del periodo (inicio/fin de reglas, medianoche, festivos, horario de pago, excepciones, eventos, vigencia). Evaluar cada subintervalo semiabierto [inicio, fin). No basta comprobar la hora de llegada.
4. Aplicar jerarquía jurídica y semántica. Las órdenes de agentes, señalización circunstancial y otras señales deben tratarse conforme al Reglamento vigente; las reglas temporales confirmadas prevalecen donde corresponda. No resolver automáticamente toda colisión con «el dato más reciente» ni «la regla más restrictiva»: un conflicto sin jerarquía determinable devuelve indeterminado, conservando advertencias.
5. Evaluar autorizaciones, duración máxima, necesidad de ticket, restricciones de retorno/reestacionamiento, pagos y condiciones de usuario. Un permiso declarado no es un permiso emitido por la app. Si la estancia excede el máximo aplicable, marcar el conjunto incompatible o mostrar la opción de una estancia más corta; nunca recomendar eludir la regla renovando tickets.
6. Calcular tarifas por intervalos y tramos de precio usando céntimos/decimal, no coma flotante. Distinguir tarifa cero de ausencia de dato. Si no se conoce el redondeo, indicar rango o coste desconocido. No sumar tasas privadas y públicas como si fueran equivalentes.
7. Devolver estado, razones, fecha límite, acciones, fuente, frescura, limitaciones y próxima transición. La legalidad calculada, la ocupación y el acceso ZBE son campos separados. Si no hay regla suficiente, devolver desconocido, no gratuito.

Estados de salida propuestos: `compatible_known_rules`, `conditional`, `prohibited`, `unknown`, `out_of_coverage`. La UI evita «legal garantizado». `conditional` puede significar pago, permiso, acción o condición pendiente, no que la plaza esté disponible. La confianza es multidimensional: procedencia, recencia, precisión de geometría, completitud de reglas, existencia de conflictos y cobertura temporal. No usar un porcentaje inventado por la IA; definir niveles con criterios auditables.

## 5.3 Reglas temporales y casos de prueba

Usar zona `Europe/Madrid` para la península/Baleares y `Atlantic/Canary` en Canarias; almacenar instantes absolutos y conservar zona civil original. Una regla recurrente se define en hora local y se materializa para el periodo consultado. Tratar cambios DST, horas ambiguas/inexistentes, intervalos nocturnos, calendario por municipio y día laborable frente a hábil. Cada excepción tiene fuente, fecha de entrada y salida de vigor.

| Caso ficticio de prueba | Resultado esperado |
|---|---|
| DUM laborable 08–20, llegada 21:00, salida 09:00 | Si existe regla verificada de uso fuera de horario, estancia incompatible a partir de las 08:00 del siguiente laborable. |
| Zona de pago 09–14 y 16–20, estancia 13:30–16:30 | Separar intervalos; aplicar duración y cobro según ordenanza, sin asumir reinicio del máximo a las 16:00. |
| Residente de sector A en sector B | Aplicar permiso solo donde tiene validez. |
| Señal parcial sin flechas y dos lados cercanos | Indeterminado hasta delimitar el ámbito. |
| Obra a 30 m sin reserva de estacionamiento confirmada | Advertencia de posible afección, no prohibición inferida. |
| Señal temporal validada en tramo del martes 07–15 | Excluir estancia que se solapa con dicho periodo. |
| Domingo festivo local; horario «laborables» | Interpretar con la norma y calendario local, no solo con lunes-viernes. |
| Cambio de hora de otoño y primavera | Resolver intervalos sin sumar o restar automáticamente una hora de estacionamiento regulado. |
| Dos fuentes oficiales incompatibles, sin fechas efectivas claras | Indeterminado y abrir incidencia. |
| Calle sin datos AREA ni evidencia de estacionamiento permitido | Sin cobertura o desconocido, nunca gratis. |

Propiedades a probar automáticamente: idempotencia de importación; determinismo del motor; resultados coherentes al subdividir una estancia; toda prohibición confirmada que se solape impide compatibilidad; cambios de permisos solo afectan a reglas aplicables; no eliminar evidencia histórica; ningún dato caducado se convierte silenciosamente en verificado. Incorporar tests unitarios, de propiedades (Hypothesis), de integración y regresión de tarifas/horarios por municipio.

# 6. Arquitectura y ejecución técnica

## 6.1 Stack recomendado

Empezar con un monolito modular, no microservicios prematuros. Priorizar tecnologías open source y portabilidad. El equipo puede mantener el stack en infraestructura Docker/Coolify sin comprometer seguridad ni separar una decena de servicios antes de validar el negocio.

| Capa | Decisión propuesta |
|---|---|
| Web piloto | Next.js/TypeScript, PWA responsive, mapa MapLibre GL JS; i18n ES/CA. |
| Móvil | React Native/Expo con MapLibre Native, comprobar compatibilidad de SDK, build nativo, permisos y alertas en ambos sistemas antes de comprometerse. |
| API | FastAPI + Pydantic (Python), OpenAPI, servicios de dominio tipados y tests. Alternativa NestJS si el equipo prefiere TypeScript; evitar duplicar motor. |
| Geoespacial | PostgreSQL + PostGIS; GDAL, Pyogrio/GeoPandas, Shapely, PyProj; QGIS para QA manual. |
| Importadores | Python, adaptadores CKAN, WFS, ArcGIS, CSV/ZIP, GeoJSON, KML/KMZ, SHP; ejecución por scheduler/worker. |
| Mapas | MapLibre + PMTiles/OpenMapTiles o proveedor de teselas con licencia; teselas de restricciones propias desde PostGIS (Martin u otro servicio compatible). |
| Geocodificación | Pelias, Photon, Nominatim autogestionado o proveedor autorizado; validar precisión de calle/número y coste. |
| Rutas a pie | Valhalla u OSRM con perfil peatonal apropiado; servicio externo al comienzo si el contrato permite uso. |
| Almacenamiento | S3 compatible, bucket privado para evidencia, público solo para exportaciones sanitizadas. |
| Tareas/colas | Worker Python y tabla/outbox o Redis/Valkey con librería robusta; scheduler; n8n opcional para alertas operativas, no para el motor. |
| Auth | OIDC compatible, passkeys/social opcional; identidad anónima para consultas básicas; roles de administración con MFA. |
| Observabilidad | OpenTelemetry, Prometheus/Grafana, logs estructurados con redacción de datos sensibles, Sentry o alternativa. |

Documentación de referencia: [PostGIS](https://postgis.net/), [MapLibre](https://maplibre.org/), [Martin](https://martin.maplibre.org/), [PMTiles](https://docs.protomaps.com/), [GDAL](https://gdal.org/), [QGIS](https://qgis.org/), [FastAPI](https://fastapi.tiangolo.com/), [Expo](https://docs.expo.dev/), [Valhalla](https://valhalla.github.io/valhalla/), [Photon](https://github.com/komoot/photon). Confirmar licencias de cada dependencia, versiones y compatibilidad en el ADR técnico.

## 6.2 Flujo de datos y publicación

**Raw → staging → normalized → reviewed → published.** Un scheduler revisa catálogos y descarga cambios. Un adaptador específico de municipio transforma el recurso a observaciones normalizadas; el validador separa errores y deriva candidatos. El reconciliador cruza capas y genera reglas propuestas. Un operador revisa anomalías; el publisher activa una versión completa de datos de forma atómica. La API y las teselas consultan esa versión. Cada salida conserva procedencia, fecha y nivel de certeza.

Separar datos municipales originales de datos derivados de OpenStreetMap y de aportaciones privadas para facilitar cumplimiento de licencias, control de cambios y sustitución de fuentes. Esta separación por sí sola no determina la calificación legal de una base derivada; revisar cómo se combinan y redistribuyen. Mantener historial bitemporal (vigencia real y fecha en la que conocimos el hecho), IDs estables, hashes y adaptador versionado. Nunca sobrescribir la evidencia original.

Cadencia orientativa: verificar metadatos de fuentes P0 diariamente, descargar cuando cambien; comprobar normativa y tarifas semanalmente y ante avisos; festivos al publicar cada calendario; obras/eventos cada 15–60 minutos solo si hay feed operativo y licencia adecuados. Si no hay fuente reciente, mostrar lag y no prometer seguimiento continuo. Cada importador debe tener timeout, backoff, control de concurrencia, idempotencia, métricas y dead-letter/quarantine; jamás publicar un dataset vacío por error de upstream.

## 6.3 Diseño geoespacial y rendimiento

Usar GiST para geometrías y consultas de proximidad/ventana; índices B-tree para jurisdicción, estado, versión, vigencia y claves de unión según patrones medidos. Consultas de distancia en CRS métrico apropiado o `geography`; filtros espaciales acotados antes del cálculo temporal. Usar geometría simplificada únicamente para visualización, no para decisiones exactas. No usar un índice espacial del centro de la calle como único método de asignación de acera. Verificar planes con EXPLAIN (ANALYZE, BUFFERS) en entorno de ensayo y estadísticas de consultas.

Modelar claves primarias estables, restricciones de integridad, referencias y unicidad de snapshots; indexar FKs según acceso; utilizar tipos adecuados (timestamps con zona para instantes, date para calendarios, integer/decimal para precio). Reservar JSONB para datos variables y crudos; normalizar lo que se filtra o relaciona frecuentemente. Mantener transacciones cortas, pool de conexiones acotado, lotes para importación y rollback de versión. Particionar solo cuando las métricas de volumen y retención lo justifiquen. Usar roles separados para lectura pública, importación, moderación y administración; el cliente no conecta directamente con la base. Si se aplica RLS, probar aislamiento de usuarios y organizaciones.

Plan de escalado: teselas vectoriales cacheadas por versión y zoom; no generar una tesela pública distinta por usuario. Publicar geometrías/categorías estables, calcular estados personalizados para viewport acotado mediante API. Cachear resultados solo con clave completa (versión, calendario, intervalo, perfil/permiso relevante, zona), sin exponer IDs personales. Usar ETag, expiración e invalidación por cambios. Limitar tamaño de bbox, radios, estancia máxima consultable y rate limits; paginación y cuotas B2B. Objetivo preliminar: p95 API de consulta simple < 500 ms en datos piloto calientes, p95 mapa interactivo < 2 s en red representativa; medir cold cache, concurrencia y móviles modestos.

## 6.4 Contrato de API conceptual

| Endpoint | Finalidad |
|---|---|
| GET /v1/municipalities | Cobertura por municipio, fecha, capabilities y versión. |
| GET /v1/coverage | Polígonos o límites de cobertura y niveles de confianza. |
| GET /v1/tiles/{z}/{x}/{y}.mvt | Geometrías y categorías públicas versionadas. |
| POST /v1/parking/search | Destino, radio, periodo, vehículo y filtros; candidatos con estados. |
| POST /v1/parking/evaluate | Evaluación de segmento seleccionado y estancia completa. |
| POST /v1/sign-scans | Carga de foto, extracción asíncrona con límites y consentimientos. |
| POST /v1/reports | Corrección aportada por usuario; moderación posterior. |
| POST /v1/sessions | Aparcamiento activo, ubicación y alertas con autorización. |
| GET /v1/sources/{id} | Fuente, licencia, versión y fecha accesibles al usuario. |
| /v1/admin/* | Importaciones, diferencias, revisión, publicación, rollback, auditoría. |

Ejemplo de contrato de respuesta (valores ficticios, no datos de Barcelona):

```json
{
  "segment_id": "demo-123",
  "status": "conditional",
  "timezone": "Europe/Madrid",
  "next_change_at": "2027-01-11T08:00:00+01:00",
  "estimated_cost_cents": null,
  "required_actions": ["check_local_sign"],
  "reasons": ["TEMPORARY_RESTRICTIONS_NOT_COVERED"],
  "occupancy": "unknown",
  "dataset_version": "demo-v1",
  "evidence": [{"source_id": "demo", "quality": "partial"}]
}
```

Diseñar errores explícitos para fuente caída, fuera de cobertura, conflicto, perfil incompleto, hora ambigua, sin geometría y tarifa no calculable. Versionar API y vocabulario, documentar cambios incompatibles. Añadir límites y autorización por scope a todas las rutas privadas; idempotency key para mutaciones críticas. No guardar el perfil de vehículo en logs de solicitudes.

## 6.5 Repositorio y despliegue

Monorepo inicial recomendado: `apps/web`, `apps/mobile`, `services/api`, `services/ingestion`, `packages/contracts`, `rules/municipalities`, `infra/`, `docs/adr`, `tests/golden`, `fixtures/synthetic`. Los snapshots reales grandes irán a object storage, no al repo. Las reglas municipales se publican con versión, referencia legal y revisión; los secretos se inyectan por gestor de entorno y no se suben a Git.

Entornos independientes: local (Docker Compose), staging con copias anonimizadas y producción con datos reales aprobados. CI: lint, tipos, tests unitarios y de integración con PostGIS, migraciones de ensayo, contract tests, análisis de dependencias/SBOM, escáner de imágenes y secretos. Build reproducible con versiones fijadas; deploy por tags, healthchecks, rollback de app y rollback de datos independientes. Backups cifrados fuera del servidor, restauración probada mensualmente; objetivos iniciales RPO 24 h para datos reproducibles/operación y RTO 4 h, afinar para sesiones y aportaciones privadas.

Coolify puede alojar el piloto, con red privada entre API, worker y PostgreSQL. Evitar publicar Postgres/Redis; TLS, proxy inverso, rate limiting, firewall, cuentas de servicio de mínimo privilegio y monitorización de disco. Separar base de datos de otros proyectos si la carga crece; mantener presupuesto de almacenamiento de imágenes y teselas.

# 7. IA, comunidad, seguridad y cumplimiento

## 7.1 IA como extractor, no autoridad

Pipeline: detectar calidad/encuadre, OCR y modelo multimodal, extraer JSON conforme a esquema (señales, texto original, flechas, días, intervalos, vehículo, excepciones, tipo y confianza por campo), validación semántica y contra catálogos oficiales; comparar con observaciones cercanas. Si hay una señal parcialmente visible, no inventar texto. Solicitar evidencia adicional, preferiblemente sin tener que acercarse a una calzada ni interactuar mientras se conduce.

Alternativas a probar: PaddleOCR/Tesseract para texto, modelos multimodales alojados con API o modelos de pesos abiertos compatibles con el hardware, ONNX para detección local cuando sea viable. Medir exactitud por idioma (CA/ES, después otros), nocturnidad, reflejos, perspectiva, suciedad, flechas y paneles múltiples; conjunto de pruebas anotado por humanos. Los modelos pueden alucinar y confundir alcance. Un texto extraído correctamente no implica interpretación legal correcta. No entrenar ni reutilizar fotos de terceros fuera de sus términos.

Estimar coste por escaneo: número de fotos × coste de inferencia real + almacenamiento/transferencia + moderación; optimizar resolución y OCR previo, cachear solo contenido no personal de forma controlada, no enviar imágenes innecesarias. Elegir proveedores con acuerdo de tratamiento, retención y uso de datos compatibles. En beta, limitar escaneos y medir tiempo/coste por foto útil.

## 7.2 Operaciones de comunidad y calidad

Una contribución de comunidad debe incluir momento de observación, ubicación con precisión, tipo de incidencia y evidencia. Anonimizar rostros y matrículas antes de publicar; evitar solicitar fotos de personas. Detectar spam, duplicados, fotos antiguas, reportes coordinados y posiciones imposibles. No otorgar a nadie capacidad directa de modificar reglas verificadas; moderación con historial, revisión por pares para prohibiciones críticas, reputación solo como señal auxiliar y mecanismo de rectificación.

Panel de operaciones: semáforo de fuentes, última descarga y último cambio, diferencias por barrio, porcentaje de reglas desconocidas, incidencias abiertas, prioridad, versión activa, mapa de anomalías, restauración, auditoría. Botón de deshabilitar un barrio, regla o dataset sin desplegar nueva app. Ante un falso permitido: suspender recomendación afectada, analizar causa, corregir datos/algoritmo, regenerar, revisar casos similares y comunicar a usuarios afectados cuando corresponda.

## 7.3 Marco normativo y licencias

Fuentes estatales: [Real Decreto Legislativo 6/2015](https://www.boe.es/buscar/act.php?id=BOE-A-2015-11722), especialmente competencias municipales; [Reglamento General de Circulación](https://www.boe.es/buscar/act.php?id=BOE-A-2003-23514), especialmente artículos de parada/estacionamiento y orden de prioridad de señales; [RD 465/2025](https://www.boe.es/eli/es/rd/2025/06/10/465), actualización del catálogo de señalización. Consultar redacción consolidada y vigencia, incluidas modificaciones posteriores. En Barcelona contrastar ordenanza de circulación y ordenanzas fiscales con AREA/B:SM y decretos temporales. Las reglas de ZBE se verifican separadamente según municipio y vehículo.

Normativa de reutilización: [Ley 37/2007](https://www.boe.es/eli/es/l/2007/11/16/37/con), [Directiva UE 2019/1024](https://eur-lex.europa.eu/eli/dir/2019/1024/oj), [RGPD](https://eur-lex.europa.eu/eli/reg/2016/679/oj) y [LOPDGDD](https://www.boe.es/eli/es/lo/2018/12/05/3/con). Revisar además LSSI, normativa de consumo y condiciones de App Store/Google Play para suscripciones. Un enlace público no implica derecho de reutilización comercial o extracción masiva. Guardar licencia por distribución y fecha, atribución, modificaciones y obligaciones de compartir. CC BY requiere atribución; CC BY-SA/ODbL pueden activar obligaciones adicionales; CC BY-ND puede impedir difundir adaptaciones. No presuponer compatibilidad automática con base comercial propietaria. Si hay incertidumbre o falta de licencia, bloquear publicación hasta autorización escrita.

Cartografía e imágenes: [OSM copyright y licencia ODbL](https://www.openstreetmap.org/copyright), [política de teselas OSM](https://operations.osmfoundation.org/policies/tiles/), [política Nominatim](https://operations.osmfoundation.org/policies/nominatim/), [Mapillary](https://www.mapillary.com/) y [KartaView](https://kartaview.org/). Revisar licencias de imagen, datos extraídos, API y uso de IA por separado. No hacer scraping de Google Street View/Maps ni usar imagery bajo condiciones incompatibles para crear una base independiente. No utilizar el servidor público de teselas o Nominatim como backend comercial de uso intensivo.

## 7.4 Privacidad, seguridad y responsabilidad

Consultar sin cuenta y sin GPS obligatorio; permitir búsqueda manual. Ubicación precisa y matrículas son datos potencialmente personales. MVP sin matrícula obligatoria, seguimiento continuo ni almacenamiento de historial de movimientos por defecto. Perfil de vehículo puede usar categoría/etiqueta declarada; guardar permisos sin documentación identificativa salvo necesidad justificada. Pedir ubicación solo durante uso, segundo consentimiento separado para contribuciones, cámara, sincronización y notificaciones. Definir bases jurídicas y minimización para cada finalidad; no condicionar el uso básico a marketing.

Separar PII de información pública. Cifrado en tránsito y en almacenamiento; tokens cortos, rotación, MFA admin, RBAC, aislamiento por organización, auditoría de accesos, protección CSRF/CORS y anti-abuso. Validar cargas de imágenes y URLs contra SSRF, tamaño, MIME, metadatos y archivos maliciosos. Eliminar EXIF sensible tras conservar únicamente lo necesario; política de retención (propuesta: originales de escaneo no aportados, 24–72 h; aportaciones pendientes, 30–90 días; versiones anonimizadas según finalidad; revisar con DPO). Cumplir acceso, rectificación, supresión y portabilidad; contrato con subencargados, evaluación de transferencias y valorar EIPD si se introduce seguimiento sistemático o tratamiento de alto riesgo.

No automatizar navegación interactiva mientras el vehículo está en movimiento. Avisos de seguridad y responsabilidad: el usuario debe verificar señales y órdenes vigentes; las notificaciones pueden fallar, una obra puede no figurar. Esto no sustituye controles razonables de calidad ni permite excluir de forma absoluta las obligaciones legales del proveedor. Revisar términos y seguro de responsabilidad civil tecnológica con asesoría antes de beta abierta. Implementar canal de correcciones urgente, historial de decisiones limitado, política de compensación y respuesta a incidentes, sin prometer reembolso de multas.

# 8. Plan de negocio, costes y métricas

## 8.1 Monetización propuesta

| Nivel | Hipótesis inicial de oferta y precio |
|---|---|
| Gratis | Consulta de reglas, mapa, búsqueda y explicación; contribuciones. No poner información de seguridad básica tras paywall. |
| Plus | 2,99–4,99 €/mes o anual: perfiles adicionales, avisos avanzados, favoritos y planificación recurrente. |
| Profesional | 9,99–19,99 €/mes por usuario: destinos, jornadas, reglas DUM/vehículos, histórico opcional. |
| Flotas/API | Cuota mensual + uso/territorio, SLA y volumen. Validar precio con empresas y coste de mantener datos. |
| Afiliación | Redirigir a parkings privados o alternativas cuando sea relevante; señalizar publicidad y no alterar recomendación legal por comisión. |

Ingresos ilustrativos a 3,99 €/mes precio final por usuario: 10.000 MAU × 2 % = 200 suscriptores → 798 €/mes; 50.000 × 3 % = 1.500 → 5.985 €/mes; 50.000 × 9,5 % = 4.750 → 18.952,50 €/mes. El último es un escenario ambicioso, no previsión. Descontar impuestos (cuando proceda), comisiones de cobro/tienda, devoluciones, CAC, soporte, infraestructura, datos y personal. Ejemplo aritmético: 5.985 € con IVA español general del 21 % incluido equivalen a unos 4.946 € sin IVA antes de comisiones; verificar fiscalidad y territorios de venta.

No extrapolar ventas a 12 meses sin contemplar churn y crecimiento. Medir coste por usuario activado, margen por suscriptor, retención mensual, frecuencia real, valor de vida y recuperación del CAC. Para profesionales, medir minutos ahorrados, incidencias evitadas y cobertura de sus destinos reales. Priorizar validación de B2B si la retención del particular es baja.

## 8.2 Presupuesto preliminar

Estimaciones internas orientativas, no cotizaciones. Horas de ingeniería, campo y asesoría son el coste principal; servidor barato no equivale a operación barata. Las horas se pueden solapar entre perfiles, pero no deben contabilizarse dos veces.

| Bloque | Horas propuestas |
|---|---:|
| Auditoría de datos, licencias y prototipo geográfico | 80–140 h |
| Motor de reglas, API, ingesta y pruebas | 180–320 h |
| PWA, diseño, mapas e internacionalización | 100–180 h |
| Administración, moderación, seguridad y observabilidad | 80–140 h |
| Campo, QA, accesibilidad y piloto | 80–160 h |
| Total piloto P0 | 520–940 h |

A 45 €/h de coste interno hipotético, 23.400–42.300 €; a 65 €/h, 33.800–61.100 €. No incluye desarrollo móvil completo, contratos legales, adquisición ni soporte recurrente. La fase 0 debe tener un presupuesto independiente y un criterio de parada: 80–140 horas más costes de campo, sin comprometer el resto hasta aprobar. Con un desarrollador a 30 h efectivas/semana, 520–940 h implican unas 17–31 semanas de esfuerzo; con dos perfiles complementarios, el calendario puede reducirse, pero hay dependencias y trabajo de validación no paralelizable. No son fechas comprometidas.

| Coste recurrente | Piloto / hipótesis mensual |
|---|---|
| Hosting, backups, base, workers, monitorización | 60–250 € si se autogestiona y la carga es moderada. |
| Teselas/geocoding/rutas | 0–200 € de coste incremental al principio; autohospedaje tiene coste de cómputo y operación. |
| IA de escaneo | 10–150 € según volumen y modelo, validar por token/foto. |
| Almacenamiento y tráfico | 10–80 €; depende de fotos, teselas y backups. |
| Total técnico inicial | 80–680 €/mes, sin personas, legal, marketing ni contratos de datos. |
| Operación y QA | Reservar inicialmente 20–60 h/mes y aumentar si se incorporan ciudades/reportes. |

Prueba económica de punto de equilibrio: coste fijo mensual / margen de contribución unitario. Si la contribución efectiva es 2,50 € por suscriptor y los costes mensuales totales son 3.000 €, se requieren 1.200 suscriptores; a una conversión del 3 %, 40.000 MAU. Si la contribución baja o el coste de datos sube, la escala necesaria cambia. Validar con datos reales, especialmente el coste de soporte y moderación.

## 8.3 KPIs y riesgos

North Star propuesta: consultas de estancia completadas con recomendación útil y explicable en zonas auditadas, no descargas. Medir cobertura por jurisdicción y tipo, proporción de indeterminados, falsos permitidos, exactitud de hora/tarifa, edad del dato, incidentes por 1.000 consultas, tiempo de corrección, búsquedas que llevan a sesión, retención D7/D30, suscripción, CAC y margen. Analítica sin historial geográfico individual por defecto; eventos agregados y pseudonimizados cuando sea necesario.

| Riesgo | Mitigación y decisión |
|---|---|
| Fuente oficial antigua o incompleta | Política de caducidad, acuerdo municipal, aviso e inhibición de resultados si procede. |
| Falsos permitidos / daño reputacional | QA ciego, estados desconocidos, explicación, kill switch, revisión jurídica. |
| Datos heterogéneos entre ciudades | Adaptadores y paquetes normativos; no activar un municipio sin criterios de calidad. |
| Licencias incompatibles | Inventario por distribución, revisión legal y autorización; separar capas y no redistribuir sin permiso. |
| Bajo uso B2C / competencia municipal gratis | Consultas gratuitas y validación profesional/B2B; no desarrollar pagos propios de entrada. |
| Coste de fotos/moderación | Cuotas, revisión selectiva, fuentes oficiales, deduplicación, priorización según impacto. |
| Falta de acceso a prohibiciones temporales | Transparencia de cobertura, reportes, solicitudes al ayuntamiento, limitar promesas. |
| Dependencia de proveedor cartográfico/IA | Interfaces intercambiables, pruebas de coste y licencia, fallback sin IA. |
| Uso de ubicación personal | Minimización, consentimiento granular, controles, anonimización y retención. |

# 9. Hoja de ruta y equipo

La expansión es una secuencia de gates, no una fecha de lanzamiento a toda España. Las duraciones son orientativas para planificación interna; dependen de la frescura y calidad de los datos, disponibilidad del equipo y resultados de pruebas.

| Fase | Entregables y criterio de salida |
|---|---|
| 0 · Viabilidad (2–4 semanas orientativas con apoyo) | Descargas, inventario de campos, auditoría de 200 tramos, mapa QGIS/web, benchmark, entrevistas, licencias y Go/No-Go. |
| 1 · Núcleo (4–8 semanas) | Adaptador BCN, reglas temporales, cálculo de tarifas, API y fixtures dorados; publicación atómica, rollback. |
| 2 · PWA piloto (4–6 semanas) | Mapa, consulta estancia, perfil, fichas, fuentes, panel admin, accesibilidad y beta cerrada. |
| 3 · Alertas y escáner (3–6 semanas) | Pruebas de permisos iOS/Android, extracción estructurada, moderación y medición de coste. |
| 4 · Móvil/mercado (4–8 semanas) | App nativa si se valida repetición; onboarding, privacidad, ASO, planes de pago y soporte. |
| 5 · Expansión | Dos ciudades de datos distintos (p. ej. Girona y Madrid o Valencia). Medir esfuerzo incremental antes de añadir más. |

Roles mínimos: responsable de producto/CTO (prioridad y decisiones), ingeniero geoespacial/backend (ETL, motor y QA), frontend/móvil (mapa y UX), responsable de operaciones de datos (campo/moderación/contactos), apoyo de diseño/accesibilidad y asesoría legal/privacidad. Una persona puede asumir varios roles, pero ninguna debe aprobar por sí sola un cambio de reglas crítico sin revisión independiente.

## 9.1 Backlog para empezar inmediatamente

| ID | Trabajo | Definición de terminado |
|---|---|---|
| D01 | Crear registro de fuentes y descargar B01–B03 | Hash, metadatos, licencia y fecha efectiva; originales archivados. |
| D02 | Perfilado y diccionario de campos | Columnas reales, relaciones, CRS, ejemplos anonimizados, cobertura y anomalías. |
| D03 | Prototipo de tramos en QGIS | Mapa con lado, categorías, horarios vinculados, huecos y 20 ejemplos manuales. |
| D04 | Contactar B:SM y responsables de señales/obras | Solicitud de snapshots actuales, documentación, cambios y eventos. |
| P01 | Entrevistas y test de competencia | Registro de experiencias, mapa de carencias y 30 casos comparados. |
| E01 | ADR del stack y contrato de reglas | Arquitectura, límites, modelo de confianza y diseño revisado. |
| E02 | Motor mínimo y fixtures | Al menos los casos temporales críticos de §5.3 pasan. |
| Q01 | Auditoría ciega de campo | 200 tramos objetivo, resultados, falsos permitidos, coverage y plan de corrección. |
| L01 | Revisión de reutilización y privacidad | Matriz de licencia, atribución, base jurídica, retención, términos preliminares. |
| G01 | Decisión de inversión | Aprobar, reducir alcance o parar según datos, valor y coste. |

Antes de la primera publicación: autorizar únicamente barrios con auditoría aprobada; definir cobertura y limitaciones en la landing; verificar fuente de tarifas y ordenanzas; probar festivos y escenarios críticos; abrir canal de incidencias; asegurar backups/rollback; designar responsable de cambios urgentes.

# 10. Estrategia de expansión nacional y adquisición de datos

## 10.1 No todas las fuentes sirven para lo mismo

Clasificación que se utiliza en el catálogo del capítulo 11:

- **D — Dataset o servicio geográfico localizado:** se ha identificado una ficha oficial o servicio con recurso descargable/API. No implica que se hayan leído los registros ni probado el endpoint.
- **V — Visor, normativa o información oficial:** hay fuente local útil, pero hay que comprobar una distribución reutilizable o negociar exportación/licencia.
- **P — Portal o pista de descubrimiento:** punto de partida, no demuestra que haya un dataset de regulación.
- **A — Fuente auxiliar:** cartografía, calendario, ZBE, parkings, ocupación o estadísticas. No permite por sí sola afirmar legalidad en la calle.

La incorporación a producción exige además estado «auditado», no simplemente D. La prioridad de expansión que sigue es una propuesta por accesibilidad y variedad de datos, no una clasificación definitiva de los municipios. Los datos sobre parkings cerrados no cuentan como cobertura de aparcamiento en vía pública.

## 10.2 Orden inicial sugerido

| Ola | Ciudades candidatas | Motivo / condiciones |
|---|---|---|
| Barcelona | Barcelona | Datos enlazados de tramos/horarios/tarifas, señales y reservas; frescura pendiente. |
| Cataluña piloto ampliado | Girona, Terrassa, Sant Boi | Datos geográficos de aparcamiento o zona azul ya localizados. |
| Cataluña metropolitana | Sant Cugat, L'Hospitalet, Sabadell, Tarragona | Visores/inventarios oficiales; cerrar exportación, licencias y precisión. AMB como posible colaboración. |
| Grandes ciudades | Madrid, València, Zaragoza, Donostia, Pamplona | Geometrías y datos de estacionamiento verificables a nivel catálogo; formatos variados para probar adaptadores. |
| Otras candidatas | Vitoria, Murcia, Gijón, Santander, Palma, Málaga | Fuentes parciales, visores o datos antiguos; validar vigencia y cobertura. |
| Nacional | Resto de capitales, ciudades turísticas y núcleos metropolitanos | Descubrimiento automatizado, convenios y evidencia de demanda. |

Scoring propuesto (0–100): geometría y granularidad 25, cobertura normativa/temporal 20, frescura 15, licencia 15, disponibilidad automatizable 10, demanda 10, coste de mantenimiento 5. Bloqueos absolutos: falta de autorización para uso comercial, datos críticos obsoletos sin sustituto, ausencia de método de QA o imposibilidad de delimitar alcance. No rellenar puntuación con estimaciones hasta leer y probar el dataset.

## 10.3 Descubrimiento automatizado de ciudades y fuentes

El Catálogo Nacional, [datos.gob.es](https://datos.gob.es/es/catalogo), su [API](https://datos.gob.es/es/apidata), [SPARQL](https://datos.gob.es/es/sparql) y el [catálogo de iniciativas](https://datos.gob.es/es/iniciativas) son la base de descubrimiento. No todos los municipios federan sus datos y puede haber duplicados o endpoints obsoletos. Complementar con catálogos autonómicos, portales AOC, diputaciones, IDE locales, ArcGIS Hub, CKAN y solicitudes de datos. La [FEMP mantiene ejemplos de conjuntos municipales](https://datosabiertosfemp.es/frontend/web/index.php?r=dataset%2Findex_ejemplos), incluyendo aparcamientos y carga/descarga.

Buscar en español, catalán, euskera y gallego: aparcamiento, estacionamiento, zona azul, zona verde, SER, ORA, OTA, OLA, SARE, zona naranja, residentes, vados, reservas, PMR, carga y descarga, señalización vertical/horizontal, obras, ocupación de vía pública, autorizaciones, movilidad, aparcament, zona blava, zona verda, càrrega i descàrrega, estacionament, aparcamento, estacionamento, aparkaleku, TAO. Usar coincidencias de títulos/descripciones y clasificación humana; no suponer que un resultado es regulación por contener «aparcamiento».

Ejemplo de consulta SPARQL de descubrimiento, para adaptar y probar en el formulario/API oficial. No ejecutada ni validada en vivo; paginar y extraer distribuciones por ID después de descubrir datasets:

```sparql
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>
SELECT DISTINCT ?dataset ?title ?publisher WHERE {
  GRAPH <http://datos.gob.es/catalogo> {
    ?dataset a dcat:Dataset ; dct:title ?title .
    OPTIONAL { ?dataset dct:publisher ?publisher }
    FILTER(REGEX(STR(?title),
      "aparcamiento|estacionamiento|aparcament|estacionament|aparcamento|aparkaleku|zona azul|zona blava|carga y descarga|càrrega|señalización|senyalitzaci", "i"))
  }
} ORDER BY ?dataset ?title LIMIT 100 OFFSET 0
```

Para cada municipio, obtener código INE y límite, localizar fuentes, identificar responsable y licencias, añadir a registro, desarrollar adaptador mínimo con fixtures, auditar, revisar normativa, pilotar y publicar solo tras aprobar. Usar DCAT para metadatos, WFS/OGC API Features o ArcGIS FeatureServer para geometrías; WMS es principalmente visualización raster, no exportación vectorial garantizada. En ArcGIS consultar metadatos de capa, `maxRecordCount`, paginación y CRS; en WFS usar GetCapabilities, DescribeFeatureType y GetFeature con límites. Mantener adaptadores que detecten cambios de esquema. No extraer datos de servicios privados de pago sin permiso.

## 10.4 Contactos y solicitud tipo

Prioridad: B:SM/AREA, Ayuntamiento de Barcelona (Open Data, movilidad, infraestructuras y ocupación de vía pública), AMB, ICGC y responsables de cada portal local. Para datos que falten, usar solicitud de reutilización del organismo, [datos.gob.es/solicitud-de-datos](https://datos.gob.es/es/solicitud-de-datos) o el canal de transparencia correspondiente. No solicitar información personal de propietarios de vehículos o permisos individualizados.

Texto base de solicitud: «Estamos desarrollando una herramienta de consulta de regulación de estacionamiento en vía pública, con especial interés en informar correctamente al usuario de las restricciones temporales y por tipo de vehículo. ¿Disponéis de un conjunto de datos reutilizable actualizado de tramos por lado de calle, horarios, tarifas, reservas y prohibiciones temporales, con identificadores estables, vigencia, geometrías y documentación? Nos gustaría conocer la licencia de reutilización comercial, frecuencia de actualización, formato/API y, si existe, acceso a cambios incrementales. No necesitamos matrículas, titulares ni datos personales. Agradeceríamos contacto técnico y procedimiento para comunicar errores». Incluir casos de uso, atribución, propuesta de intercambio de correcciones y contacto comercial si procede.

# 11. Catálogo de fuentes y enlaces operativos

Los enlaces siguientes identifican recursos localizados durante la investigación del 12/12/2026 y referencias de trabajo. Los recursos de descarga son enlaces anunciados por las fichas, no archivos inspeccionados. El catálogo adjunto en JSON permite usar estos registros como semilla de un inventario técnico. Las fuentes P/V requieren descubrir o acordar una distribución; las A son auxiliares, no evidencia suficiente de permiso. Verificar siempre licencia por recurso, fecha efectiva, integridad, disponibilidad y restricciones de acceso. Cuando no consta fecha o licencia en este inventario, está pendiente de comprobación y no debe asumirse.



## 11.1 Barcelona: fuentes primarias y complementarias

| ID / tipo | Fuente y enlaces | Utilidad, evidencia y límites |
|---|---|---|
| B01 / D | **Barcelona**: [Tramos de aparcamiento en superficie](https://datos.gob.es/es/catalogo/l01080193-informacion-de-los-tramos-de-los-aparcamientos-en-superficie-en-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/40743bb8-e4e0-457f-aa15-87007a0bdb6a/resource/ee11333b-361e-4076-bcba-bf12cf6876e5/download) · [Anexo 1](https://opendata-ajuntament.barcelona.cat/data/dataset/trams-aparcament-superficie) | ZIP con CSV 2026 T1, 3,02 MB; publicación 01/04/2026. Cobertura declarada hasta noviembre de 2025; comprobar vigencia y claves de unión. Licencia: CC BY 4.0. |
| B02 / D | **Barcelona**: [Horarios de aparcamiento en superficie](https://datos.gob.es/es/catalogo/l01080193-informacion-de-los-horarios-de-los-aparcamientos-en-superficie-en-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/a9f5eb1e-5aeb-40a2-8f66-c27d2a40c816/resource/9c75edf2-8343-4291-86d2-a6ebde8a77b9/download) · [Anexo 1](https://opendata-ajuntament.barcelona.cat/data/dataset/horaris-aparcaments-superficie) | ZIP con CSV 2026 T1, 8,7 KB; horarios y códigos asociados; verificar granularidad, festivos y excepciones. Licencia: CC BY 4.0. |
| B03 / D | **Barcelona**: [Tarifas de aparcamiento en superficie](https://datos.gob.es/es/catalogo/l01080193-informacion-de-las-tarifas-de-los-aparcamientos-en-superficie-en-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/c401d753-4e78-4760-9943-fff34d90e3d0/resource/87e78408-f684-4b2c-8762-1c4795dfb79c/download) · [Anexo 1](https://opendata-ajuntament.barcelona.cat/data/dataset/tarifes-aparcament-superficie) | ZIP con CSV 2026 T1, 2,73 KB; contrastar importes con ordenanzas fiscales y categoría de vehículo. Licencia: CC BY 4.0. |
| B04 / D | **Barcelona**: [Inventario de señales verticales](https://datos.gob.es/es/catalogo/l01080193-inventario-de-las-senales-de-la-red-de-infraestructuras-de-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/e8e20e82-eef6-4185-ab8e-7c95c22695fb/resource/5c7e84ab-6cc1-405c-b886-330292ff25d1/download) | CSV 33,26 MB. Identificar códigos, soportes, coordenadas, orientación y paneles complementarios; no inferir alcance lineal sin evidencia. |
| B05 / D | **Barcelona**: [Inventario de soportes de señales verticales](https://datos.gob.es/es/catalogo/l01080193-inventario-de-los-soportes-de-senales-verticales-de-la-red-de-infraestructuras-de-la-ciudad-de-barcelona) | CSV anunciado de 15,94 MB; comprobar relación de soporte con señal y geometría. |
| B06 / D | **Barcelona**: [Inventario de señalización](https://datos.gob.es/es/catalogo/l01080193-inventario-de-senalizacion-de-la-red-de-infraestructuras-de-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/1f28a292-a8e4-4f04-b9f4-cf4f587d359b/resource/c848da59-ef08-4f70-b0cf-85c5378796da/download) · [Anexo 1](https://opendata-ajuntament.barcelona.cat/data/dataset/1f28a292-a8e4-4f04-b9f4-cf4f587d359b/resource/8defce61-d309-4811-a16e-69a8a11ee848/download) | ZIP CSV 3,66 MB y ZIP JSON; publicado 01/04/2026. Comprobar solapamientos con inventario vertical. Licencia: CC BY 4.0. |
| B07 / D | **Barcelona**: [Inventario de estacionamientos reservados](https://datos.gob.es/es/catalogo/l01080193-inventario-de-estacionamientos-reservados-de-la-red-de-infraestructuras-de-la-ciudad-de-barcelona1) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/14f13e0d-3feb-4688-ad63-e1ca9d1e479f/resource/93d8128d-417d-44da-87cb-df7420c40641/download) | CSV 13,3 MB. PMR, otras reservas; contrastar tipologías y vigencia. |
| B08 / D | **Barcelona**: [Estacionamientos del área DUM](https://datos.gob.es/es/catalogo/l01080193-estacionamientos-del-area-de-distribucion-urbana-de-mercancias-dum-de-la-ciudad-de-barcelona1) · [Anexo 1](https://opendata-ajuntament.barcelona.cat/data/dataset/estacionaments-dum) | Actualización de ficha 26/03/2026. Determinar si son operaciones históricas, inventario o ambos; no usar como disponibilidad en directo. |
| B09 / D | **Barcelona**: [Zonas de carga y descarga](https://datos.gob.es/es/catalogo/l01080193-zonas-de-carga-y-descarga-en-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/57c42840-caea-4a08-887b-5938de7c01cc/resource/2e4f19d4-1032-491c-9d42-fb35847b9dc6/download) | CSV 1,58 MB anunciado de 2021; frecuencia declarada semanal no demuestra frescura. Hay otros formatos; preferir muestra ligera. Licencia: CC BY 4.0. |
| B10 / D | **Barcelona**: [Obras en el espacio público](https://datos.gob.es/es/catalogo/l01080193-obras-en-el-espacio-publico-de-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/fd9f355f-2160-4f89-96a1-6ece3924e3bd/resource/a135df48-7222-4fd3-8b1c-ef3620998d10/download) · [Anexo 1](https://opendata-ajuntament.barcelona.cat/data/dataset/fd9f355f-2160-4f89-96a1-6ece3924e3bd/resource/d95d7f62-4417-4809-95fb-f1c211cb001e/download) | ZIP CSV 2026 T1, 5,95 MB; frecuencia declarada diaria. La presencia de una obra no implica prohibición de aparcar. |
| B11 / A | **Barcelona**: [Aparcamientos en la ciudad](https://datos.gob.es/es/catalogo/l01080193-aparcamientos-en-la-ciudad-de-barcelona) · [Recurso](https://opendata-ajuntament.barcelona.cat/data/dataset/a8b29664-ab16-4341-9460-33f60d048d82/resource/8104b9b9-217e-4c7d-b323-c7b4419d2800/download) | CSV anunciado de 2023; alternativas de parking, no inventario suficiente de plazas legales de calle. |
| B12 / V | **Barcelona**: [AREA: tipos de plaza y condiciones](https://areaverda.cat/es) · [Anexo 1](https://areaverda.cat/es/informacion/tipos-de-plazas/area-de-distribucion-urbana-de-mercancias) | Información del operador; contraste humano de zonas, tiempos máximos y excepciones. En DUM verificar señal y condiciones de autorización. |
| B13 / V | **Barcelona**: [Ordenanza de circulación de peatones y vehículos](https://cido.diba.cat/normativa_local/3925/ordenanca-de-circulacio-de-vianants-i-de-vehicles-ajuntament-de-barcelona) · [Anexo 1](https://ajuntament.barcelona.cat/norma-portal-juridic/#vid/circulacio-vianants-i-vehicles-840951999) | Fuente normativa; comprobar texto consolidado y vigencia, no copiar solo resúmenes. |
| B14 / V | **AMB**: [Estacionamiento metropolitano regulado](https://www.amb.cat/s/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament.html) · [Anexo 1](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Información y tarifas municipales; solicitar exportación autorizada y semántica de zonas. |
| B15 / A | **AMB**: [ZBE Rondas de Barcelona](https://www.zbe.barcelona/) | Restricciones de acceso distintas de las de estacionamiento. Consultar límites, calendarios y excepciones actuales; buscar capa oficial reutilizable. |
| B16 / A | **Cataluña**: [Calendario de fiestas locales](https://analisi.transparenciacatalunya.cat/Treball/Calendari-de-festes-locals-a-Catalunya/b4eh-r8up) · [Recurso](https://analisi.transparenciacatalunya.cat/api/v3/views/b4eh-r8up/export.csv?accessType=DOWNLOAD) | CSV Socrata, actualización de ficha 10/04/2026. Verificar años disponibles y correcciones; distinguir festivo y día laborable. |
| B17 / A | **Cataluña**: [ICGC: cartografía urbana, ortofotos y descargas](https://www.icgc.cat/es/Geoinformacion-y-mapas/Datos-y-productos/Geoinformacion-urbana) · [Anexo 1](https://www.icgc.cat/es/Geoinformacion-y-mapas/Datos-y-productos/Geoinformacion-cartografica) · [Anexo 2](https://visors.icgc.cat/appdownloads/) | Geometría base para comprobación, no regulación. Comprobar licencia del producto y resolución/fecha. |
| B18 / P | **Barcelona**: [Open Data BCN](https://opendata-ajuntament.barcelona.cat/data/es/) | Descubrir ejes, tramos viarios, distritos, guals/vados, zonas de residentes, plazas de motos, eventos y cortes. Consultar al operador por señalización temporal no inventariada. |
| B19 / V | **Barcelona**: [SMOU](https://www.smou.cat/) | Servicios operativos y competencia; pedir acuerdos de datos, no asumir API pública ni extraer datos de la app. |
| B20 / P | **Barcelona**: [Portal jurídico municipal](https://ajuntament.barcelona.cat/norma-portal-juridic/) | Localizar la ordenanza fiscal vigente de estacionamiento, anexos y modificaciones por ejercicio; comprobar fechas de entrada en vigor. |


## 11.2 Cataluña y área metropolitana

| ID / tipo | Fuente y enlaces | Utilidad, evidencia y límites |
|---|---|---|
| C01 / D | **Girona**: [Cartografía de aparcamientos en vía pública](https://umat.girona.cat/apps/api/descarrega/items/184/) · [Anexo 1](https://web.girona.cat/mobilitat/aparcaments/zones/blaves) | Ficha de geometrías de zona azul, verde, DUM, PMR, taxi y bus; verificar GeoJSON/WMS y atributos. Horarios en web municipal. |
| C02 / D | **Terrassa**: [Zona azul](https://opendata.terrassa.cat/dataset/zona-blava-de-terrassa) · [Recurso](https://opendata.terrassa.cat/dataset/6cc9fc58-05e2-4fbd-a449-35b5ef05f47e/resource/aec416ef-5ae1-400e-8a18-81e5992678fb/download/kmlterrassa_cidzonablava.kmz) · [Anexo 1](https://www.terrassa.cat/aparcament) | KMZ; fecha de creación 2020, periodicidad declarada mensual; no confirmada vigencia. Visor de aparcamiento oficial complementario. Licencia: CC BY (ver versión). |
| C03 / D | **Sant Boi de Llobregat**: [Aparcaments zona blava](https://dadesobertes.santboi.cat/datasets/santboi::aparcaments-zona-blava) · [Recurso](https://dadesobertes.santboi.cat/api/download/v1/items/1a6044927ed74eeb8de0593d2efa9991/geojson?layers=4) · [Anexo 1](https://cartoweb.santboi.cat/server/rest/services/OD/Mobilitat_aparcaments/FeatureServer/4) | ArcGIS FeatureServer capa 4; GeoJSON, CSV, SHP; fecha 07/04/2026. Comprobar licencia, paginación y atributos. |
| C04 / V | **Sant Cugat del Vallès**: [GeoCiutat municipal](https://geociutat.santcugat.cat/geoportal/) | Capas de estacionamiento regulado, DUM, PMR, vados, parquímetros y ZBE. Localizar WFS/servicio y condiciones de uso; WMS no garantiza descarga vectorial. |
| C05 / V | **L'Hospitalet de Llobregat**: [La Farga: estacionamientos regulados](https://www.lafarga.com/corporatiu/estacionamientos-regulados-hospitalet/) | Información por zonas y horarios. Solicitar geodatos y normas actualizadas. |
| C06 / V | **Sabadell**: [Regímenes y directorio de zona azul](https://web.sabadell.cat/index.php?Itemid=436&id=83661&option=com_content&view=article) · [Anexo 1](https://www.sabadell.cat/ca/directori-inici/repertori-transports/repertori-aparcaments-en-zona-blava) | Información de distintos regímenes, callejero/directorio. Solicitar geometría y tarifas. |
| C07 / P | **Tarragona**: [Catálogo AOC/Seu-e: Tarragona Mobilitat](https://dadesobertes.seu-e.cat/dataset/?license_id=cc-by&vocab_cps_system=structure&vocab_tipus_vista=mapa) | Listado de movilidad con referencia a CSV 30/09/2026. Confirmar ficha productiva, geometría, cobertura y permiso; no se ha verificado distribución de aparcamiento. |
| C08 / P | **Badalona**: [Open Data Badalona](https://opendata.ajuntament-badalona.cat/) · [Anexo 1](https://datos.gob.es/es/iniciativas/open-data-badalona) | Portal e información AMB. Revisar licencia individual: referencia al portal con CC BY-ND 4.0; no presumir permiso de transformación. |
| C09 / V | **El Prat de Llobregat**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C10 / V | **Sant Joan Despí**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C11 / V | **Sant Just Desvern**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C12 / V | **Santa Coloma de Gramenet**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C13 / V | **Esplugues de Llobregat**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C14 / V | **Castelldefels**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C15 / V | **Montgat**: [Servicio AMB: información de estacionamiento](https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/zones-d-estacionament/aparcament/informacio-de-servei) | Fuente compartida de información y tarifas; solicitar geometrías, ordenanza y licencia al municipio. No implica dataset por calle. |
| C16 / P | **Cataluña**: [Portal de datos abiertos de Cataluña](https://analisi.transparenciacatalunya.cat/) | Descubrimiento Socrata y capas autonómicas. Buscar aparcament, zona blava, DUM, mobilitat; complementar con AOC. |
| C17 / P | **Cataluña**: [Datos abiertos de entidades locales AOC](https://dadesobertes.seu-e.cat/) | Descubrimiento de catálogos municipales no necesariamente federados. Buscar por organismo y temática; validar distribución. |


## 11.3 Resto de España: fuentes municipales localizadas

| ID / tipo | Fuente y enlaces | Utilidad, evidencia y límites |
|---|---|---|
| E01 / D | **Madrid**: [SER: calles y número de plazas](https://datos.madrid.es/dataset/218228-0-ser-calles) · [Recurso](https://datos.madrid.es/dataset/218228-0-ser-calles/resource/218228-1-ser-calles-csv/download/calles-ser-2026-11-30.csv) · [Anexo 1](https://datos.gob.es/es/catalogo/l01280796-servicio-de-estacionamiento-regulado-ser-calles-y-numero-de-plazas1) | CSV 30/11/2026, 4,01 MB; publicado 03/12/2026, ETRS89. Contrastar geometría, tramo, acera y plazas individuales. Licencia: CC BY 4.0. |
| E02 / D | **Madrid**: [Reservas de carga y descarga](https://datos.madrid.es/dataset/208072-0-carga-descarga) · [Recurso](https://datos.madrid.es/dataset/208072-0-carga-descarga/resource/208072-0-carga-descarga-geo/download/carga-y-descarga-30-11-2026.geo) | Recurso .geo anunciado, 30/11/2026; publicado 03/12/2026. Horarios pueden faltar; verificar tipo real y alcance. Licencia: CC BY 4.0. |
| E03 / A | **Madrid**: [SER: tiques de aparcamiento](https://datos.gob.es/es/catalogo/l01280796-servicio-de-estacionamiento-regulado-ser-tiques-de-aparcamiento1) · [Anexo 1](https://datos.madrid.es/dataset/300470-0-ser-uso-parquimetros) | Registros históricos; recurso 2025 T4 anunciado de 238 MB. Uso estadístico, no ocupación real de plazas. |
| E04 / P | **Madrid**: [Catálogo SER y estacionamiento](https://datos.madrid.es/dataset/?tags=SER&tags=estacionamiento) | Descubrir parquímetros, autorizaciones agregadas, áreas, inventario de señales y plazas individuales; contrastar con ordenanza de movilidad. |
| E05 / D | **València**: [Aparcaments ORA](https://opendata.vlci.valencia.es/dataset/aparcaments-ora-aparcamientos-ora) · [Recurso](https://geoportal.valencia.es/server/rest/services/OPENDATA/Trafico/MapServer/205/query?where=1=1&outFields=%2A&f=json) · [Anexo 1](https://geoportal.valencia.es/server/rest/services/OPENDATA/Trafico/MapServer/205) | ArcGIS MapServer capa 205; GeoJSON/WFS/SHP anunciados. Revisar atributos de tipo/color y completar horarios por zona. Licencia: CC BY 4.0. |
| E06 / D | **Zaragoza**: [Zonas de estacionamiento regulado](https://www.zaragoza.es/web/espacio-de-datos/servicio/catalogo/332) · [Recurso](https://idezar-sig.zaragoza.es/servicios/geoserver/movilidad/wfs?service=WFS&version=2.0.0&request=GetCapabilities) · [Anexo 1](https://www.zaragoza.es/sede/portal/movilidad/trafico/estacionamiento) | WFS movilidad, capa MU1_zonas_reguladas; verificar vigencia, metadatos de cobertura hasta julio de 2025 y relación con ocupación. |
| E07 / D | **Zaragoza**: [Carga y descarga](https://www.zaragoza.es/sede/portal/datos-abiertos/servicio/catalogo/2720) | Referencia de catálogo incluida en ejemplos FEMP; comprobar distribución vigente y campos de horarios. |
| E08 / D | **Donostia / San Sebastián**: [Zonas de OTA](https://datos.gob.es/es/catalogo/l01200697-zonas-de-ota) · [Recurso](https://www.donostia.eus/datosabiertos/recursos/transporte-ota/TAO_OrdainduBeharrekoEremuak.zip) | SHP y WMS; sectores/tipo, tarifas y horarios indicados en ficha; comprobar atributos y vigencia, EPSG:25830. Licencia: CC BY-SA 3.0. |
| E09 / D | **Pamplona / Iruña**: [Estacionamiento regulado por zonas](https://datosabiertos.navarra.es/dataset/spapamplona_segu_lin_esregzonas) · [Recurso](https://sig.pamplona.es/descargas/SEGU_Lin_EsRegZonas.zip) · [Anexo 1](https://www.pamplona.es/la-ciudad/geopamplona/descargas) | SHP/WFS, referencia 01/10/2025. GeoPamplona publica otras capas de sectores, señalización, reservas y parquímetros. |
| E10 / V | **Vitoria-Gasteiz**: [Estacionamiento regulado OTA](https://datos.gob.es/es/catalogo/l01010590-estacionamiento-regulado-en-superficie-ota) · [Anexo 1](https://www.vitoria-gasteiz.org/wb021/was/contenidoAction.do?idioma=es&uid=_322669dd_12392bd72e2__7fd0) | HTML/visor, actualización noviembre de 2025; solicitar distribución vectorial y normativa vigente. Licencia: CC BY 4.0 (ficha). |
| E11 / D | **Santander**: [Zonas OLA](https://datos.gob.es/es/catalogo/l01390759-zonas-ola) · [Recurso](http://datos.santander.es/api/rest/datasets/zonas_ola.jsonld) | Referencia histórica de 2013, endpoint HTTP antiguo; riesgo de obsolescencia, no utilizar como dato actual. |
| E12 / D | **Gijón / Xixón**: [Aparcamientos zona ORA](https://datos.gob.es/es/catalogo/l01330241-aparcamientos-zona-ora1) · [Recurso](https://opendata.gijon.es/descargar.php?id=803&tipo=KML) | KML histórico de 2019; buscar actualización antes de evaluar reglas actuales. Licencia: CC BY 3.0 ES. |
| E13 / A | **Gijón / Xixón**: [Aparcamientos en superficie y PMR](https://datos.gob.es/es/catalogo/l01330241-aparcamientos-en-superficie1) · [Recurso](https://opendata.gijon.es/descargar.php?id=452&tipo=KML) · [Anexo 1](https://datos.gob.es/es/catalogo/l01330241-aparcamientos-para-personas-con-movilidad-reducida) · [Anexo 2](https://opendata.gijon.es/descargar.php?id=449&tipo=KML) · [Anexo 3](https://opendata.gijon.es/descargar.php?id=450&tipo=KML) | KML de superficie; PMR y motos como capas auxiliares, comprobar si vigentes. |
| E14 / V | **Murcia**: [Geoportal municipal](https://geoportal.murcia.es/) · [Anexo 1](https://transparencia.mimurcia.murcia.es/de/portal-de-datos-abiertos/catalogo) | Capas/visores SER 2026, carga y descarga y horarios; localizar servicios y licencias. |
| E15 / V | **Palma**: [ORA: MobiPalma](https://mobipalma.mobi/mobilitat/estacionament/ora/) | Información de zonas y cambios anunciados para 01/01/2027. Versionar temporalmente; solicitar datos vectoriales y calendario de aplicación. |
| E16 / P | **Valladolid**: [Open Data municipal](https://valladolid.es/es/temas/hacemos/open-data-datos-abiertos) | Descubrir zonas ORA y callejero; no hay capa de regulación validada en este inventario. |
| E17 / P | **Logroño**: [Datos abiertos](https://logrono.es/datos-abiertos) | Buscar estacionamiento regulado, reservas, movilidad y ordenanzas. |
| E18 / P | **Bilbao**: [Open Data Bilbao: transporte](https://www.bilbao.eus/opendata/es/catalogo/transporte) | Incluye fuentes de aparcamientos municipales; localizar OTA por tramos y separar garajes de calle. |
| E19 / A | **Málaga**: [Aparcamientos en rotación](https://datosabiertos.malaga.eu/dataset/aparcamientos-en-rotacion) · [Recurso](https://datosabiertos.malaga.eu/recursos/urbanismoEInfraestructura/equipamientos/da_aparcamientosRotacion-4326.geojson) | GeoJSON de equipamientos; no confundir con SARE en vía pública. Licencia: CC BY-SA 4.0. |
| E20 / A | **Málaga**: [Ocupación de aparcamientos públicos municipales](https://datosabiertos.malaga.eu/dataset/ocupacion-aparcamientos-publicos-municipales) · [Recurso](https://datosabiertos.malaga.eu/recursos/aparcamientos/ocupappublicosmun/ocupappublicosmun.csv) | CSV anunciado cada minuto. Útil para alternativas de parking, no permiso de estacionamiento en calle. Licencia: CC BY-SA (ver versión). |
| E21 / A | **Málaga**: [Plazas PMR](https://datosabiertos.malaga.eu/dataset/aparcamientos-movilidad-reducida) | Reservas específicas; comprobar vigencia y permiso de reutilización. No equivale a cobertura SARE. |
| E22 / D | **Vigo**: [Plazas de aparcamiento para personas con discapacidad](https://datos.gob.es/es/catalogo/l01360577-plazas-de-aparcamiento-para-personas-con-discapacidad1) · [Recurso](https://datos.vigo.org/data/trafico/plazas_minusvalido.json) | JSON, referencia noviembre de 2026. Cobertura parcial de reservas; verificar regla y tipo de geometría. Licencia: ODC BY. |
| E23 / A | **Santa Cruz de Tenerife**: [Aparcamientos](https://datos.gob.es/es/catalogo/l01380380-aparcamientos1) | CSV/JSON de entradas y aparcamientos públicos/privados, no inventario completo de calle. Licencia: CC BY (ver versión). |
| E24 / P | **Alcobendas**: [Reservas de estacionamiento](https://datos.alcobendas.org/dataset/reservas-de-estacionamiento) · [Anexo 1](https://datos.alcobendas.org/dataset/aparcamientos-en-alcobendas) | Referencia FEMP; validar endpoint, geometrías, horarios y licencia. |
| E25 / P | **Alcalá de Henares**: [Parkings](https://opendata.ayto-alcaladehenares.es/dataset/parkings) | Referencia FEMP, verificar acceso, tipo de parking y permiso. Buscar ORA por calle. |
| E26 / P | **Sevilla**: [Portal de tráfico](https://trafico.sevilla.org/) · [Anexo 1](https://datos.gob.es/es/solicitud-de-datos/aparcamientos-movilidad-reducida-en-sevilla) | Pista para datos de aparcamientos, no se ha confirmado exportación de regulación. Existe una solicitud de datos PMR en el catálogo nacional. |
| E27 / A | **España: varias ciudades**: [Mapa de parkings: agregador de fuentes](https://mapadeparkings.com/fuentes/) · [Anexo 1](https://mapadeparkings.com/datos/) | Pistas para identificar productores de disponibilidad en parkings de Sevilla, Jaén, Madrid, Vigo, Málaga y otras. No usar agregación sin verificar permiso de originales. |


## 11.4 Fuentes transversales nacionales

| ID / tipo | Fuente y enlaces | Utilidad, evidencia y límites |
|---|---|---|
| N01 / P | **España**: [Catálogo nacional de datos abiertos](https://datos.gob.es/es/catalogo) · [Anexo 1](https://datos.gob.es/es/apidata) · [Anexo 2](https://datos.gob.es/es/sparql) · [Anexo 3](https://datos.gob.es/es/iniciativas) · [Anexo 4](https://datos.gob.es/es/solicitud-de-datos) | DCAT, descubrimiento y federación de recursos por municipio. Buscar también por vocabulario local. |
| N02 / P | **España**: [FEMP: ejemplos de datasets locales](https://datosabiertosfemp.es/frontend/web/index.php?r=dataset%2Findex_ejemplos) | Modelos y ejemplos de aparcamiento, reservas y movilidad; comprobar cada organismo. |
| N03 / A | **España**: [DGT: National Access Point](https://nap.dgt.es/es/dataset) | Descubrimiento de datos de movilidad, incidencias, aparcamientos y acceso; DATEX II cuando exista. No sustituye señalización municipal. |
| N04 / A | **España**: [OpenStreetMap: street parking](https://wiki.openstreetmap.org/wiki/Street_parking) · [Anexo 1](https://wiki.openstreetmap.org/wiki/Key:parking:lane) · [Anexo 2](https://download.geofabrik.de/europe/spain.html) · [Anexo 3](https://www.openstreetmap.org/copyright) | Etiquetas parking:left/right/both y restricciones condicionales, cobertura comunitaria variable. Separar datos derivados ODbL y atribución. Licencia: ODbL (base OSM). |
| N05 / A | **España**: [IGN/CNIG: centro de descargas](https://centrodedescargas.cnig.es/) · [Anexo 1](https://www.cartociudad.es/) · [Anexo 2](https://www.idee.es/) | Referencia cartográfica nacional: límites, redes, ortofotos, cartografía; comprobar licencia y fechas por producto. |
| N06 / A | **España**: [INE](https://www.ine.es/) | Códigos municipales y población para priorizar y unificar municipios; descubrir series oficiales concretas. |
| N07 / V | **España**: [Reglamento General de Circulación](https://www.boe.es/buscar/act.php?id=BOE-A-2003-23514) · [Anexo 1](https://www.boe.es/eli/es/rd/2025/06/10/465) | Texto consolidado; competencia municipal sobre estacionamiento, señales y condiciones generales. Revisar cambios de catálogo de señales. |


## 11.5 Cobertura de prospección en todas las comunidades y ciudades autónomas

Los portales de esta sección son rutas de prospección; la existencia de una fuente de regulación descargable para las ciudades enumeradas sigue pendiente. En portales generales, navegar al catálogo de datos o utilizar N01.

| ID / tipo | Fuente y enlaces | Utilidad, evidencia y límites |
|---|---|---|
| R01 / P | **Andalucía**: [Portal territorial y ruta de descubrimiento](https://www.juntadeandalucia.es/datosabiertos/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Córdoba, Granada, Cádiz, Almería, Huelva, Jaén, Jerez, Marbella, Algeciras, Dos Hermanas, Roquetas de Mar. |
| R02 / P | **Aragón**: [Portal territorial y ruta de descubrimiento](https://opendata.aragon.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Huesca, Teruel. |
| R03 / P | **Asturias**: [Portal territorial y ruta de descubrimiento](https://www.asturias.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Oviedo, Avilés, Siero. |
| R04 / P | **Illes Balears**: [Portal territorial y ruta de descubrimiento](https://www.caib.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Eivissa, Maó, Ciutadella, Calvià, Manacor. |
| R05 / P | **Canarias**: [Portal territorial y ruta de descubrimiento](https://datos.canarias.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Las Palmas de Gran Canaria, La Laguna, Telde, Arona, Adeje, Arrecife, Puerto del Rosario. |
| R06 / P | **Cantabria**: [Portal territorial y ruta de descubrimiento](https://www.cantabria.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Torrelavega, Castro Urdiales. |
| R07 / P | **Castilla-La Mancha**: [Portal territorial y ruta de descubrimiento](https://datosabiertos.castillalamancha.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Toledo, Albacete, Ciudad Real, Cuenca, Guadalajara, Talavera de la Reina. |
| R08 / P | **Castilla y León**: [Portal territorial y ruta de descubrimiento](https://datosabiertos.jcyl.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Burgos, León, Salamanca, Ávila, Segovia, Soria, Palencia, Zamora, Ponferrada. |
| R09 / P | **Comunitat Valenciana**: [Portal territorial y ruta de descubrimiento](https://dadesobertes.gva.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Alicante, Castelló, Elche, Benidorm, Torrevieja, Gandia, Paterna, Torrent, Orihuela. |
| R10 / P | **Extremadura**: [Portal territorial y ruta de descubrimiento](https://www.juntaex.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Badajoz, Cáceres, Mérida, Plasencia. |
| R11 / P | **Galicia**: [Portal territorial y ruta de descubrimiento](https://abertos.xunta.gal/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: A Coruña, Santiago, Pontevedra, Ourense, Lugo, Ferrol. |
| R12 / P | **Comunidad de Madrid**: [Portal territorial y ruta de descubrimiento](https://datos.comunidad.madrid/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Getafe, Leganés, Alcorcón, Móstoles, Fuenlabrada, Pozuelo, Majadahonda, Rivas, Tres Cantos, Torrejón, San Sebastián de los Reyes. |
| R13 / P | **Región de Murcia**: [Portal territorial y ruta de descubrimiento](https://datosabiertos.regiondemurcia.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Cartagena, Lorca, Molina de Segura. |
| R14 / P | **Navarra**: [Portal territorial y ruta de descubrimiento](https://datosabiertos.navarra.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Tudela, Barañáin. |
| R15 / P | **País Vasco**: [Portal territorial y ruta de descubrimiento](https://opendata.euskadi.eus/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Barakaldo, Getxo, Irun, Eibar, Portugalete. |
| R16 / P | **La Rioja**: [Portal territorial y ruta de descubrimiento](https://www.larioja.org/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Calahorra, Arnedo, Haro. |
| R17 / P | **Cataluña**: [Portal territorial y ruta de descubrimiento](https://dadesobertes.seu-e.cat/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Lleida, Reus, Mataró, Manresa, Granollers, Vic, Figueres, Olot, Igualada, Vilafranca, Vilanova i la Geltrú, Rubí, Cerdanyola, Mollet, Gavà, Viladecans, Sitges, El Vendrell, Cambrils, Salou, Blanes, Lloret, Tortosa. |
| R18 / P | **Ceuta**: [Portal territorial y ruta de descubrimiento](https://www.ceuta.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Ceuta. |
| R19 / P | **Melilla**: [Portal territorial y ruta de descubrimiento](https://www.melilla.es/) | Referencias iniciales, no endpoints de aparcamiento auditados. Buscar portales y ordenanzas locales para: Melilla. |


## 11.6 Seguimiento del registro y control de actualización

El catálogo contiene 90 referencias y rutas de descubrimiento (no equivale a 90 municipios ni a 90 datasets operativos). El JSON es el inventario inicial versionable. Para cada registro, completar `publisher`, `dataset_id`, `distribution_id`, `terms_url`, `license_expression`, `format`, `crs`, `effective_at`, `retrieved_at`, `next_check_at`, `sha256`, `coverage`, `schema_version`, `adapter_version`, `owner` y `audit_status`. Los campos no comprobados se conservan nulos. No alterar automáticamente reglas activas cuando cambia un fichero: publicar una revisión verificable y ejecutar pruebas de regresión. Diferenciar fecha de actualización de catálogo, fecha del recurso y fecha de vigencia de las normas.

# 12. Decisiones pendientes y preguntas para iniciar el proyecto

Las siguientes decisiones permiten cerrar la fase 0 sin frenar la investigación. En cada caso se propone un valor de partida que puede modificarse.

| Pregunta | Valor inicial recomendado |
|---|---|
| ¿Será un producto propio de Just For Fun o una marca/empresa separada? ¿Quién será propietario de los datos derivados y del código? | Marca independiente con desarrollo inicial interno; definir titularidad antes de colaborar con terceros. |
| ¿El negocio principal será B2C, profesionales/flotas, o ambos? | B2C gratuito como canal de adopción y B2B desde la validación comercial; no depender solo de suscripciones de conductores. |
| ¿Qué presupuesto y dedicación máxima autorizamos para la fase de viabilidad? | Acotar fase 0 a un presupuesto específico y un responsable; no aprobar todavía la inversión total de construcción. |
| ¿Qué tamaño tiene el equipo y qué perfiles están realmente disponibles? | CTO/backend, GIS/datos, frontend móvil y QA de campo; asignar responsables aunque haya perfiles compartidos. |
| ¿Qué área de Barcelona auditaremos primero? | Eixample y una zona de Gràcia o Sants; seleccionar calles contrastantes y no presentar la ciudad completa como validada. |
| ¿Incluimos aparcamiento gratuito no regulado desde el primer día? | Solo tramos con evidencia positiva; priorizar AREA, reservas y DUM y clasificar el resto como no verificado. |
| ¿Preferimos una web instalable o una app nativa iOS/Android desde el lanzamiento? | PWA para validar; Expo cuando notificaciones, cámara y distribución requieran experiencia nativa. |
| ¿El escáner de señales será requisito del primer MVP o un complemento posterior? | Prototipo de escáner en fase 0; beta limitada tras validar motor y precisión. |
| ¿Qué tolerancia tenemos a un resultado indeterminado? | Favorecer prudencia sobre cobertura; objetivos de precisión y publicación por zona según los criterios del capítulo 4. |
| ¿Qué infraestructura y presupuesto de proveedores aceptamos? | Coolify y stack OSS; evaluar servicios externos de mapas, geocodificación, notificaciones y visión en función de SLA y costes. |
| ¿Qué relación queremos con administraciones y operadores? | Pedir datos reutilizables y colaboración, sin dependencia de acuerdos exclusivos en el MVP. |
| ¿Queremos monetizar desde el primer piloto? ¿Qué precios probamos? | Entrevistas y pruebas de intención de pago antes de suscripciones; no comprometer precios definitivos. |
| ¿Cuál es la prioridad tras Barcelona? | Cataluña si hay demanda y fuentes auditables; Madrid y otras ciudades con mejor cobertura si aceleran aprendizaje. |
| ¿Publicaremos API, datasets derivados o código como open source? | Stack abierto y contratos de API claros; decidir qué datos y código publicar tras revisar licencias y estrategia comercial. |
| ¿Quién asume soporte, revisión jurídica, incidencias y cambios urgentes? | Responsable de guardia de datos, procedimiento de bloqueo por zona, registro auditable y asesoría externa puntual. |

## 12.1 Entregables que desbloquean la siguiente decisión

1. Registro actualizado de fuentes con descargas reproducibles y licencia validada.
2. Informe de calidad y mapa experimental para dos barrios, con trazabilidad por tramo, lado y hora.
3. Informe de auditoría de campo y errores críticos; publicación solo si supera los criterios de aceptación.
4. Resultado de entrevistas, pruebas competitivas y test de intención de pago.
5. Decisión escrita de alcance, equipo, presupuesto y arquitectura definitiva, con un backlog aprobado para el MVP.

El proyecto debe comenzar con la auditoría de datos, no con la implementación de pantallas. El valor real está en transformar fuentes dispersas en decisiones contextualizadas, fiables y mantenibles. La capacidad de repetir ese proceso municipio a municipio determinará el alcance nacional del producto.
