# ParkAgent · Probar y publicar

## Qué cambia en cada entorno

| Entorno | Acceso | Actualización del código |
|---|---|---|
| Mac | [Trabajo](http://127.0.0.1:8767/) y [simulación](http://127.0.0.1:8765/) | Desarrollo y pruebas locales con la base de simulación. |
| Staging | [Buscador sin contraseña](https://park-stage.mikiguillamon.com/) y [panel interno por túnel SSH](entrega-web-03.md#acceder-al-staging) | Automática al superar las pruebas en `main`. |
| Producción | [park.mikiguillamon.com](https://park.mikiguillamon.com/) | Manual desde GitHub Actions. Coolify despliega el commit seleccionado de `staging` cuando avanza `production`. |

Los tres entornos tienen bases independientes. Solo se promociona el código. Los avisos, las decisiones de revisión, las credenciales y los ficheros privados del Mac permanecen en su entorno. El dominio de staging solo presenta el buscador público. La simulación y la revisión requieren el túnel y la contraseña interna.

## Probar un cambio

1. Ejecuta las pruebas en el Mac y sube el cambio a `main`. El [flujo de verificación](../.github/workflows/staging.yml) comprueba el contenido distribuible, las pruebas automáticas y el recorrido de navegador. Prueba la imagen Docker en ambos modos con volúmenes desechables independientes.
2. Espera al resultado correcto en [Actions](https://github.com/mikiguillamon/ParkAgent/actions/workflows/staging.yml) y al estado saludable de `parkagent-staging` en Coolify. El primer resultado indica que se ha enviado el código. El segundo confirma que el contenedor ha arrancado.
3. Abre el [túnel de staging](entrega-web-03.md#acceder-al-staging). En [versión](http://127.0.0.1:8787/version) copia el identificador de 40 caracteres. Si aparece `local`, consulta el commit del despliegue activo en Coolify.
4. Abre la [vista pública de prueba](https://park-stage.mikiguillamon.com/). Busca un destino, cambia la salida, compara calle y parking, calcula con la tarifa del cartel y comprueba las rutas de ida y vuelta. Repite con reparto y catalán. Para probar herramientas internas usa el [panel del túnel](http://127.0.0.1:8787/). Vuelve a comprobar la versión antes de publicar.

## Publicar la revisión probada

1. En [Publicar ParkAgent](https://github.com/mikiguillamon/ParkAgent/actions/workflows/production.yml) pulsa **Run workflow**, selecciona **main**, pega el identificador probado en **revision** y confirma. También puedes hacerlo por terminal con GitHub CLI desde este repositorio.

   ```sh
   gh workflow run production.yml --ref main -f revision=SHA_COMPLETO_PROBADO
   ```

2. El [flujo manual](../.github/workflows/production.yml) comprueba la revisión, el resultado de las pruebas en `main` y la coincidencia con la punta de `staging`. Si staging ha avanzado, prueba esa nueva versión. El avance de `production` conserva el historial. Evita subir directamente a las ramas de despliegue.
3. Comprueba en Coolify que `parkagent-production` está saludable con el mismo identificador. Abre [estado](https://park.mikiguillamon.com/healthz) y comprueba que devuelve `ok` por HTTPS. Prueba el buscador y verifica que no se ofrecen herramientas privadas. Dentro del contenedor puedes ejecutar `python -m services.delivery.check`.
4. Si necesitas revertir, prepara un cambio con `git revert` en `main` y repite el circuito. Verifica antes la compatibilidad con los datos activos. Una reversión del código conserva la base.

## Operación en Coolify

La aplicación usa el Dockerfile del repositorio con `PARKAGENT_MODE=production` y `PARKAGENT_ORIGIN=https://park.mikiguillamon.com`. El proxy de Coolify termina HTTPS y reenvía al puerto interno 8080. Producción utiliza un volumen propio en `/var/lib/parkagent`. Staging usa `PARKAGENT_ORIGIN=https://park-stage.mikiguillamon.com` y conserva el puerto de bucle local para el túnel SSH. Ambos comprueban `/healthz`.

Producción abre SQLite en modo de solo lectura para las consultas de la web. Permite buscar, comparar, calcular y navegar. La comunidad, las discrepancias internas, la revisión, las operaciones y el simulador quedan en el Mac y el staging. Sin fichas privadas, los importes sin tarifa aplicable quedan pendientes y se puede introducir el precio del cartel. No se garantiza plaza ni permiso.

La tarea de datos abiertos se programa a las **04:50 y 16:50 UTC** en producción y a las **04:20 y 16:20 UTC** en staging. El servidor recupera los turnos pendientes. Sigue el [ciclo de actualización](entrega-web-03.md#actualización-automática) con comprobaciones antes y después, copias locales al volumen y límite de 30 minutos. En producción usa exclusivamente `/app/Data/review/production.sqlite3`. Consulta el historial de la tarea en Coolify. Ambos entornos pueden mostrar cortes distintos. Si falla una importación, revisa el último corte activo y los registros antes de repetirla.
