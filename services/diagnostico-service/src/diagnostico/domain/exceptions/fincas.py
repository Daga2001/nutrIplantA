"""Errores de fincas y cultivos con los textos exactos del backlog (guía de mensajes G05)."""

OBLIGATORIOS = "Debe diligenciar todos los campos obligatorios."
FINCA_DUPLICADA = "Ya existe una finca registrada con ese nombre."
SIN_PERMISO_REGISTRAR = "No posee permisos para registrar fincas."
SIN_PERMISO_CONSULTAR = "No posee permisos para consultar esta información."
SIN_PERMISO_ADMINISTRAR = "No posee permisos para administrar esta finca."
FINCA_NO_EXISTE = "La finca seleccionada no existe."
FINCA_CON_CULTIVOS = "La finca posee cultivos asociados y no puede eliminarse."
EDAD_INVALIDA = "La edad del cultivo no es válida."
CULTIVO_DUPLICADO = "Ya existe un cultivo con ese lote y surco en la finca."
CULTIVO_NO_EXISTE = "El cultivo seleccionado no existe."
CULTIVO_CON_DIAGNOSTICOS = "El cultivo posee diagnósticos asociados y no puede eliminarse."
# Guía de mensajes G05 del prototipo («NUEVO · no está en el backlog»: Registrar cultivo, surcos).
SURCO_FINAL_MENOR = "El surco final debe ser igual o mayor que el surco inicial."
SURCOS_CRUZADOS = "Esos surcos ya los tiene otro cultivo del mismo lote."
# No lo definen ni el backlog ni el prototipo (anotado en el informe).
# No lo define el backlog (anotado en el informe): un cultivo con fotos del banco de imágenes.
CULTIVO_CON_MUESTRAS = "El cultivo tiene fotos en el banco de imágenes y no puede eliminarse."
SURCOS_INCOMPLETOS = "Escriba el surco inicial y el surco final, o deje los dos vacíos."
NOMBRE_LARGO = "El nombre de la finca debe tener entre 3 y 100 caracteres."

EXITO = {
    "finca_creada": "La finca fue registrada correctamente.",
    "finca_actualizada": "La información de la finca fue actualizada correctamente.",
    "finca_eliminada": "La finca fue eliminada correctamente.",
    "cultivo_creado": "El cultivo fue registrado correctamente.",
    "cultivo_actualizado": "La información del cultivo fue actualizada correctamente.",
    "cultivo_eliminado": "El cultivo fue eliminado correctamente.",
}
FALLA = {
    "registrar_finca": "No fue posible registrar la finca. Intente nuevamente.",
    "consultar_fincas": "No fue posible consultar las fincas. Intente nuevamente.",
    "actualizar_finca": "No fue posible actualizar la información de la finca. Intente nuevamente.",
    "eliminar_finca": "No fue posible eliminar la finca. Intente nuevamente.",
    "registrar_cultivo": "No fue posible registrar el cultivo. Intente nuevamente.",
    "consultar_cultivos": "No fue posible consultar los cultivos. Intente nuevamente.",
    "actualizar_cultivo": "No fue posible actualizar el cultivo. Intente nuevamente.",
    "eliminar_cultivo": "No fue posible eliminar el cultivo. Intente nuevamente.",
}
VACIO = {
    "fincas": "No existen fincas registradas bajo su responsabilidad.",
    "cultivos": "No existen cultivos registrados.",
}


class FincaError(Exception):
    status = 400

    def __init__(self, message: str, field: str | None = None) -> None:
        self.message = message
        self.field = field
        super().__init__(message)


class DatosInvalidosError(FincaError):
    status = 422


class DuplicadoError(FincaError):
    status = 409


class SinPermisoError(FincaError):
    status = 403


class NoExisteError(FincaError):
    status = 404


class ConflictoError(FincaError):
    status = 409
