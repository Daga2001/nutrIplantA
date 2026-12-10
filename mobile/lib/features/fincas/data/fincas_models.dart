/// Fincas y cultivos del supervisor (HU_NTP_07 a HU_NTP_14).
library;

/// Textos exactos del backlog y del prototipo.
abstract final class FincasTexts {
  // Backlog (G05).
  static const obligatorios = 'Debe diligenciar todos los campos obligatorios.';
  static const fincaDuplicada =
      'Ya existe una finca registrada con ese nombre.';
  static const sinFincas =
      'No existen fincas registradas bajo su responsabilidad.';
  static const sinCultivos = 'No existen cultivos registrados.';
  static const edadInvalida = 'La edad del cultivo no es válida.';
  static const fallaRegistrarFinca =
      'No fue posible registrar la finca. Intente nuevamente.';
  static const fallaConsultarFincas =
      'No fue posible consultar las fincas. Intente nuevamente.';
  static const fallaActualizarFinca =
      'No fue posible actualizar la información de la finca. Intente nuevamente.';
  static const fallaEliminarFinca =
      'No fue posible eliminar la finca. Intente nuevamente.';
  static const fallaRegistrarCultivo =
      'No fue posible registrar el cultivo. Intente nuevamente.';
  static const fallaConsultarCultivos =
      'No fue posible consultar los cultivos. Intente nuevamente.';
  static const fallaActualizarCultivo =
      'No fue posible actualizar el cultivo. Intente nuevamente.';
  static const fallaEliminarCultivo =
      'No fue posible eliminar el cultivo. Intente nuevamente.';
  // Guía de mensajes G05 del prototipo («NUEVO · no está en el backlog»).
  static const surcoFinalMenor =
      'El surco final debe ser igual o mayor que el surco inicial.';
  static const surcosCruzados =
      'Esos surcos ya los tiene otro cultivo del mismo lote.';
  // No los definen ni el backlog ni el prototipo (anotados en el informe).
  static const surcosIncompletos =
      'Escriba el surco inicial y el surco final, o deje los dos vacíos.';
  static const nombreLargo =
      'El nombre de la finca debe tener entre 3 y 100 caracteres.';
  static const sinConexion =
      'Sin conexión. Esta es la última información guardada en su teléfono.';
  static const sesionVencida = 'Su sesión expiró. Inicie sesión nuevamente.';
}

const _meses = [
  'ene',
  'feb',
  'mar',
  'abr',
  'may',
  'jun',
  'jul',
  'ago',
  'sept',
  'oct',
  'nov',
  'dic',
];

/// «12 mar. 2026», como en el prototipo.
String fechaCorta(DateTime fecha) {
  final local = fecha.toLocal();
  return '${local.day} ${_meses[local.month - 1]}. ${local.year}';
}

String _plural(int n, String uno, String varios) =>
    '$n ${n == 1 ? uno : varios}';

class Finca {
  const Finca({
    required this.id,
    required this.nombre,
    required this.ubicacion,
    required this.descripcion,
    required this.cultivos,
    required this.agricultores,
    required this.creada,
  });

  factory Finca.fromJson(Map<String, dynamic> json) => Finca(
    id: json['id'] as String,
    nombre: json['nombre'] as String,
    ubicacion: json['ubicacion'] as String,
    descripcion: json['descripcion'] as String?,
    cultivos: (json['cultivos'] as num).toInt(),
    agricultores: (json['agricultores'] as num).toInt(),
    creada: DateTime.parse(json['created_at'] as String),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'nombre': nombre,
    'ubicacion': ubicacion,
    'descripcion': descripcion,
    'cultivos': cultivos,
    'agricultores': agricultores,
    'created_at': creada.toUtc().toIso8601String(),
  };

  final String id, nombre, ubicacion;
  final String? descripcion;
  final int cultivos, agricultores;
  final DateTime creada;

  /// «La Unión · 4 cultivos · 6 agricultores» (M-08).
  String get resumen =>
      '$ubicacion · ${_plural(cultivos, 'cultivo', 'cultivos')} · '
      '${_plural(agricultores, 'agricultor', 'agricultores')}';

  String get creadaEl => 'Creada el ${fechaCorta(creada)}';
}

class Opcion {
  const Opcion(this.id, this.nombre);

  factory Opcion.fromJson(Map<String, dynamic> json) =>
      Opcion((json['id'] as num).toInt(), json['nombre'] as String);

  Map<String, dynamic> toJson() => {'id': id, 'nombre': nombre};

  final int id;
  final String nombre;
}

/// Listas del formulario de cultivo (HU_NTP_11 A2), leídas del servidor.
class Catalogo {
  const Catalogo({
    required this.cultivos,
    required this.variedades,
    required this.suelos,
    required this.etapas,
  });

  factory Catalogo.fromJson(Map<String, dynamic> json) {
    List<Opcion> lista(String key) => [
      for (final item in json[key] as List)
        Opcion.fromJson(item as Map<String, dynamic>),
    ];
    return Catalogo(
      cultivos: lista('cultivos'),
      variedades: lista('variedades'),
      suelos: lista('suelos'),
      etapas: lista('etapas'),
    );
  }

  Map<String, dynamic> toJson() => {
    'cultivos': [for (final o in cultivos) o.toJson()],
    'variedades': [for (final o in variedades) o.toJson()],
    'suelos': [for (final o in suelos) o.toJson()],
    'etapas': [for (final o in etapas) o.toJson()],
  };

  final List<Opcion> cultivos, variedades, suelos, etapas;
}

class Cultivo {
  const Cultivo({
    required this.id,
    required this.fincaId,
    required this.fincaNombre,
    required this.lote,
    required this.surcoInicial,
    required this.surcoFinal,
    required this.nombreCultivoId,
    required this.nombreCultivo,
    required this.variedadId,
    required this.variedad,
    required this.sueloId,
    required this.suelo,
    required this.etapaId,
    required this.etapa,
    required this.edadMeses,
    required this.observaciones,
    required this.registrado,
  });

  factory Cultivo.fromJson(Map<String, dynamic> json) => Cultivo(
    id: json['id'] as String,
    fincaId: json['finca_id'] as String,
    fincaNombre: json['finca_nombre'] as String,
    lote: json['lote'] as String,
    surcoInicial: (json['surco_inicial'] as num?)?.toInt(),
    surcoFinal: (json['surco_final'] as num?)?.toInt(),
    nombreCultivoId: (json['nombre_cultivo_id'] as num).toInt(),
    nombreCultivo: json['nombre_cultivo'] as String,
    variedadId: (json['variedad_id'] as num).toInt(),
    variedad: json['variedad'] as String,
    sueloId: (json['suelo_id'] as num).toInt(),
    suelo: json['suelo'] as String,
    etapaId: (json['etapa_id'] as num).toInt(),
    etapa: json['etapa'] as String,
    edadMeses: (json['edad_meses'] as num).toInt(),
    observaciones: json['observaciones'] as String?,
    registrado: DateTime.parse(json['created_at'] as String),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'finca_id': fincaId,
    'finca_nombre': fincaNombre,
    'lote': lote,
    'surco_inicial': surcoInicial,
    'surco_final': surcoFinal,
    'nombre_cultivo_id': nombreCultivoId,
    'nombre_cultivo': nombreCultivo,
    'variedad_id': variedadId,
    'variedad': variedad,
    'suelo_id': sueloId,
    'suelo': suelo,
    'etapa_id': etapaId,
    'etapa': etapa,
    'edad_meses': edadMeses,
    'observaciones': observaciones,
    'created_at': registrado.toUtc().toIso8601String(),
  };

  final String id, fincaId, fincaNombre, lote;
  final int? surcoInicial, surcoFinal;
  final int nombreCultivoId, variedadId, sueloId, etapaId, edadMeses;
  final String nombreCultivo, variedad, suelo, etapa;
  final String? observaciones;
  final DateTime registrado;

  /// «Surcos 10 a 14», «Surco 4» o «Surco: No Disponible» (HU_NTP_12 2.2 y A1).
  String get surcos {
    if (surcoInicial == null || surcoFinal == null) {
      return 'Surco: No Disponible';
    }
    if (surcoInicial == surcoFinal) return 'Surco $surcoInicial';
    return 'Surcos $surcoInicial a $surcoFinal';
  }

  /// «Lote 3 · Surcos 10 a 14».
  String get titulo => 'Lote $lote · $surcos';

  String get lineaCultivo => '$nombreCultivo · Variedad $variedad';

  /// «Suelo franco arcilloso · 36 meses · Floración».
  String get lineaEstado {
    final tipo = suelo == 'No lo sé'
        ? 'Suelo: no lo sé'
        : 'Suelo ${suelo.toLowerCase()}';
    return '$tipo · ${_plural(edadMeses, 'mes', 'meses')} · $etapa';
  }

  String get registradoEl => 'Registrado el ${fechaCorta(registrado)}';
}

class FincaDatos {
  const FincaDatos({
    required this.nombre,
    required this.ubicacion,
    this.descripcion,
  });

  final String nombre, ubicacion;
  final String? descripcion;

  Map<String, Object?> toJson() => {
    'nombre': nombre,
    'ubicacion': ubicacion,
    'descripcion': descripcion,
  };
}

class CultivoDatos {
  const CultivoDatos({
    required this.fincaId,
    required this.lote,
    required this.surcoInicial,
    required this.surcoFinal,
    required this.nombreCultivoId,
    required this.variedadId,
    required this.sueloId,
    required this.etapaId,
    required this.edadMeses,
    required this.observaciones,
  });

  final String? fincaId;
  final String lote;
  final int? surcoInicial,
      surcoFinal,
      nombreCultivoId,
      variedadId,
      sueloId,
      etapaId,
      edadMeses;
  final String? observaciones;

  Map<String, Object?> toJson() => {
    'finca_id': fincaId,
    'lote': lote,
    'surco_inicial': surcoInicial,
    'surco_final': surcoFinal,
    'nombre_cultivo_id': nombreCultivoId,
    'variedad_id': variedadId,
    'suelo_id': sueloId,
    'etapa_id': etapaId,
    'edad_meses': edadMeses,
    'observaciones': observaciones,
  };
}

/// Un error con el texto que se le muestra a la persona.
class FincasFailure implements Exception {
  const FincasFailure(
    this.message, {
    this.field,
    this.offline = false,
    this.status,
  });

  final String message;
  final String? field;
  final bool offline;
  final int? status;

  @override
  String toString() => message;
}

/// Lo que se muestra en una lista: del servidor o, sin señal, de la copia del teléfono.
class Cargado<T> {
  const Cargado(this.data, {this.message, this.offline = false});

  final T data;
  final String? message;
  final bool offline;
}

/// Respuesta de guardar: el mensaje de éxito y el registro guardado.
class Guardado<T> {
  const Guardado(this.message, this.data);

  final String message;
  final T data;
}
