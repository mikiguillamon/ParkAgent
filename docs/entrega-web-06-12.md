# ParkAgent · Elegir una opción y volver al coche

12 de diciembre de 2026 · [Buscador](https://park.mikiguillamon.com/) · [Staging](https://park-stage.mikiguillamon.com/) · [Publicación y reversión](entrega-web-04.md)

## 06 · Comparar sin perder la estancia

El mapa actualiza los importes al cambiar de hora. Elige un tramo o abre el resumen de alternativas. Se destacan el menor coste de calle, el tramo más cercano entre los que tienen total, la combinación de coste y tiempo a pie y un parking con rotación e importe o referencia individual. Cuando coinciden varias opciones, se muestra una sola vez. Las referencias de parking, el presupuesto general de ciudad y los cálculos manuales quedan fuera de la ordenación, del ahorro y del filtro **Con total calculado**.

- **Precio** ordena los totales de menor a mayor. **Cercanía** usa la distancia en línea recta al tramo o al punto del recinto. Las opciones descartadas siguen separadas.
- **Equilibrio** usa el total en céntimos más 15 por cada minuto a pie, con desempate por precio y distancia. Los 15 céntimos son una preferencia de diseño, sin efecto en el importe. Cuando falta un recorrido, la opción queda detrás de las que tienen precio y recorrido. El ahorro compara exclusivamente dos totales de calle para la misma consulta.
- [El cálculo](../services/app/ui/choices.js) aproxima un camino por ejes del [callejero municipal](auditoria/callejero.json), a 75 m por minuto y con redondeo al minuto superior. Solo conecta extremos comunes. Se toma el punto representativo de la ficha y el destino, a un máximo de 45 m del eje. Si falta conexión, se omite el tiempo. Los pasos de peatones, las barreras, la accesibilidad y la salida real del recinto quedan por comprobar. El radio de búsqueda se mide en línea recta.
- **¿Y si me quedo 30 min más?** consulta la ampliación antes de aplicarla. Si falta el total, **Ver alternativas para toda la estancia** mantiene destino, vehículo y horas y busca en todas las categorías con total. Se puede ampliar el radio hasta 1 km, revisar parkings o quitar filtros.

## 07 · Horarios y posibles zonas gratuitas

[Fuentes, condiciones y mediciones](horarios.md). La ficha muestra el primer cambio horario o el límite del cálculo, con el detalle de las franjas. **Fuera de horario** incluye reservas. **Posible gratuidad** solo recoge indicios de verde de uso mixto para turismo. En ambos casos el permiso sigue pendiente de la señal. Un precio desconocido permanece sin total. Los 160 candidatos de Vall d’Hebron entran en la bandeja al incorporar un corte nuevo. El bloqueo en la franja en conflicto se aplica también con los datos anteriores.

## 08 y 10 · Señales y revisión por acera

[Guía del lector y el contraste de campo](senales.md). En el Mac, abre **Comprobar señal** en la ficha. Tesseract genera un borrador local de las franjas. Revisa día, acera, flecha, excepciones y horario antes de guardar. La imagen y el texto automático se descartan. Las observaciones estructuradas mantienen el historial por tramo, acera y día. Las rutas de captura y registro solo están disponibles en el Mac. Para pruebas utiliza la simulación. Sigue pendiente medir el acierto con fotos de señales reales y una evaluación independiente.

## 09 · Móvil y recordatorios

En móvil, toca el resumen horario para editarlo y la flecha de resultados para alternar mapa y lista. También puedes arrastrar el recuento. El menú del navegador permite instalar la web en dispositivos compatibles. La aplicación conserva en caché la interfaz de Barcelona. Las consultas y las mediciones necesitan conexión.

Solo **He aparcado aquí** guarda la sesión en ese navegador. **Mi aparcamiento** conserva el destino, la vuelta al vehículo y el margen elegido de 5, 10, 15 o 30 minutos. Se avisa de la primera transición conocida dentro de la estancia y de la salida prevista. El usuario puede activar expresamente las notificaciones del navegador. La pestaña debe seguir abierta y el sistema puede suspenderla. El permiso de notificaciones no se pide al buscar.

**Descargar aviso para el calendario** genera un archivo local con los eventos futuros y sus avisos, en UTC y sin dirección ni coordenadas. Importa el archivo en el calendario para usarlo con la web cerrada. La entrega del aviso depende del dispositivo. Si cambias la hora o terminas la sesión, elimina también los eventos importados. No hay sincronización con el calendario. GPS, instalación, apertura de navegadores nativos y entrega en teléfonos físicos requieren una prueba real.

## 11 y 12 · Ocupación y otros municipios

El [visor regional](https://park.mikiguillamon.com/municipios) permite buscar por nombre, filtrar, ordenar por GPS opcional y abrir la ruta. [Inventarios y límites](regional.md). Las ubicaciones de AMB, Girona y Vigo se mantienen separadas del cálculo de Barcelona.

- AMB aporta 8 estaciones de intercambio con 904 plazas de capacidad nominal. Hay que comprobar las condiciones de uso del transporte público.
- Girona aporta 378 registros, incluidos 30 de uso general catalogados como gratuitos.
- Vigo aporta 12 parkings. **Actualizar plazas** consulta lecturas de ocupación publicadas por el Concello. Se omiten las desconocidas, anómalas o caducadas. La lectura puede cambiar antes de llegar.
- En Barcelona la ficha enlaza la [consulta de SMOU](https://www.smou.cat/parquing). Se mantiene desconocida la ocupación. Los 478 recintos de la copia pública siguen sin total verificable. Las [referencias de presupuesto](entrega-web-05.md) son independientes del precio.

## Prueba de aceptación

En la copia de referencia con datos abiertos, usa Ali Bei, 42, turismo Visitante C y 500 m. El lunes 14/12/2026 de 10:00 a 12:00 hay 89 tramos con total de calle. Ali Bei, 42 da 7,50 € y Nàpols, 19 da 6,00 € a unos siete minutos a pie. Prueba hasta las 12:01 para ver las alternativas cuando se exceden los límites. De 19:30 a 20:30 el tramo 19 cambia de franja a las 20:00. De 22:00 a 08:00 del martes hay 108 indicios de posible gratuidad y 196 tramos fuera del horario publicado. Las cifras dependen del corte y de los avisos activos.

Ejecuta desde la raíz las comprobaciones siguientes. En una copia sin archivos históricos omite `--full` después de instalar la semilla. Los recorridos de Chrome en [Actions](../.github/workflows/staging.yml) usan dos bases temporales. Las cifras simuladas de Vigo y los importes ficticios de los operadores quedan fuera de las mediciones reales.

```sh
.venv/bin/python -m tests.verify --full
node --test tests/*.test.mjs
.venv/bin/ruff check services tests
.venv/bin/ruff format --check services tests
```

Para probar el sitio desplegado, abre el origen correspondiente en Playwright CLI y ejecuta `playwright-cli run-code --filename=tests/planning.playwright.js`. Es un recorrido de lectura. Compara los recuentos con los del corte de referencia y revisa las diferencias antes de promocionar el código.
