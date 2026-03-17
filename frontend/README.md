# Frontend SFTP API Client

Interfaz web para consumir los servicios de la API SFTP con comunicación en tiempo real via WebSocket.

## Características

- **WebSocket en tiempo real**: Recibe actualizaciones instantáneas del progreso de transferencias
- **Barras de progreso animadas**: Muestra avance, velocidad y tiempo estimado
- **Tablas de metadata**: Muestra información detallada de archivos y transferencias
- **Explorador de archivos**: Navega, crea carpetas, elimina archivos
- **Historial de transferencias**: Registro completo de todas las operaciones

## Requisitos

- API SFTP corriendo en `http://localhost:8000`
- Navegador moderno con soporte para WebSocket y Fetch API

## Ejecución

### Paso 1: Iniciar la API (si no está corriendo)

```bash
cd /mnt/mydisc/desarrollo/python/apis/api_skills_v1
python main.py
```

### Paso 2: Iniciar el servidor HTTP

```bash
cd frontend
python3 -m http.server 8080
```

### Paso 3: Abrir en el navegador

```
http://localhost:8080
```

## Configuración

Si tu API está en una URL diferente, modifica estas variables en `frontend/app.js`:

```javascript
const API_BASE_URL = 'http://tu-servidor:8000/api/v1/sftp';
const WS_BASE_URL = 'ws://tu-servidor:8000/api/v1/sftp/ws';
```

## Uso

### 1. Subir Archivo

1. Ve a la pestaña "Subir Archivo"
2. Selecciona un archivo
3. (Opcional) Especifica la ruta remota destino
4. Click en "Subir"
5. Observa:
   - Barra de progreso con porcentaje
   - Bytes transferidos / total
   - Velocidad de transferencia
   - Tiempo restante estimado
6. Al completar, se muestra la **tabla de metadata** del archivo

### 2. Descargar Archivo

1. Ve a la pestaña "Descargar"
2. Ingresa la ruta remota del archivo
3. Click en "Descargar"
4. Igual que upload, ves el progreso en tiempo real
5. Al completar, se muestra la metadata del archivo

### 3. Explorador de Archivos

- **Listar**: Ingresa ruta y click en "Listar" o Enter
- **Navegar**: Doble click en carpeta para entrar
- **Info**: Click en "Info" para ver metadata en tabla
- **Eliminar**: Click en "Eliminar" para borrar
- **Crear Directorio**: Click en "Crear Directorio"

### 4. Transferencias (WebSocket)

Esta es la pestaña principal para ver el estado en tiempo real:

- **Conectar WebSocket**: Click en el botón para establecer conexión
- **Transferencias Activas**: Muestra cards con:
  - ID de tarea
  - Estado (pending/in_progress/success/failed)
  - Barra de progreso
  - Bytes transferidos
  - Mensaje de estado
- **Historial**: Tabla con todas las transferencias:
  - Task ID
  - Operación (upload/download)
  - Estado
  - Progreso
  - Mensaje
  - Hora

## Comunicación WebSocket

### Formato de mensajes recibidos

El servidor envía mensajes JSON con este formato:

```json
{
  "task_id": "abc123...",
  "operation": "upload",
  "progress": 45.5,
  "status": "in_progress",
  "message": "Uploading...",
  "bytes_transferred": 45500000,
  "total_bytes": 101000000,
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {
    "name": "archivo.zip",
    "path": "/uploads/archivo.zip",
    "size": 101000000,
    "type": "file",
    "permissions": "-rw-r--r--",
    "modified": "2024-01-15T10:25:00Z"
  }
}
```

### Estados posibles

| Estado | Descripción |
|--------|-------------|
| `pending` | Tarea en cola |
| `in_progress` | Transferencia en curso |
| `success` | Completado exitosamente |
| `failed` | Error en la transferencia |

## Endpoints de la API

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/upload` | Subir archivo |
| POST | `/download` | Descargar archivo |
| POST | `/delete` | Eliminar archivo |
| GET | `/list/{path}` | Listar directorio |
| GET | `/info/{path}` | Info de archivo |
| POST | `/mkdir` | Crear directorio |
| GET | `/task/{task_id}` | Estado de tarea |
| WS | `/ws/{client_id}` | WebSocket |

## Estructura de Archivos

```
frontend/
├── index.html    # Interfaz con tabs y tablas
├── styles.css    # Estilos modernos con animaciones
├── app.js        # Lógica JS con WebSocket
└── README.md     # Este archivo
```

## Solución de Problemas

### WebSocket no conecta
1. Verifica que la API esté corriendo
2. Revisa la consola del navegador (F12)
3. Click en "Conectar WebSocket" para reintentar

### No se ven las actualizaciones
1. Verifica que el task_id sea correcto
2. Asegúrate de estar en la pestaña "Transferencias"
3. Revisa la conexión en el indicador superior

### CORS errors
Si ves errores de CORS, asegúrate de que la API tenga configurado CORS para tu origen.
