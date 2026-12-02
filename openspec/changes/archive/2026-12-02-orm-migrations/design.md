# Design

## Context

El esquema de la fase vive solo en `sql/schema_draft.sql` (11 tablas, `CHECK` con nombre, exclusión de citas) y en `sql/queries.sql` (las consultas como funciones SQL). Los enums y el catálogo del dominio (`src/tallerbot/domain/`) ya existen, y el dominio solo puede importar stdlib y Pydantic. No hay `db/`, `repositories/`, Alembic ni `docker-compose.yml` (llega en la sesión 4), y solo `pydantic` como dependencia. El taller está en León: su zona horaria sigue siendo `Europe/Madrid` (la misma de toda la península), y lo que cambia son los festivos. En la sesión 2 se usó un contenedor `tb-pg` (`postgres:16`) llamado desde WSL con `docker.exe`; ahora el usuario activa la integración de Docker Desktop en WSL, y hasta entonces los pasos que necesitan PostgreSQL no se pueden ejecutar. La motivación está en proposal.md y los requisitos en `specs/persistence/spec.md`, `specs/domain/spec.md` y `openspec/specs/database/spec.md`.

## Goals / Non-Goals

**Goals:**
- Que la base creada por la migración sea indistinguible, en tablas, columnas y restricciones, de la que crea `sql/schema_draft.sql`, y que eso lo compruebe un test y no solo una lectura.
- Que las consultas vivan en repositorios que no deciden cuándo se confirma una transacción.
- Que los tests y la semilla no puedan tocar una base que no deban.

**Non-Goals:**
- Servicios, rutas y motor de disponibilidad.
- `todays_appointments`: sigue solo como SQL de referencia, hasta que un servicio la necesite (por ejemplo, el aviso diario al mecánico). Pasarla a un repositorio exige decidir antes cómo se configura la zona del taller.
- Pruebas de concurrencia con dos conexiones reales: se aplazan a la sesión 6 (reserva atómica), donde la guía las pide.
- `relationship()` entre modelos: se añadirán cuando un servicio las necesite, siempre con carga explícita.
- Eliminar `sql/schema_draft.sql`: queda como referencia legible y como oráculo del test de equivalencia.

## Decisions

### 1. Estructura y configuración sin dependencias extra

- `src/tallerbot/db/`: `base.py` (la `Base` y los tipos), `models.py` (las 11 tablas), `session.py` (motor y fábrica de sesiones), `config.py` (lee las URL del entorno) y `errors.py` (los errores propios).
- `src/tallerbot/repositories/`: un módulo por agregado (`agenda.py`, `appointments.py`).
- `migrations/` (plantilla asíncrona de Alembic) y `alembic.ini`.
- `config.py` es un modelo Pydantic que lee `os.environ` (`TALLERBOT_DATABASE_URL`; `TALLERBOT_TEST_DATABASE_URL` solo en tests). Se descarta `pydantic-settings`: son dos cadenas y evita una dependencia más. Si la variable falta o la URL no es válida, lanza un error propio (`ConfigurationError`) que nombra la variable y nunca incluye el valor, y se construye sin encadenar la excepción original de Pydantic, que sí podría mostrar la URL. Para cargar `.env` en local se usa `uv run --env-file .env ...`, así el código nunca lo lee.
- Los errores propios (`ConfigurationError`, `InvalidIntervalError`, `NonexistentLocalTimeError`, `AmbiguousLocalTimeError`) heredan de `ValueError`, para que quien los trate genéricamente siga funcionando y quien quiera distinguirlos pueda hacerlo.
- El controlador es `postgresql+psycopg://`, que sirve para asíncrono y síncrono.

### 2. Modelos ORM equivalentes al SQL, no «inspirados» en él

- `Base.type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}`: así `Mapped[str]` genera `text` y `Mapped[datetime]` genera `timestamptz`, igual que el SQL. Sin el segundo, un `datetime` generaría `timestamp` sin zona y rompería la regla del proyecto.
- Claves `BigInteger` con `Identity(always=True)`; `booking_offers.id` es `Uuid` con `server_default=text("gen_random_uuid()")`; `slots` es `JSONB`; los periodos son `TSTZRANGE` (`Mapped[Range[datetime]]`).
- Cada `CHECK`, `UNIQUE`, clave foránea (`ondelete="RESTRICT"`) y la exclusión llevan el mismo nombre que en el SQL. No se usa una convención automática de nombres: los nombres explícitos se comparan uno a uno con el SQL.
- Las listas cerradas de los `CHECK` se construyen desde los enums de `domain/` (`db` depende de `domain`, nunca al revés). La migración, en cambio, lleva los valores literales: una migración es una foto fija y no debe cambiar si un enum cambia después.
- `expire_on_commit=False` en la fábrica de sesiones, porque en asíncrono leer atributos tras un `commit()` expirados provoca errores.
- Alternativa descartada: columnas `Enum` de SQLAlchemy, porque el esquema usa `CHECK ... IN`, no tipos `ENUM` de PostgreSQL.

### 3. Migración revisada y comparada con el SQL de referencia

Se genera con `--autogenerate`, se corrige a mano y es una sola migración inicial:
- Primera sentencia de `upgrade()`: `CREATE EXTENSION IF NOT EXISTS btree_gist`.
- Las tablas se crean en orden de dependencias y `downgrade()` las borra en el inverso. `downgrade()` no borra la extensión (`IF NOT EXISTS` la deja inocua y quitarla podría afectar a otros usos) y Alembic conserva su tabla `alembic_version`: «base vacía» significa sin tablas de la aplicación.
- La revisión humana (el usuario compara con `schema_draft.sql`) se complementa con un test de equivalencia: crea una base temporal con nombre único, carga ahí `sql/schema_draft.sql`, migra otra base y compara tablas, columnas (nombre, tipo, nulabilidad, valor por defecto) y restricciones (nombre y `pg_get_constraintdef`). La base temporal se borra siempre, aunque el test falle. El usuario de los tests tiene permiso para crear y borrar bases (`CREATEDB`).
- Revisión del usuario: la exclusión con su `WHERE`, los `CHECK` de periodos, `type_annotation_map` y la lista de diferencias entre migración y SQL. El resto lo comprueba el test de equivalencia.

### 4. Modelos de dominio nuevos para los resultados

Se añaden a `domain/` dos modelos Pydantic inmutables (`frozen=True`, fechas `AwareDatetime`, fin posterior al inicio): el periodo ocupado (tipo `appointment` o `block`, inicio y fin) y la cita próxima (identificador, inicio, fin y nombre del servicio). Cumplen la regla del dominio (solo stdlib y Pydantic) y la vigila el test de importaciones existente. Se descarta reutilizar `TimeSlot`, que representa una oferta con duración, no un periodo con fin; y se descartan las filas ORM, que invitan a `MissingGreenlet` y atan los servicios a SQLAlchemy.

### 5. Repositorios: consultas sin transacción propia

- Reciben un `AsyncSession` y nunca llaman a `commit()`: el servicio o el punto de entrada decide cuándo confirmar, así varias operaciones forman una sola transacción.
- `AgendaRepository.busy_periods(mechanic_id, start, end)` une las citas confirmadas y los bloqueos que cumplen `period && [start, end)` (`overlaps` con un `Range` `[)`), con `UNION ALL`, ordenados por inicio, y devuelve el periodo completo y sin recortar como periodos ocupados con su tipo. Si `start >= end`, lanza `InvalidIntervalError` antes de consultar.
- `AppointmentRepository.upcoming_for_customer(customer_id, now)`: citas confirmadas con `lower(period) >= now`, unidas a `service_types`, ordenadas por inicio, como citas próximas.
- Un id de mecánico o de cliente que no existe devuelve una lista vacía, igual que uno sin resultados: comprobar que existe es cosa del servicio, y evita una consulta más por llamada.
- Una hora sin zona se interpreta como hora del taller con `ZoneInfo("Europe/Madrid")`. Se rechaza con `NonexistentLocalTimeError` si no existe (el reloj salta, y el viaje de ida y vuelta por UTC cambia la hora) y con `AmbiguousLocalTimeError` si es ambigua (los dos valores de `fold` dan desfases distintos). Una hora con zona se usa tal cual.
- Se implementan con `select()`, no con `text()`: es más fácil de componer y los parámetros van siempre enlazados. Las reglas y los casos de borde son los de `database`; los tests de los repositorios reutilizan sus escenarios.

### 6. Semilla: determinista, repetible, de León y solo local

`data/synthetic/seed.py` expone `seed(session, reference_date)` (para los tests) y un `main()` con `--reference-date` opcional (por defecto, hoy en Europe/Madrid). Se divide en piezas pequeñas: datos base, calendario de cierres, citas y bloqueos, y ejecución con seguridad.

- **Determinismo.** `random.Random(<semilla fija>)` para todas las elecciones. Con la misma fecha de referencia los datos son iguales en todas las columnas salvo `id` y `created_at`. Los nombres salen de una lista fija en el código, que el usuario revisa.
- **Formatos.** Las matrículas tienen el formato real español (cuatro dígitos y tres consonantes) para pasar la validación del dominio, y las genera la semilla. Los teléfonos tienen un formato que no es un número real (`000 000 0NN`) y los chats no son numéricos (`seed-chat-001`); los de Telegram sí lo son, así que no pueden coincidir.
- **Ventana.** Los 14 días naturales siguientes al día de referencia; solo laborables y dentro del horario; nunca en horas pasadas (la ventana empieza mañana).
- **Citas en huecos libres.** La semilla consulta los periodos ocupados (reutiliza `busy_periods`, que incluye citas reales y bloqueos) y reparte sus citas sobre una cuadrícula de 30 minutos solo en huecos libres. Si la agenda no tiene sitio para todas, crea las que caben; el rango de 25 a 35 se exige sobre una base sin citas reales. La duración de cada servicio sale del catálogo (`other` recibe 60 minutos elegidos por la semilla, porque el catálogo no le da duración).
- **Cierres.** Los festivos se calculan para cualquier año con la librería `holidays` (España, subdivisión `CL` de Castilla y León), más los dos festivos locales de León añadidos a mano: 24 de junio (San Juan) y 5 de octubre (San Froilán). Se registran los de cada año que toca la ventana (si cruza de diciembre a enero, los dos). Se descarta una lista fija de fechas, que no se ejercitaría en otros años. La librería mueve al lunes los festivos autonómicos que caen en domingo, y sus datos están contrastados con fuentes oficiales solo hasta 2026. Los tests comprueban fechas que no dependen del decreto de cada año (1 de enero, 23 de abril y 25 de diciembre, en años en que no caen en domingo), un domingo y los dos locales.
- **Repetible.** Filas con clave natural (servicios, cierres, mecánico, clientes, vehículos): `INSERT ... ON CONFLICT DO NOTHING`. `working_hours` se borra y se reinserta para el mecánico: la spec declara que esto elimina las ediciones manuales. Citas y bloqueos de la semilla llevan la marca `seed:` (clave de idempotencia y motivo): cada ejecución borra los suyos y los regenera, y nunca toca filas sin esa marca. Así ejecutarla otro día no choca con la exclusión.
- **Cambio de hora.** Cuatro filas de fecha fija, que no dependen de la fecha de referencia, con zona explícita (`ZoneInfo("Europe/Madrid")`): un bloqueo de 01:30 a 03:30 y una cita de 03:30 a 04:30 el 28 de marzo de 2027 (el bloqueo dura una hora real) y las mismas el 31 de octubre de 2027 (el bloqueo dura tres horas reales, porque se repite 02:00-03:00). Caen de madrugada y fuera del horario, justo el caso difícil, y la cita empieza donde termina el bloqueo. Sirven a la sesión 5 para probar el cálculo de huecos. No cuentan entre las ~30 citas de la ventana.
- **Seguridad.** La semilla borra y escribe, así que solo se ejecuta contra servidores `localhost`, `127.0.0.1` o `::1`; en otro caso termina con un error que no muestra la URL. Límite aceptado: el proxy de Cloud SQL se expone en `127.0.0.1` y la comprobación lo vería como local. Se acepta mientras no se use el proxy y se revisará al llegar al despliegue.
- La semilla no hace `commit()`: lo hace `main()`; así un test la ejecuta dentro de su transacción. Como `data/` no está en `src/`, los tests la importan con `pythonpath = ["."]`.

### 7. Tests de integración

- **Bases de pruebas.** `tallerbot_test` para los tests normales y `tallerbot_test_migrations` para los de migración, que deshacen todo y no deben contaminar a los demás. La equivalencia usa una base temporal `tallerbot_test_ref_<id>`. Antes de ejecutar nada, la fixture comprueba que el servidor es local y que el nombre cumple `tallerbot_test` seguido, como mucho, de un sufijo (`^tallerbot_test(_[a-z0-9]+)*$`): los tests ejecutan `downgrade base` y no deben poder correr contra `tallerbot`. Las bases de migraciones y temporales las puede crear el propio test.
- **Fixture de sesión.** Una fixture síncrona (una vez) ejecuta `alembic downgrade base` y `upgrade head` sobre `tallerbot_test` en un subproceso, así la migración queda probada en cada ejecución. La fixture `session` es asíncrona y por test: abre una conexión, inicia una transacción, crea un `AsyncSession(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)` y hace `rollback` al final. Los `commit()` del código probado solo cierran un savepoint.
- **Aislamiento.** No tiene test propio: la fixture `workshop` confirma sus datos y, si quedaran, el test siguiente fallaría por un chat repetido.
- **Motor.** Se crea por test con `NullPool`: evita compartir un bucle de eventos entre tests.
- **Sin PostgreSQL.** El error de conexión de la fixture hace fallar los tests; no hay ningún `skip`. Se comprueba una vez a mano con una URL inalcanzable.
- **Asíncronos.** Se necesita `pytest-asyncio` con `asyncio_mode = "auto"`. Alternativa descartada: ejecutar cada test con `asyncio.run()` a mano, que repite código y esconde los errores del bucle.
- Los tests de dominio siguen en `tests/domain/` y se ejecutan sin base de datos.

### 8. Rol de solo lectura y MCP

- `infra/initdb/02-readonly-role.sql` crea `tallerbot_ro` con `LOGIN`, `CONNECT` sobre `tallerbot`, `USAGE` sobre `public`, `SELECT` sobre las tablas existentes y privilegios por defecto para las futuras, definidos con `ALTER DEFAULT PRIVILEGES` para el usuario que ejecuta el script, que debe ser el mismo que ejecuta las migraciones, de modo que `tallerbot_ro` siga leyendo tras deshacer y volver a aplicar las migraciones. La contraseña llega como variable de `psql` (`-v ro_password=...`) y no está en el fichero. Es una desviación consciente del plan (anexo A.6), que la escribía en el SQL: `CLAUDE.md` prohíbe secretos en código versionado. Como los scripts de `initdb` no reciben variables, esta vez se ejecuta a mano; la sesión 4 podrá automatizarlo.
- `infra/initdb/01-databases.sql` crea `tallerbot_test`. Misma limitación: solo se ejecuta al crear el volumen; en el contenedor existente se lanza a mano.
- **Test del rol.** Los roles son del servidor, no de la base, así que el test no toca `tallerbot_ro`. El script recibe como variables el nombre del rol, el de la base y la contraseña, y el test ejecuta **ese mismo fichero** con un rol propio (`tallerbot_ro_test`) sobre la base de migraciones, sustituyendo las variables desde Python para no depender de `psql`. Así se prueba el script real y no una copia. Comprueba lectura, escritura rechazada (`42501`) y lectura tras `downgrade` y `upgrade`, y borra el rol al terminar.
- **MCP.** `.mcp.json` arranca MCP Toolbox de Google (elegido por el usuario por ser el único candidato con versiones recientes), con la versión fijada porque sus herramientas predefinidas pueden cambiar. El servidor, la base y el usuario `tallerbot_ro` no son secretos y van en el fichero; la contraseña se carga de `.env.mcp`, que git ignora. Es un fichero aparte de `.env` para que el proceso del MCP no reciba las URL con el usuario administrador. La garantía de «solo lectura» es el rol, no el servidor ni el prompt. Solo se configura contra la base local con datos sintéticos. Evidencia: la anotación en `tasks.md` de la prueba manual (qué consulta funcionó y qué error de permisos dio el borrado). No hay test sobre el fichero: es corto y cambia rara vez.

### 9. CI

`.github/workflows/ci.yml` añade un servicio `postgres:16` con su comprobación de salud y la base `tallerbot_test` (las demás las crean los propios tests), y exporta `TALLERBOT_TEST_DATABASE_URL` al paso de `pytest`. Los usuarios y la contraseña del servicio son valores efímeros del propio flujo, sin relación con ningún secreto real.

### 10. Documentación

Nueva guía `docs/guias/desarrollo.md`, enlazada desde `docs/README.md`: levantar PostgreSQL, crear las bases, migrar, sembrar, ejecutar tests de integración, el rol de solo lectura y el MCP. Es la propietaria del detalle; `CLAUDE.md` conserva solo los comandos de uso diario y enlaza a ella. `.env.example` lista los nombres de las variables, sin valores.

### 11. Pocos tests, cada uno con un motivo

Ocho ficheros nuevos. Un test se queda si protege de un fallo probable y dañino: solapes, migración, repositorios, semilla (borra datos), protección de la base de pruebas, rol de solo lectura, configuración sin secretos y modelos de dominio. No hay tests por modelo ORM: un test de equivalencia compara con el SQL de referencia una base creada desde los modelos, aparte del que compara la migración. «Sin PostgreSQL» y `.mcp.json` se comprueban a mano una vez: vigilan herramientas de desarrollo. Recorte decidido con el usuario tras `/clarificar`; sustituye lo acordado en los puntos 25, 26 y 31.

## Risks / Trade-offs

- [La semilla borra y regenera sus citas y bloqueos] → Solo afecta a filas con la marca `seed:`, reservada para datos sintéticos; las reservas reales usarán otras claves. Reinicia también el horario del mecánico, y la spec lo declara.
- [`downgrade base` de los tests es destructivo] → La comprobación del servidor local y del nombre de la base se hace antes de ejecutar nada, y los tests de migración tienen su propia base.
- [El proxy de Cloud SQL aparece como local] → Riesgo aceptado para esta fase; se revisa al desplegar.
- [Los festivos locales de León pueden cambiar cada año y la librería no los incluye] → Se añaden a mano como fechas fijas; si el ayuntamiento los cambia, la semilla seguirá usando esas dos fechas. Aceptable para datos de desarrollo.
- [La librería `holidays` puede cambiar sus datos entre versiones] → Los tests solo comprueban fechas estables.
- [El test de equivalencia compara el catálogo de PostgreSQL y puede dar falsos positivos por diferencias de forma] → Se compara `pg_get_constraintdef`, que normaliza la expresión; si una diferencia es solo de forma, se documenta y se ajusta la comparación, no se relaja el test a ciegas.
- [`sql/checks.sql` no está en el CI] → La equivalencia demuestra que la base migrada es igual al SQL de referencia, y `checks.sql`, que ese SQL se comporta bien. Hasta la sesión 4 se ejecuta a mano si cambia `schema_draft.sql`.
- [En local, las bases de pruebas y el rol de solo lectura requieren un paso manual la primera vez] → Quedan escritos en `docs/guias/desarrollo.md`.
- [Sin Docker activo en WSL, parte del trabajo no se puede ejecutar] → El usuario activa la integración antes de aplicar las tareas que lo necesitan.

## Migration Plan

No hay base desplegada. Orden local: levantar PostgreSQL, crear las bases de pruebas y el rol, `alembic upgrade head`, semilla. Vuelta atrás: `alembic downgrade base`.
