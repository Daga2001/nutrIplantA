import 'fincas_cache.dart';
import 'fincas_models.dart';
import 'fincas_repository.dart';

/// Une el servidor con la copia del teléfono: si no hay señal, muestra lo último guardado.
class FincasStore {
  FincasStore(this.repository, this.cache, this.userId);

  final FincasRepository repository;
  final FincasCache cache;

  /// La copia es de una sola persona: si otra entra en el mismo teléfono, no la ve.
  final String userId;

  Future<Map<String, dynamic>> _copia() async {
    final data = await cache.read();
    if (data == null || data['user'] != userId) return {'user': userId};
    return data;
  }

  Future<void> _guardar(
    void Function(Map<String, dynamic> copia) cambio,
  ) async {
    final copia = await _copia();
    cambio(copia);
    await cache.write(copia);
  }

  Future<Cargado<List<Finca>>> misFincas() async {
    try {
      final fincas = await repository.misFincas();
      await _guardar((c) => c['fincas'] = [for (final f in fincas) f.toJson()]);
      return Cargado(
        fincas,
        message: fincas.isEmpty ? FincasTexts.sinFincas : null,
      );
    } on FincasFailure catch (failure) {
      final saved = (await _copia())['fincas'] as List?;
      if (!failure.offline || saved == null) rethrow;
      final fincas = [
        for (final f in saved) Finca.fromJson(f as Map<String, dynamic>),
      ];
      return Cargado(
        fincas,
        offline: true,
        message: fincas.isEmpty ? FincasTexts.sinFincas : null,
      );
    }
  }

  Future<Cargado<List<Cultivo>>> cultivos(String fincaId) async {
    try {
      final cultivos = await repository.cultivos(fincaId);
      await _guardar((c) {
        final todos = Map<String, dynamic>.from(
          c['cultivos'] as Map? ?? const {},
        );
        todos[fincaId] = [for (final x in cultivos) x.toJson()];
        c['cultivos'] = todos;
      });
      return Cargado(
        cultivos,
        message: cultivos.isEmpty ? FincasTexts.sinCultivos : null,
      );
    } on FincasFailure catch (failure) {
      final saved = ((await _copia())['cultivos'] as Map?)?[fincaId] as List?;
      if (!failure.offline || saved == null) rethrow;
      final cultivos = [
        for (final x in saved) Cultivo.fromJson(x as Map<String, dynamic>),
      ];
      return Cargado(
        cultivos,
        offline: true,
        message: cultivos.isEmpty ? FincasTexts.sinCultivos : null,
      );
    }
  }

  Future<Catalogo> catalogo() async {
    try {
      final catalogo = await repository.catalogo();
      await _guardar((c) => c['catalogo'] = catalogo.toJson());
      return catalogo;
    } on FincasFailure catch (failure) {
      final saved = (await _copia())['catalogo'] as Map<String, dynamic>?;
      if (!failure.offline || saved == null) rethrow;
      return Catalogo.fromJson(saved);
    }
  }

  /// Quita del teléfono la copia de una finca eliminada.
  Future<void> olvidarFinca(String fincaId) => _guardar((c) {
    c['fincas'] = [
      for (final f in c['fincas'] as List? ?? const [])
        if ((f as Map)['id'] != fincaId) f,
    ];
    (c['cultivos'] as Map?)?.remove(fincaId);
  });

  Future<Guardado<Finca>> registrar(FincaDatos datos) =>
      repository.registrar(datos);
  Future<Guardado<Finca>> actualizar(String id, FincaDatos datos) =>
      repository.actualizar(id, datos);
  Future<Finca> detalle(String id) => repository.detalle(id);
  Future<String> eliminar(String id) async {
    final message = await repository.eliminar(id);
    await olvidarFinca(id);
    return message;
  }

  Future<Guardado<Cultivo>> registrarCultivo(CultivoDatos datos) =>
      repository.registrarCultivo(datos);
  Future<Guardado<Cultivo>> actualizarCultivo(String id, CultivoDatos datos) =>
      repository.actualizarCultivo(id, datos);
  Future<String> eliminarCultivo(String id) => repository.eliminarCultivo(id);
}
