"""Errores del banco de imágenes con los textos exactos del backlog (G05, HU_NTP_32 y A1)."""

SELECCIONE_FINCA = "Debe seleccionar una finca."
SIN_MAPA = "La finca no tiene mapa cargado."
SIN_CULTIVOS = "La finca seleccionada no tiene cultivos registrados."
# A1: «Hilera» pasa a «Surco» y «Columna de planta» a «Planta» (texto de la guía G05).
SURCO_Y_PLANTA = "Debe indicar el surco y la planta."
FORMATO = "Formato de archivo no permitido."
TAMANO = "El archivo supera el tamaño permitido."
OBLIGATORIOS = "Debe diligenciar todos los campos obligatorios."
INVALIDO = "El archivo seleccionado no es válido."
EXITO = "Imágenes cargadas correctamente."
FALLA = "No fue posible cargar las imágenes. Intente nuevamente."
# El backlog no define este texto: se usa el del gateway para secciones de otro rol.
SIN_PERMISO = "No tiene permisos para acceder a esta sección"

MAX_BYTES = 50 * 1024 * 1024
EXTENSIONES = (".jpg", ".jpeg", ".png")


class DatasetError(Exception):
    status = 422

    def __init__(self, message: str, field: str | None = None) -> None:
        self.message = message
        self.field = field
        super().__init__(message)


class DatoInvalidoError(DatasetError):
    status = 422


class ArchivoMuyGrandeError(DatasetError):
    status = 413


class SinPermisoDatasetError(DatasetError):
    status = 403


class MuestraNoExisteError(DatasetError):
    status = 404


class AlmacenamientoError(DatasetError):
    """Garage no respondió: se muestra el mensaje de error técnico."""

    status = 503
