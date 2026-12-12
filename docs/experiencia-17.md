# Elegir aparcamiento para toda la estancia

El mapa y la lista comparten destino, hora local de Barcelona, vehículo y radio. Se puede consultar la web sin cuenta ni GPS. La [referencia de interacción](https://www.spotangels.com/blog/find-free-parking-in-chattanooga/) fue el cambio conjunto de zona, llegada y duración sobre el mapa. ParkAgent conserva los colores municipales de las líneas y muestra el estado de cada opción con texto e iconos. Consulta la [matriz normativa](normativa.md) para el alcance de cada hipótesis.

## Prueba de un minuto en Ali Bei

En la raíz del proyecto ejecuta `.venv/bin/python -m tests.simulation --open-data` y abre [Ali Bei, 42 con datos abiertos](http://127.0.0.1:8773/?vista=publica&tramo=19#llegada=2026-12-14T22:00&salida=2026-12-15T08:00). La base de pruebas es temporal. Usa Visitante C, sin derecho de residente, con 500 m de radio. El enlace precarga las horas. Si usas el botón del reloj, elige el 14 de diciembre de 2026 a las 22:00 y el 15 a las 08:00. Pulsa **Recalcular estancia**.

| Salida | Qué explica la ficha del tramo 19 |
|---|---|
| 08:00 | Toda la estancia queda fuera del horario B02. La ficha muestra «Gratis hasta las 08:00» para la tasa AREA. El uso de esa acera sigue pendiente. |
| 08:01 | El minuto añadido coincide con la regulación. A las 08:00 toca confirmar el tique. Falta importe para ese minuto. La ficha permite probar la salida al abrir o ver las 21 azules que cubren la estancia. |
| 08:30 con llegada a las 19:30 | La primera media hora tiene una estimación de 1,85 €. Siguen 720 min fuera del horario y 30 min con una referencia por separado. Falta confirmar si se permite otra sesión. |

El botón **+1 min** cambia solo la salida, con un toque. **−1 min** vuelve al caso anterior. El botón del perfil permite cambiar de uso y distintivo sin perder el tramo. En **Por qué** se pueden consultar las afirmaciones, las fuentes y las fechas. Los horarios publicados, las reservas y las advertencias de acceso en coche tienen alcance propio. La capacidad del inventario y los precios no informan de cuántas plazas quedan.

## Buscar y comparar

- Desde el mapa escribe una dirección, elige una sugerencia y abre una fila. Con el foco en el buscador, las flechas y Entrar sirven para elegir y Escape cierra la sugerencia. Se puede llegar a la ficha con dos selecciones tras escribir, sin mover el mapa. En móvil la flecha del recuento amplía la lista. **Buscar en esta zona** conserva la selección previa, incluso si queda fuera del nuevo radio.
- **Ahora** prepara una hora desde el momento actual. **Esta noche** usa las 22:00 de hoy o la hora actual si es posterior. **Hasta mañana a las 8** conserva la llegada elegida y propone las 08:00 de su día siguiente. Son horas editables. Los botones junto a Llegada desplazan ambos extremos 15 min y los de Salida modifican solo la duración. Las horas civiles ambiguas o inexistentes producen un aviso.
- **Gratis según horario** destaca las verdes mixtas y azules sin cobro AREA durante toda la estancia e indica el día y la hora de reapertura. Compara la más cercana con otra que dé más margen. **Gratis verificado** exige además uso compatible, coste total cero y ausencia de acciones pendientes. **Fuera de horario** sigue siendo una búsqueda independiente. Un tique obligatorio a coste cero permanece condicionado.
- La capa **Libre según inventario** usa la etiqueta municipal de B07 por separado. [Ejemplo B07/111323](http://127.0.0.1:8773/?vista=publica&tramo=L-111323). La fecha de alta y los cruces con obras, reservas o líneas reguladas no acreditan el régimen de la acera. Estas observaciones quedan fuera de las recomendaciones económicas.
- **Más barato**, **Más cerca** y **Equilibrio** incluyen las opciones gratuitas por horario. Para totales y recorridos se aplican los [criterios de recorrido](entrega-web-06-12.md). La diferencia económica exige importes comparables, sin conflicto ni presupuesto. Cada propuesta de horario consulta de nuevo el motor antes de aplicar el cambio. La llegada 15 min después conserva la duración. Las salidas 15 min antes o 30 min después indican cuántos minutos durará la nueva estancia.
- El perfil separa el vehículo de reparto, el uso de turismo, la operación de carga o descarga y la autorización DUM. **En mi zona de residente** explora esa hipótesis en cada ficha. El selector no acredita matrícula ni coincidencia territorial.

## Sesiones, calendario y conexión

**He aparcado aquí** guarda localmente la ubicación, la estancia y el perfil hasta terminar la sesión. La ficha muestra las condiciones al llegar. El recordatorio utiliza la primera acción futura posterior a la llegada y anterior a la salida, incluido el aviso de comprobar un máximo. El fin de un cálculo nunca se convierte por sí solo en una orden de retirada. Si el máximo coincide con la salida hay un solo evento. Se puede cambiar el margen a 5, 10, 15 o 30 minutos y editar las horas guardadas.

La página vuelve a consultar la sesión al abrir, al recuperar la conexión o la visibilidad y cada minuto en primer plano. Una desconexión o pérdida de correspondencia suspende la acción calculada y conserva la salida prevista. Las notificaciones del navegador son voluntarias y dependen de que la pestaña siga abierta y el sistema no la suspenda. El calendario descargado contiene horas UTC y acciones, sin ubicación ni perfil. Hay que retirar los eventos antiguos y volver a importar el archivo tras un cambio.

La PWA conserva solo la interfaz. Las consultas necesitan conexión. La activación retira las versiones antiguas de esta aplicación y ofrece recargar si ya había una versión en uso.

## Verificación reproducible

Ejecuta `node --test tests/*.test.mjs`. Para el recorrido de navegador inicia también `.venv/bin/python -m tests.simulation` en otra terminal. Con Playwright CLI y un perfil aislado abre Chrome y ejecuta `playwright-cli run-code --filename=tests/decision.playwright.js` desde la raíz en una copia de pruebas, o apunta al archivo con ruta absoluta desde un directorio de capturas. El recorrido necesita los dos puertos locales y guarda PNG en el directorio de ejecución. La [verificación de CI](../.github/workflows/staging.yml) lo ejecuta con el resto de recorridos.

En 8772 se prueban dos [ejemplos ficticios](../tests/synthetic_stays.py) en la misma noche del 14 al 15 de diciembre. En [99999001](http://127.0.0.1:8772/?tramo=99999001) hay uso gratuito hasta las 08:00 y comienza una reserva de bus. En [99999002](http://127.0.0.1:8772/?tramo=99999002) hace falta tique aunque el importe sea cero. Los ejemplos no cuentan como cobertura.

En dos ejecuciones locales de Chrome, Playwright midió **43 y 53 ms** del clic en +1 min a la acción visible, **39 y 33 ms** del clic en el filtro estricto a la explicación del resultado vacío y **87 y 88 ms** de Entrar en la sugerencia a la primera fila actualizada. Son mediciones puntuales con la aplicación ya cargada. El rectángulo del mapa permaneció idéntico al añadir el minuto. Se probaron un resultado antiguo entregado después del nuevo, la suspensión y recuperación del aviso al perder y recuperar la conexión, la edición de la sesión, el teclado y el ancho disponible en 360, 390 y 1360 px. La batería previa cubre también 320 px. Las capturas locales quedan bajo `output/playwright/v17/`.

El contraste calculado del texto blanco sobre los marcadores de categoría alcanza al menos 4,63:1. Las comprobaciones de accesibilidad incluyen foco, controles etiquetados, mensajes de estado y navegación por teclado. No se midieron la experiencia con un lector de pantalla físico, el GPS real, el envío de notificaciones, la ocupación de la calle ni la precisión del permiso sobre el terreno.
