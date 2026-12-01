# CERMED Verano

Instancia de rehabilitación en `verano.cermed.com.ar`, con el mismo código que
CERMED y datos independientes. El alcance acordado está en
[ADR 0001](adr/0001-cermed-verano-independiente.md).

## Qué incluye

- Pacientes de rehabilitación, activos e inactivos, sus fichas, situaciones,
  diagnósticos, altas y tratamientos asignados.
- Profesionales del área, prestaciones, agendas y disponibilidades.
- Funciones existentes de listados, filtros, exports, PDF, asistencia manual y
  CheckInRehab. Se pueden crear informes nuevos con archivos y enlaces propios.
- Usuarios de los grupos `Rehabilitacion`, `Profesional` e `IngresoRehab`, más
  administradores (`is_staff` o `is_superuser`), con contraseñas, grupos y permisos.
- Catálogos auxiliares necesarios para trabajar y cargar pacientes nuevos.

La copia inicial **no incluye informes, adjuntos, enlaces, asistencias reales ni
teóricas, turnos de Fisiatría ni operaciones administrativas o financieras**.
Las pertenencias a otras áreas de pacientes compartidos tampoco se copian.
Los usuarios ajenos al equipo que sean autores de registros copiados se conservan
solo para mantener la autoría: quedan inactivos, sin contraseña utilizable,
sin grupos ni permisos. La exportación no modifica el origen.

No hay sincronización ni cierre automático de temporada. Las fechas y estados
de las agendas y disponibilidades se conservan: revisar las fechas de fin antes
de comenzar la actividad de Verano.

## Aislamiento

`CERMED_INSTANCE=verano` exige la base `cermed_verano`. El usuario MySQL
`cermed_verano` tiene privilegios exclusivamente sobre esa base. Finanzas,
Administración general, Fisiatría, sus turnos y el CheckIn administrativo se
bloquean por URL incluso para superusuarios. Las rutas auxiliares de
administración permitidas se limitan al área 2. Por pedido posterior del usuario,
Django Admin está disponible en `/admin/` para cuentas activas con `is_staff`,
respetando sus permisos. Permite gestionar usuarios, grupos y los modelos de
Verano; oculta y bloquea por URL los modelos financieros, administrativos fuera
de alcance y los turnos de Fisiatría. La creación de áreas también queda bloqueada.
El admin de CERMED principal conserva sus modelos habituales.

El servicio `web_verano` no publica puertos al host. Comparte MySQL y Nginx con
CERMED, pero tiene clave Django y cookies propias. El volumen `verano_data`
contiene `staticfiles/`, `media/` y `backup_data/` bajo `/app/gym/var/verano`.
Nginx solo expone los dos primeros directorios. `collectstatic --clear` de una
instancia no borra los archivos de la otra. Las tareas de respaldo y asistencia
teórica se ejecutan en el contenedor de Verano con su configuración explícita.

## Preparación en el servidor

Mantener el despliegue por git/Compose y las condiciones de `UPGRADE-2026.md`.
No ejecutar estos pasos hasta tener el MySQL 8.4 existente validado y un respaldo
recuperable de CERMED. Los comandos siguientes se ejecutan desde el checkout
del servidor y requieren acceso a Docker. No se incluyen credenciales aquí.

1. Incorporar el código en el servidor mediante el flujo de git existente.
2. Agregar a **`.env.prod` del servidor**:

   ```dotenv
   CERMED_INSTANCE=principal
   CERMED_VERANO_ENABLED=false
   VERANO_MYSQL_PASSWORD=<contraseña exclusiva generada>
   VERANO_DJANGO_SECRET_KEY=<clave Django distinta de la principal>
   ```

   Mantener la configuración principal de `MYSQL_*`, TLS y el volumen MySQL
   existente. El overlay reemplaza las credenciales para `web_verano`.
   No crear ni versionar un `.env` de Verano. Proteger `.env.prod` en el servidor.

3. Construir el código y crear la base y usuario una única vez:

   ```sh
   docker compose --env-file .env.prod -f docker-compose-prod.yaml build web
   docker compose --env-file .env.prod -f docker-compose-prod.yaml run --rm --no-deps web python gym/manage.py create_verano_database
   ```

   Este comando usa la cuenta root configurada, con verificación TLS. Rechaza
   una base o un usuario preexistentes y no modifica sus contraseñas. Si el
   servidor restringe root a conexiones locales, el administrador debe crear
   localmente la misma base y usuario con `REQUIRE SSL` y privilegios solo sobre
   `cermed_verano.*`. MySQL no revierte DDL: ante un fallo parcial, revisar los
   objetos creados antes de reintentar; no eliminar bases existentes a ciegas.

## Copia inicial, antes de publicar

Usar el overlay explícitamente durante la preparación, sin arrancar Nginx de
Verano. Las migraciones crean las tablas del monolito para mantener sus
dependencias; los módulos excluidos permanecen vacíos e inaccesibles.

```sh
docker compose --env-file .env.prod -f docker-compose-prod.yaml -f docker-compose-verano.yaml build web_verano
docker compose --env-file .env.prod -f docker-compose-prod.yaml -f docker-compose-verano.yaml run --rm --no-deps web_verano python gym/manage.py migrate --noinput
docker compose --env-file .env.prod -f docker-compose-prod.yaml run --rm --no-deps web python gym/manage.py verano_data export /app/backup_data/verano-inicial.json
docker compose --env-file .env.prod -f docker-compose-prod.yaml -f docker-compose-verano.yaml run --rm --no-deps web_verano python gym/manage.py verano_data import /app/backup_data/verano-inicial.json
```

La exportación usa una transacción de lectura consistente en MySQL, crea un
archivo privado (`0600`) y rechaza sobrescribirlo. La importación solo acepta
Verano vacío, permite únicamente el catálogo inicial de situaciones creado por
las migraciones y valida las relaciones antes de confirmar la transacción.
No mezcla ni reemplaza datos de una instancia ya utilizada. Un bloqueo MySQL
impide dos importaciones simultáneas.

Guardar la copia en almacenamiento privado según la política de respaldos;
contiene datos personales y hashes de contraseñas. No agregarla a git ni a media.

## DNS, certificado y activación

1. Crear el registro DNS de `verano.cermed.com.ar` hacia el servidor actual.
   Si se configura AAAA, debe apuntar a una IPv6 operativa del mismo servidor.
2. Con Nginx principal operativo, emitir el certificado usando su webroot
   existente. El servidor HTTP actual atiende el challenge también como host
   por defecto. Reemplazar el correo por el de administración:

   ```sh
   docker compose --env-file .env.prod -f docker-compose-prod.yaml exec nginx certbot certonly --webroot -w /var/www/certbot -d verano.cermed.com.ar --cert-name verano.cermed.com.ar --non-interactive --agree-tos --email CORREO_ADMINISTRACION
   ```

3. Cambiar `CERMED_VERANO_ENABLED=true` en `.env.prod` y ejecutar:

   ```sh
   make prod-config
   make prod-deploy
   make prod-status
   sh scripts/compose-prod.sh exec -T web_verano python gym/manage.py check --deploy
   sh scripts/compose-prod.sh exec -T nginx nginx -t
   curl -fsS https://verano.cermed.com.ar/usuarios/login/ > /dev/null
   ```

Los targets `prod-*` detectan el indicador mediante Compose, incorporan el
overlay y mantienen ambos servicios en el despliegue de GitHub Actions. El
indicador debe permanecer activo para que futuros despliegues incluyan Verano.
La renovación existente de Certbot renueva también este certificado.

Para reconstruir únicamente Verano con el código del checkout:

```sh
sh scripts/compose-prod.sh up --build -d --no-deps web_verano
```

El checkout es compartido y está montado en ambos contenedores. Una modificación
del código en disco queda visible para ambos: esta configuración no ofrece
versiones independientes ni aislamiento del código durante una actualización.
Planificar los reinicios y las migraciones de ambos servicios para el mismo
commit. No actualizar código en el checkout sin completar su despliegue.

## Verificación de aceptación

- Probar credenciales y permisos de rehabilitación, profesional e ingreso.
- Verificar todos los pacientes, incluidos inactivos, profesionales, diagnósticos,
  asignaciones, agendas y disponibilidades contra los conteos de la copia.
- Comprobar listados, exports, PDF de fichas y agendas, edición y reactivación.
- Confirmar informes y asistencias vacíos inicialmente; crear un informe con
  adjunto y registrar una asistencia en Verano. Verificar que CERMED no cambió.
- Probar URLs directas excluidas con un superusuario: deben responder 404.
- Confirmar nombre y colores en ingreso, navegación y CheckIn.
- Verificar respaldo independiente y ensayar restauración en otra base privada:

  ```sh
  sh scripts/compose-prod.sh exec -T web_verano python gym/manage.py dbbackup
  sh scripts/compose-prod.sh exec -T web_verano python gym/manage.py crontab show
  ```

## Desactivación sin borrar datos

Detener `web_verano`, cambiar `CERMED_VERANO_ENABLED=false` y recrear Nginx con
`make prod-deploy`. La base, el usuario y el volumen se conservan. No usar
`down -v` ni borrar la base para desactivar el acceso. Mantener el dominio
apuntando al servidor mientras deba renovarse su certificado.

## Validación local

Para usar Verano localmente junto al CERMED de desarrollo, conservar la
configuración MySQL/TLS habitual de `.env` y agregar `VERANO_MYSQL_PASSWORD` y
`VERANO_DJANGO_SECRET_KEY` con valores locales propios. Mantener
`CERMED_INSTANCE=principal` en `.env`: el overlay configura Verano por servicio.
No activar `CERMED_VERANO_ENABLED`, que pertenece al despliegue de producción.

Con la base local principal ya cargada:

```sh
make up-d
make verano-init
make verano-up
```

`verano-init` se ejecuta una sola vez: construye la imagen, crea la base y el
usuario, migra, exporta la selección desde la base **local** de CERMED y la
importa en Verano. Requiere que el servicio `db` ya esté operativo y que la base
principal local tenga sus datos y el área de rehabilitación. Rechaza repetir la
creación o sobrescribir la copia `backup_data/verano-local-inicial.json`.

Abrir **http://localhost:8001** e ingresar con los usuarios copiados. CERMED
continúa en http://localhost:8000. Para arranques posteriores basta con
`make verano-up`. Logs: `make verano-logs`; detener solo Verano:
`make verano-stop`. La configuración local usa HTTP y autorrecarga de Django;
no necesita el subdominio ni certificados web. MySQL conserva su TLS existente.
Los archivos de Verano local están en el volumen `verano_dev_data`.

El admin de Django está en **http://localhost:8001/admin/**, con acceso también
desde el enlace Administración para usuarios staff. Usar un administrador
copiado de CERMED. Si se necesita crear un superusuario exclusivamente en Verano:

```sh
docker compose -f docker-compose.yaml -f docker-compose-verano-dev.yaml exec web_verano python gym/manage.py createsuperuser
```

Si la importación final falla después de generar la copia, corregir la causa y
reanudar con `make verano-import`, seguido de `make verano-up`. No repetir
`verano-init`: la base y el archivo ya existen. El importador conserva las
referencias a permisos históricos y personalizados creando los metadatos que
falten en destino; no recrea modelos eliminados ni abre módulos excluidos.
Los permisos ausentes usan su código como nombre visible porque la copia v1
solo contiene sus claves. Esta preparación se revierte junto con el resto de
la importación si hay un error. El reintento sigue rechazando destinos con datos.

No se ejecutan tareas cron en el servidor de desarrollo de Verano. Para probar
la generación de asistencia teórica explícitamente:

```sh
docker compose -f docker-compose.yaml -f docker-compose-verano-dev.yaml exec web_verano python gym/manage.py daily_agenda_teorica
```

En el entorno MySQL del proyecto:

```sh
python gym/manage.py check
python gym/manage.py test rehabilitacion.test_verano --noinput
python gym/manage.py test administracion rehabilitacion finanzas entrada usuarios home --noinput
python gym/manage.py makemigrations --check --dry-run
```

Los tests nuevos comprueban la copia selectiva, permisos, rechazo de reimportación,
rollback de relaciones inválidas, restricciones por URL, exports y tema principal.
La configuración SQLite existente (`gym.test_settings`) omite las migraciones:
las pruebas históricas que necesitan catálogos sembrados por migraciones requieren
esa preparación adicional. SQLite no valida la provisión, TLS ni los bloqueos de
MySQL; completar esos controles en MySQL antes de activar producción.

Validación realizada el 30/11/2026: 79 pruebas aprobadas con Python 3.12,
Django 5.2.18 y las dependencias fijadas en `requirements-prod.txt`, usando
SQLite. Para la suite completa se agregó en el runner temporal la situación
inicial de la migración 0036 y el hasher PBKDF2 que necesitan las pruebas de
contraseñas históricas; no se modificó la configuración de pruebas del proyecto.
Checks de Django aprobados en ambas instancias, sin cambios pendientes entre
modelos y migraciones; `collectstatic --dry-run` verificó los destinos separados.
La composición de servicios se validó con valores de ejemplo, ya que `.env.prod`
solo debe existir en el servidor. La comprobación de despliegue conserva los
avisos de política HSTS cuando subdominios y preload están desactivados.
No se pudo ejecutar Docker/MySQL por falta de acceso al socket del daemon;
provisión, migraciones reales, bloqueo de importación MySQL, Nginx, TLS y
aceptación en el servidor siguen pendientes. No se modificó producción.
