# Demo local de SeaweedFS

Esta rama cambia la caja MinIO por una sola caja SeaweedFS gratuita. No abre un pull request y no se despliega.

## Qué es esta caja

- Imagen libre `chrislusf/seaweedfs`, Apache-2.0, versión 4.50. No es la edición de pago.
- Un solo proceso, `weed mini`. Trae la pantalla de administración en http://localhost:12535.
- El inicio de sesión OIDC de esa pantalla es de la edición de pago. Aquí está apagado.
- La pantalla sigue en desarrollo. Algunos botones pueden no funcionar. No promete que cada clic funcione.

## Login de la demo

Abre http://localhost:12535

- Usuario: `admin`
- Contraseña: `secret123`

Ese login es solo para esta prueba local. El servidor libre lo acepta.

La API S3 queda en http://localhost:8333. La clave de esa API, distinta del login de la pantalla, es `admin` / `secret`.

## Arranque

1. En la raíz del repositorio, copia `.env.example` a `.env` si vas a levantar el stack completo. La caja de archivos usa los valores de arriba aunque no cambies el archivo.
2. Levanta solo la caja. El nombre del proyecto es `nutriplanta-seaweedfs` para que no choque con una demo de RustFS. No detiene contenedores de otro proveedor.

```bash
docker compose -p nutriplanta-seaweedfs up -d seaweedfs seaweedfs-init
```

3. Abre http://localhost:12535 e ingresa `admin` / `secret123`.
4. El bucket `diagnosticos` debe mostrar estos tres archivos del repositorio:

- `NutriPlantA_Vista_Logica.jpg`
- `20260515_DAS_nutrIplantA.docx`
- `nutrIplantA_ProductBacklog_v1.0.docx`

## Qué queda encendido

En el mismo proceso, al arrancar:

- Versionado.
- Object Lock, sin retención por defecto, para que los archivos de ejemplo se puedan reemplazar.
- Una política de bucket que permite listar y leer `diagnosticos`.
- Cifrado del bucket con SSE-S3 AES256.

El cifrado se probó en esta misma caja libre. No usa un segundo servicio ni un complemento de pago. No se enciende SSE-KMS.

## Qué no cambia

La aplicación no guarda, lee ni borra archivos. La foto sigue siendo un texto. Esta rama no agrega una carga de fotos.
