# Solucion.ar — Backend

> Plataforma marketplace de servicios end-to-end | Trabajo Final de Ingeniería (TFI)

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.119-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![SQLModel](https://img.shields.io/badge/SQLModel-latest-009688?style=for-the-badge)
![Alembic](https://img.shields.io/badge/Alembic-migrations-red?style=for-the-badge)
![JWT](https://img.shields.io/badge/JWT-OAuth2-black?style=for-the-badge&logo=jsonwebtokens)

---

## Descripción

**Solucion.ar** es una plataforma marketplace que conecta clientes con proveedores de servicios. Este repositorio contiene el backend completo desarrollado con **FastAPI** como proyecto final de la carrera de Ingeniería en Sistemas de Información (UAI, 2025).

El sistema cubre el ciclo completo: registro y autenticación de usuarios y proveedores, publicación de servicios (con categorías, imágenes y horarios), gestión de reservas, sistema de reseñas, flujo de pagos con simulación de webhooks y un modelo de seguridad basado en grupos y acciones con administración de usuarios.

---

## Arquitectura

El backend está organizado con una **arquitectura modular por dominio**, separando responsabilidades en routers, esquemas Pydantic y capa de base de datos:

```
Solucionar-BackEnd/
│
├── main.py               # Entry point, configuración de la app, CORS y registro de routers
├── database.py           # Conexión a PostgreSQL con SQLModel/SQLAlchemy (lee DATABASE_URL de .env)
│
├── core/                 # Lógica central y utilidades
│   ├── config.py         # Settings: JWT y CORS desde variables de entorno
│   ├── jwt.py            # Emisión y validación de JWT
│   ├── security.py       # Hashing de contraseñas (passlib + bcrypt)
│   ├── permissions.py    # Autorización por grupo/acción (require_action)
│   ├── payment_gateways.py # Adapters de pago simulados (MercadoPago, tarjeta, transferencia)
│   └── enums.py          # Enums compartidos (roles, condición fiscal, áreas, documentos)
│
├── routers/              # Endpoints organizados por dominio
│   ├── auth.py           # Registro, login, perfil, refresh de token
│   ├── users.py          # Perfil e historial del usuario, listado de usuarios (admin)
│   ├── providers.py      # Alta/edición de proveedor, dashboard y estado de onboarding
│   ├── services.py       # Servicios, categorías, imágenes y horarios
│   ├── reservations.py   # Reservas y gestión de estados
│   ├── reviews.py        # Reseñas de servicios
│   ├── payments.py       # Flujo de pago con adapter pattern
│   ├── favorites.py      # Servicios favoritos del usuario
│   └── groups.py         # Grupos, acciones y bloqueo de usuarios (admin)
│
├── schema/               # Modelos SQLModel (DB) y Pydantic (request/response)
│   ├── auth.py
│   ├── users.py
│   ├── providers.py
│   ├── services.py
│   ├── reservations.py
│   ├── reviews.py
│   ├── payments.py
│   ├── favorites.py
│   └── groups.py
│
└── alembic/              # Migraciones de base de datos
    └── versions/
```

---

## Stack Técnico

| Categoría | Tecnología |
|---|---|
| Framework | FastAPI |
| ORM / Modelos | SQLModel + SQLAlchemy |
| Base de datos | PostgreSQL |
| Migraciones | Alembic |
| Validación | Pydantic v2 |
| Autenticación | JWT + OAuth2 (python-jose + passlib/bcrypt) |
| Autorización | Grupos y acciones (`core/permissions.py`) |
| Servidor ASGI | Uvicorn |
| Documentación | Swagger/OpenAPI (integrado) |

---

## Instalación y ejecución local

### Prerrequisitos

- Python 3.10+
- PostgreSQL corriendo localmente o en la nube
- Git

### 1. Clonar el repositorio

```bash
git clone https://github.com/fran2708/Solucionar-BackEnd.git
cd Solucionar-BackEnd
```

### 2. Crear entorno virtual e instalar dependencias

```bash
python -m venv venv
source venv/bin/activate       # Linux/Mac
venv\Scripts\activate          # Windows

pip install -r requirements.txt
```

### 3. Configurar variables de entorno

Crear un archivo `.env` en la raíz del proyecto:

```env
DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@HOST:PORT/DBNAME
SECRET_KEY=tu-clave-secreta-muy-segura
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Opcionales (por defecto se permiten localhost/127.0.0.1)
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CORS_ORIGIN_REGEX=https?://(localhost|127\.0\.0\.1)(:\d+)?
```

`DATABASE_URL` es obligatoria: la app no arranca sin ella.

### 4. Ejecutar migraciones

```bash
alembic upgrade head
```

### 5. Correr el servidor

```bash
uvicorn main:app --reload
```

La API estará disponible en `http://localhost:8000`
La documentación interactiva en `http://localhost:8000/docs`

### Pruebas de unidad

Las reglas de negocio puras se prueban con `pytest`, sin base de datos:

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

- `tests/test_report_rules.py`: porcentajes y agrupación de pagos de los indicadores de reportes (`core/report_rules.py`).
- `tests/test_reservation_rules.py`: regla de cambio de estado de una reserva (`core/reservation_rules.py`). Caja blanca: un caso por cada camino básico (complejidad ciclomática 9). Caja negra: tabla completa de transiciones y combinaciones de actor.

Las pruebas de punta a punta están en el repositorio Frontend (`e2e/`).

---

## Endpoints principales

### Autenticación (`/auth`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `POST` | `/auth/register` | Registro de nuevo usuario/proveedor | No |
| `POST` | `/auth/login` | Login con OAuth2 Form → devuelve JWT | No |
| `GET` | `/auth/me` | Datos del usuario autenticado | Sí |
| `POST` | `/auth/refresh` | Emitir un nuevo access token | Sí |
| `POST` | `/auth/logout` | Registrar el cierre de sesión en la auditoría (el cliente descarta el token) | Sí |
| `POST` | `/auth/change-password` | Cambiar la contraseña (pide la actual; la nueva, mínimo 8 caracteres) | Sí |

Si la base de datos no responde, `/auth/login` devuelve `503`.

### Usuarios (`/users`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` | `/users/me/profile` | Perfil del usuario autenticado | Sí |
| `PUT` | `/users/me/profile` | Editar perfil | Sí |
| `GET` | `/users/me/history` | Historial del usuario | Sí |
| `GET` | `/users` | Listado de usuarios | `usuarios:ver` |
| `PUT` | `/users/{id}` | Editar los datos de un usuario (nombre, email, teléfono, provincia, ciudad y documento); solo se actualizan los campos enviados y el cambio se audita con valores anteriores y nuevos | `usuarios:editar` |
| `POST` | `/users/{id}/reset-password` | Generar una contraseña temporal (se devuelve una sola vez y no se guarda en la auditoría) y avisar al usuario; no aplica a la propia cuenta | `usuarios:resetear_clave` |

### Proveedores (`/providers`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` | `/providers/me` | Perfil de proveedor del usuario | Sí |
| `PUT` | `/providers/me` | Crear o actualizar perfil de proveedor (valida CUIT) | Sí |
| `GET` | `/providers/me/dashboard` | Dashboard del proveedor: servicios, reservas, calificación e ingresos netos (monto menos comisión de los pagos ya liberados: trabajo completado o reserva aceptada que canceló el cliente) y monto retenido (pagado, todavía sin liberar), tasas de cumplimiento y cancelación, desglose por servicio (reservas, ingresos, favoritos, guardados sin reservar) y por mes (últimos 6, según la fecha del servicio; un ingreso cuyo servicio cae fuera de esa ventana cuenta en el total pero no en el gráfico) | Sí |
| `GET` | `/providers/me/status` | Estado de onboarding del proveedor | Sí |

### Servicios (`/services`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` | `/services` | Listado de servicios (filtros `q`, `category_id`) | No |
| `GET` | `/services/{id}` | Detalle de un servicio | No |
| `GET` | `/services/mios` | Servicios del proveedor autenticado | Sí |
| `POST` | `/services` | Crear publicación (proveedor) | Sí |
| `PUT` | `/services/{id}` | Editar publicación | Sí |
| `DELETE` | `/services/{id}` | Desactivar publicación | Sí |
| `GET` / `POST` | `/services/{id}/imagenes` | Listar / reemplazar imágenes | No / Sí |
| `GET` / `POST` | `/services/{id}/horarios` | Listar / reemplazar horarios | No / Sí |
| `GET` | `/services/categorias` | Listado de categorías | No |
| `GET` | `/services/categorias/{id}` | Detalle de una categoría | No |
| `POST` | `/services/categorias` | Crear categoría; nombre y slug obligatorios, slug único, padre opcional (acción `categorias:crear`) | Sí |
| `PUT` | `/services/categorias/{id}` | Editar categoría (nombre, slug y padre); slug único, sin ciclos de padres (una categoría no puede ser su propio padre ni quedar dentro de sus subcategorías); si no hay cambios no se guarda ni se audita; el cambio se audita con valores anteriores y nuevos (acción `categorias:editar`) | Sí |
| `DELETE` | `/services/categorias/{id}` | Eliminar categoría; se rechaza si tiene servicios o subcategorías (acción `categorias:eliminar`) | Sí |

### Reservas (`/reservations`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `POST` | `/reservations` | Deshabilitado: responde 400. Las reservas se crean al completar el pago (ver Pagos) | Sí |
| `GET` | `/reservations/my-reservations` | Reservas del usuario autenticado | Sí |
| `GET` | `/reservations/provider-reservations` | Reservas recibidas por el proveedor | `reservas:ver_como_proveedor` |
| `PATCH` | `/reservations/{id}/status` | El cliente cancela (`cancelled_by_client`, y se devuelve el pago si estaba en `pending`); el proveedor acepta (`confirmed`, solo desde `pending`), rechaza o cancela (`cancelled_by_provider`, con `reason` opcional, y devuelve el pago) o completa (`completed`, solo desde `confirmed`) | `reservas:aceptar` / `reservas:rechazar` / `reservas:finalizar` |

Una reserva nace en `pending` cuando se completa su pago. El proveedor la acepta (`confirmed`) o la rechaza; una reserva aceptada se puede completar o cancelar. Al rechazar o cancelar el proveedor, el pago pasa a `refunded` (simulado) y el motivo opcional queda en `rejection_reason`, visible para el cliente. Si cancela el cliente mientras la reserva sigue en `pending`, el pago también pasa a `refunded` y se le avisa; si ya estaba aceptada (`confirmed`), no se devuelve: el dinero queda retenido hasta que el trabajo se completa, y si el cliente cancela una reserva aceptada se libera al proveedor (monto menos comisión) y se le avisa. Los ingresos del proveedor y las comisiones de la plataforma cuentan solo el dinero liberado (`core/income.py`). `completed` y las canceladas son finales (no admiten más cambios).

### Reseñas (`/reviews`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `POST` | `/reviews` | Crear reseña de una reserva | Sí |
| `POST` | `/reviews/{id}/reply` | Responder una reseña (solo el proveedor del servicio; una respuesta por reseña, hasta 1000 caracteres) | `resenas:responder` |
| `GET` | `/reviews/service/{service_id}` | Reseñas de un servicio | No |
| `GET` | `/reviews/my` | Reseñas del usuario autenticado | Sí |
| `GET` | `/reviews/summary?service_ids=...` | Resumen de calificaciones por servicio | No |

### Pagos (`/payments`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `POST` | `/payments` | Crear pago con los datos de la reserva (servicio, fecha y notas); la reserva todavía no existe | Sí |
| `POST` | `/payments/{id}/initiate` | Iniciar pago en el gateway (adapter pattern) | Sí |
| `POST` | `/payments/gateway-callback` | Recibir callback del gateway (webhook) | No |
| `POST` | `/payments/{id}/complete` | Marcar pago como completado (simula el callback) y crear la reserva en `pending` | Sí |
| `POST` | `/payments/{id}/cancel` | Descartar un pago que quedó sin terminar (`initialized` o `pending`, sin reserva). Un pago descartado no se puede iniciar ni completar | Sí |
| `GET` | `/payments/my-payments` | Pagos del usuario autenticado | Sí |
| `GET` | `/payments/{id}` | Detalle de un pago | Sí |

### Grupos y permisos (`/groups`) — solo admin

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` / `POST` | `/groups` | Listar (también con `grupos:asignar_usuarios`) / crear grupos | `grupos:administrar` |
| `PUT` / `DELETE` | `/groups/{group_id}` | Modificar / eliminar un grupo (los grupos `USER`, `PROVIDER` y `ADMIN` no se renombran, desactivan ni eliminan; un grupo con usuarios asignados no se elimina) | `grupos:administrar` |
| `GET` / `POST` | `/groups/actions` | Listar / crear acciones | `grupos:administrar` |
| `POST` / `DELETE` | `/groups/{group_id}/acciones/{action_id}` | Asignar / revocar acción a un grupo | `grupos:administrar` |
| `POST` / `DELETE` | `/groups/users/{user_id}/grupos/{group_id}` | Agregar / quitar usuario de un grupo | `grupos:asignar_usuarios` |
| `POST` | `/groups/users/{user_id}/bloquear` | Bloquear usuario | `usuarios:bloquear` |
| `POST` | `/groups/users/{user_id}/desbloquear` | Desbloquear usuario | `usuarios:bloquear` |

Cada fila de arriba que nombra una acción exige esa acción (`require_action`); no hay acciones "paraguas". Las acciones de administración son `admin:acceder` (menú y rutas del panel), `usuarios:ver|editar|resetear_clave|bloquear`, `grupos:administrar|asignar_usuarios`, `auditoria:ver` y `reportes:ver`. Para las reservas, aceptar (`confirmed`), rechazar o cancelar como proveedor (`cancelled_by_provider`) y completar (`completed`) usan una acción cada una, y además el proveedor debe ser el dueño del servicio. Editar, eliminar, cargar imágenes y cargar horarios de servicios ajenos usan `servicios:editar_cualquiera`, `eliminar_cualquiera`, `imagenes_cualquiera` y `horarios_cualquiera`. La migración `o1_atomize_permissions` reemplazó las acciones `usuarios:administrar_permisos` y `reservations:gestionar_como_proveedor` y repartió las nuevas entre los grupos que las tenían.

### Favoritos (`/favorites`)

Requieren la acción `favoritos:gestionar`, que la migración `m1_add_favorites` otorga a `USER`, `PROVIDER` y `ADMIN`.

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` | `/favorites/` | Servicios favoritos del usuario (solo activos, más recientes primero) | Sí |
| `GET` | `/favorites/ids` | Solo los ids de sus favoritos (para marcar los corazones sin una consulta por servicio) | Sí |
| `PUT` | `/favorites/{service_id}` | Marcar como favorito; repetirlo no da error. `400` si es un servicio propio o está desactivado, `404` si no existe | Sí |
| `DELETE` | `/favorites/{service_id}` | Quitar de favoritos; si no estaba marcado no hace nada | Sí |

El proveedor ve solo la cantidad de favoritos de sus servicios activos (`totals.favorites_count` en `GET /providers/me/dashboard`), nunca quién los marcó. Los favoritos no se auditan: son de alta frecuencia, reversibles y sin valores que comparar.

### Notificaciones (`/notifications`)

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` | `/notifications/?limit=` | Notificaciones del usuario (más recientes primero, máximo 100) | Sí |
| `GET` | `/notifications/unread-count` | Cantidad de notificaciones sin leer | Sí |
| `POST` | `/notifications/{id}/read` | Marcar una notificación como leída | Sí |
| `POST` | `/notifications/read-all` | Marcar todas como leídas | Sí |

Se generan dentro de la plataforma (sin correo) cuando: se crea una reserva (aviso al proveedor), una reserva se acepta, se cancela o se resuelve (aviso a la otra parte), se deja una reseña (aviso al proveedor) y el proveedor responde una reseña (aviso al cliente).

### Auditoría y reportes — solo admin

| Método | Endpoint | Descripción | Auth |
|---|---|---|---|
| `GET` | `/audit/?action=&user_email=&entity=&entity_id=&limit=` | Eventos registrados (más recientes primero, máximo 500); con `entity` (`servicio`, `reserva`, `usuario` o `categoria`) y `entity_id` devuelve el historial de ese elemento | `auditoria:ver` |
| `GET` | `/reports/summary` | Totales, reservas por estado y por mes, comisiones (solo pagos liberados, por mes del servicio; el "Cobrado" por categoría suma todo lo cobrado, retenido incluido), servicios más reservados, tasas de cumplimiento y cancelación, pagos por situación y conversión, categorías con más reservas, usuarios y proveedores nuevos por mes, servicios sin reservas y favoritos guardados sin reservar (solo cuentas, nunca quién) | `reportes:ver` |

La tabla `audit_log` registra inicio y cierre de sesión, intentos fallidos, registro, cambio de contraseña, cambios de estado de reservas y operaciones de administración de grupos y usuarios (acciones con formato `modulo.evento`, por ejemplo `auth.login`).

La trazabilidad completa se aplica a cuatro elementos: el **servicio**, la **reserva**, el **usuario** y la **categoría**. Cada evento guarda `entity`, `entity_id`, `old_value` y `new_value` (JSON): el alta guarda el estado inicial, las modificaciones guardan solo los campos que cambiaron con su valor anterior y el nuevo (por ejemplo el precio), y la baja o el cambio de estado guardan el valor anterior y el nuevo. Acciones: `servicios.crear`, `servicios.modificar`, `servicios.desactivar`, `reservas.crear`, `reservas.cambiar_estado`, `usuarios.modificar`, `categorias.crear`, `categorias.editar` y `categorias.eliminar`.

---

## Características destacadas

- **Patrón Adapter para pagos**: interfaz común (`PaymentGatewayAdapter`) con adapters simulados de MercadoPago, tarjeta y transferencia, más simulación de webhooks y callbacks
- **JWT/OAuth2**: autenticación stateless con tokens de acceso y endpoint de refresh
- **Seguridad por grupos y acciones**: cada usuario pertenece a grupos (`USER`, `PROVIDER`, `ADMIN`, creados por la migración `g1_add_security_model`) que otorgan acciones `modulo:nombre`; los endpoints las exigen con `require_action`. Los usuarios pueden ser bloqueados
- **Migraciones Alembic**: control de versiones del esquema de base de datos
- **Documentación automática**: Swagger UI disponible en `/docs`, ReDoc en `/redoc`
- **CORS configurado**: por defecto permite `localhost` / `127.0.0.1` (configurable con `CORS_ORIGINS` y `CORS_ORIGIN_REGEX`)

---

## Repositorio Frontend

El frontend de esta aplicación se encuentra en:
[Solucionar-FrontEnd](https://github.com/fran2708/Solucionar-FrontEnd)

---

## Autor

**Franco Paladini**
[GitHub](https://github.com/fran2708)
