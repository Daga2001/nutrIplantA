# Demo local de RustFS

Esta rama cambia la caja MinIO por una sola caja RustFS. La aplicación no guarda, no lee y no borra fotos. Este acceso es solo para la prueba en esta computadora. No es una cuenta real y no debe publicarse fuera de la red local.

## Acceso

- Pantalla de administración: http://localhost:9001
- API S3: http://localhost:9000
- Usuario: `nutriplanta`
- Contraseña: `nutriplanta-demo`

El navegador abre http://localhost:9001 y entra a la consola. No uses `rustfsadmin`.

El bucket se llama `diagnosticos`. Al arrancar quedan estos tres archivos del repositorio:

- `docs/arquitectura/NutriPlantA_Vista_Logica.jpg`
- `docs/arquitectura/20260515_DAS_nutrIplantA.docx`
- `docs/backlog/nutrIplantA_ProductBacklog_v1.0.docx`

Versionado y Object Lock quedan encendidos. SSE-S3 y KMS quedan apagados.

## Arranque

Desde la raíz del repositorio:

```bash
docker compose -p nutriplanta-rustfs up -d rustfs
docker compose -p nutriplanta-rustfs up rustfs-init
```

El segundo comando termina cuando los tres archivos ya están en el bucket. Luego abre http://localhost:9001 e inicia sesión con el usuario y la contraseña de arriba.

El nombre del proyecto es `nutriplanta-rustfs` para que esta prueba pueda correr al mismo tiempo que una demo de SeaweedFS. No detengas los contenedores de otro proveedor.

## Parar solo esta caja

```bash
docker compose -p nutriplanta-rustfs stop rustfs
```
