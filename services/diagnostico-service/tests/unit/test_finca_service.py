"""HU_NTP_07 a HU_NTP_14: reglas de fincas y cultivos con el repositorio en memoria."""
from dataclasses import replace
from uuid import uuid4

import pytest

from diagnostico.domain.exceptions.fincas import (
    CULTIVO_CON_DIAGNOSTICOS,
    CULTIVO_DUPLICADO,
    CULTIVO_NO_EXISTE,
    EDAD_INVALIDA,
    FINCA_CON_CULTIVOS,
    FINCA_DUPLICADA,
    FINCA_NO_EXISTE,
    NOMBRE_LARGO,
    OBLIGATORIOS,
    SIN_PERMISO_ADMINISTRAR,
    SIN_PERMISO_CONSULTAR,
    SIN_PERMISO_REGISTRAR,
    SURCO_FINAL_MENOR,
    SURCOS_CRUZADOS,
    SURCOS_INCOMPLETOS,
    ConflictoError,
    DatosInvalidosError,
    DuplicadoError,
    NoExisteError,
    SinPermisoError,
)
from diagnostico.domain.models.finca import RolFinca, TipoCatalogo
from diagnostico.domain.services.finca_service import DatosCultivo, DatosFinca, FincaService
from diagnostico.infrastructure.persistence.in_memory_finca_repository import (
    InMemoryFincaRepository,
)

SUP, OTRO_SUP = uuid4(), uuid4()
LA_UNION = DatosFinca(nombre="  La Unión ", ubicacion="Vereda El Placer, La Unión, Valle", descripcion="")


def cultivo(finca_id, lote="3", inicial=None, final=None, edad=36) -> DatosCultivo:
    return DatosCultivo(finca_id=finca_id, lote=lote, surco_inicial=inicial, surco_final=final,
                        nombre_cultivo_id=1, variedad_id=10, suelo_id=21, etapa_id=30, edad_meses=edad,
                        observaciones=None)


@pytest.fixture
def repo() -> InMemoryFincaRepository:
    return InMemoryFincaRepository()


@pytest.fixture
def service(repo) -> FincaService:
    return FincaService(repo)


async def finca(service: FincaService, nombre="La Unión", user=SUP):
    return await service.registrar_finca(user, "SUPERVISOR", replace(LA_UNION, nombre=nombre))


class TestRegistrarFinca:
    async def test_guarda_sin_espacios_y_asocia_al_supervisor(self, service, repo):
        f = await service.registrar_finca(SUP, "SUPERVISOR", LA_UNION)
        assert (f.nombre, f.descripcion) == ("La Unión", None)
        assert repo.miembros[(f.id, SUP)] == RolFinca.SUPERVISOR

    @pytest.mark.parametrize("rol", ["AGRICULTOR", "INVESTIGADOR", "ADMIN", ""])
    async def test_solo_el_supervisor_registra(self, service, rol):
        with pytest.raises(SinPermisoError) as exc:
            await service.registrar_finca(SUP, rol, LA_UNION)
        assert exc.value.message == SIN_PERMISO_REGISTRAR

    @pytest.mark.parametrize("datos", [
        DatosFinca(nombre="", ubicacion="La Unión", descripcion=None),
        DatosFinca(nombre="La Unión", ubicacion="   ", descripcion=None),
        DatosFinca(nombre="La Unión", ubicacion="x" * 201, descripcion=None),
        DatosFinca(nombre="La Unión", ubicacion="La Unión", descripcion="x" * 501),
    ])
    async def test_campos_obligatorios_y_largos(self, service, datos):
        with pytest.raises(DatosInvalidosError) as exc:
            await service.registrar_finca(SUP, "SUPERVISOR", datos)
        assert exc.value.message == OBLIGATORIOS

    @pytest.mark.parametrize("nombre", ["La", "x" * 101])
    async def test_largo_del_nombre(self, service, nombre):
        with pytest.raises(DatosInvalidosError) as exc:
            await finca(service, nombre)
        assert (exc.value.message, exc.value.field) == (NOMBRE_LARGO, "nombre")

    async def test_nombre_unico_en_todo_el_sistema_sin_importar_mayusculas(self, service):
        await finca(service, "La Unión", SUP)
        with pytest.raises(DuplicadoError) as exc:
            await finca(service, " LA UNIÓN ", OTRO_SUP)
        assert (exc.value.message, exc.value.status) == (FINCA_DUPLICADA, 409)


class TestConsultarFincas:
    async def test_solo_las_propias_en_orden_alfabetico_con_conteos(self, service, repo):
        b = await finca(service, "El Recreo")
        await finca(service, "Alfa", OTRO_SUP)
        a = await finca(service, "Buenavista")
        repo.miembros[(b.id, uuid4())] = RolFinca.AGRICULTOR
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(b.id))
        fincas = await service.mis_fincas(SUP, "SUPERVISOR")
        assert [f.nombre for f in fincas] == ["Buenavista", "El Recreo"]
        assert [(f.cultivos, f.agricultores) for f in fincas] == [(0, 0), (1, 1)]
        assert fincas[0].id == a.id

    async def test_sin_fincas_devuelve_lista_vacia(self, service):
        assert await service.mis_fincas(SUP, "SUPERVISOR") == []

    async def test_otro_rol_no_consulta(self, service):
        with pytest.raises(SinPermisoError) as exc:
            await service.mis_fincas(SUP, "AGRICULTOR")
        assert exc.value.message == SIN_PERMISO_CONSULTAR

    async def test_detalle_de_finca_ajena_o_inexistente(self, service):
        ajena = await finca(service, "Ajena", OTRO_SUP)
        with pytest.raises(SinPermisoError) as exc:
            await service.detalle_finca(SUP, "SUPERVISOR", ajena.id)
        assert exc.value.message == SIN_PERMISO_ADMINISTRAR
        with pytest.raises(NoExisteError) as no:
            await service.detalle_finca(SUP, "SUPERVISOR", uuid4())
        assert no.value.message == FINCA_NO_EXISTE


class TestActualizarFinca:
    async def test_cambia_los_datos_y_conserva_cultivos(self, service):
        f = await finca(service)
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id))
        nueva = DatosFinca(nombre="La Unión Norte", ubicacion="Toro, Valle", descripcion="Vid de mesa")
        actualizada = await service.actualizar_finca(SUP, "SUPERVISOR", f.id, nueva)
        assert (actualizada.nombre, actualizada.descripcion) == ("La Unión Norte", "Vid de mesa")
        assert len(await service.cultivos_de_finca(SUP, "SUPERVISOR", f.id)) == 1

    async def test_puede_guardar_su_mismo_nombre_pero_no_el_de_otra(self, service):
        f = await finca(service, "La Unión")
        await finca(service, "El Recreo", OTRO_SUP)
        await service.actualizar_finca(SUP, "SUPERVISOR", f.id, replace(LA_UNION, nombre="la unión"))
        with pytest.raises(DuplicadoError):
            await service.actualizar_finca(SUP, "SUPERVISOR", f.id, replace(LA_UNION, nombre="EL RECREO"))

    async def test_no_actualiza_finca_ajena(self, service):
        ajena = await finca(service, "Ajena", OTRO_SUP)
        with pytest.raises(SinPermisoError):
            await service.actualizar_finca(SUP, "SUPERVISOR", ajena.id, LA_UNION)


class TestEliminarFinca:
    async def test_elimina_la_finca_vacia_y_sus_vinculos(self, service, repo):
        f = await finca(service)
        agricultor = uuid4()
        repo.miembros[(f.id, agricultor)] = RolFinca.AGRICULTOR
        await service.eliminar_finca(SUP, "SUPERVISOR", f.id)
        assert f.id not in repo.fincas and not any(k[0] == f.id for k in repo.miembros)

    async def test_no_elimina_si_tiene_cultivos(self, service):
        f = await finca(service)
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id))
        with pytest.raises(ConflictoError) as exc:
            await service.eliminar_finca(SUP, "SUPERVISOR", f.id)
        assert exc.value.message == FINCA_CON_CULTIVOS

    async def test_otro_supervisor_no_elimina(self, service):
        f = await finca(service)
        with pytest.raises(SinPermisoError):
            await service.eliminar_finca(OTRO_SUP, "SUPERVISOR", f.id)


class TestCultivos:
    async def test_registra_y_muestra_los_nombres_de_las_listas(self, service):
        f = await finca(service)
        vista = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "3", 10, 14))
        assert (vista.finca_nombre, vista.nombre_cultivo, vista.suelo, vista.etapa) == (
            "La Unión", "Uva Isabella", "Franco arcilloso", "Floración")

    @pytest.mark.parametrize("cambio,mensaje", [
        ({"lote": "  "}, OBLIGATORIOS),
        ({"finca_id": None}, OBLIGATORIOS),
        ({"etapa_id": None}, OBLIGATORIOS),
        ({"suelo_id": 999}, OBLIGATORIOS),
        ({"variedad_id": 21}, OBLIGATORIOS),
        ({"edad_meses": None}, OBLIGATORIOS),
        ({"edad_meses": -1}, EDAD_INVALIDA),
        ({"surco_inicial": 4}, SURCOS_INCOMPLETOS),
        ({"surco_inicial": 9, "surco_final": 4}, SURCO_FINAL_MENOR),
        ({"surco_inicial": -1, "surco_final": 4}, SURCO_FINAL_MENOR),
        ({"lote": "x" * 51}, OBLIGATORIOS),
    ])
    async def test_validaciones(self, service, cambio, mensaje):
        f = await finca(service)
        with pytest.raises(DatosInvalidosError) as exc:
            await service.registrar_cultivo(SUP, "SUPERVISOR", replace(cultivo(f.id), **cambio))
        assert exc.value.message == mensaje

    async def test_surcos_que_se_cruzan_en_el_mismo_lote(self, service):
        f = await finca(service)
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "3", 10, 14))
        with pytest.raises(DuplicadoError) as exc:
            await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, " 3 ", 14, 20))
        assert exc.value.message == SURCOS_CRUZADOS
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "3", 15, 20))
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "4", 10, 14))

    async def test_dos_cultivos_sin_surcos_en_el_mismo_lote_chocan(self, service):
        f = await finca(service)
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "2"))
        with pytest.raises(DuplicadoError) as exc:
            await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "2"))
        assert exc.value.message == CULTIVO_DUPLICADO

    async def test_no_registra_en_finca_ajena(self, service):
        ajena = await finca(service, "Ajena", OTRO_SUP)
        with pytest.raises(SinPermisoError):
            await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(ajena.id))
        with pytest.raises(SinPermisoError):
            await service.registrar_cultivo(SUP, "AGRICULTOR", cultivo(ajena.id))

    async def test_actualiza_sin_chocar_consigo_mismo_y_puede_cambiar_de_finca(self, service):
        f, g = await finca(service), await finca(service, "El Recreo")
        vista = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "3", 10, 14))
        cid = vista.cultivo.id
        cambiado = await service.actualizar_cultivo(SUP, "SUPERVISOR", cid, cultivo(f.id, "3", 12, 16, edad=40))
        assert (cambiado.cultivo.surco_final, cambiado.cultivo.edad_meses) == (16, 40)
        movido = await service.actualizar_cultivo(SUP, "SUPERVISOR", cid, cultivo(g.id, "1"))
        assert movido.finca_nombre == "El Recreo"

    async def test_no_actualiza_si_choca_o_no_existe(self, service):
        f = await finca(service)
        await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "3", 1, 5))
        otro = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "3", 6, 9))
        with pytest.raises(DuplicadoError):
            await service.actualizar_cultivo(SUP, "SUPERVISOR", otro.cultivo.id, cultivo(f.id, "3", 5, 9))
        with pytest.raises(NoExisteError) as exc:
            await service.actualizar_cultivo(SUP, "SUPERVISOR", uuid4(), cultivo(f.id))
        assert exc.value.message == CULTIVO_NO_EXISTE

    async def test_no_mueve_a_una_finca_ajena(self, service):
        f = await finca(service)
        ajena = await finca(service, "Ajena", OTRO_SUP)
        vista = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id))
        with pytest.raises(SinPermisoError):
            await service.actualizar_cultivo(SUP, "SUPERVISOR", vista.cultivo.id, cultivo(ajena.id))

    async def test_elimina_salvo_que_tenga_diagnosticos(self, service, repo):
        f = await finca(service)
        a = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "1"))
        b = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id, "2"))
        repo.diagnosticos.add(b.cultivo.id)
        await service.eliminar_cultivo(SUP, "SUPERVISOR", a.cultivo.id)
        with pytest.raises(ConflictoError) as exc:
            await service.eliminar_cultivo(SUP, "SUPERVISOR", b.cultivo.id)
        assert exc.value.message == CULTIVO_CON_DIAGNOSTICOS
        with pytest.raises(NoExisteError):
            await service.eliminar_cultivo(SUP, "SUPERVISOR", a.cultivo.id)
        with pytest.raises(SinPermisoError):
            await service.eliminar_cultivo(OTRO_SUP, "SUPERVISOR", b.cultivo.id)

    async def test_catalogo_agrupado_por_lista(self, service):
        listas = await service.catalogo()
        assert [i.nombre for i in listas[TipoCatalogo.CULTIVO]] == ["Uva Isabella"]
        assert len(listas[TipoCatalogo.SUELO]) == 2


async def test_no_elimina_un_cultivo_con_fotos_en_el_banco_de_imagenes(service, repo):
    f = await finca(service)
    vista = await service.registrar_cultivo(SUP, "SUPERVISOR", cultivo(f.id))
    repo.muestras.add(vista.cultivo.id)
    with pytest.raises(ConflictoError) as exc:
        await service.eliminar_cultivo(SUP, "SUPERVISOR", vista.cultivo.id)
    assert exc.value.message == "El cultivo tiene fotos en el banco de imágenes y no puede eliminarse."
