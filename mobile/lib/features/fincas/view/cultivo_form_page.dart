import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../../auth/view/registration_help.dart';
import '../data/fincas_models.dart';
import '../data/fincas_store.dart';
import 'fincas_widgets.dart';

/// M-12 Registrar cultivo (HU_NTP_11) y, con [cultivo], el mismo formulario
/// con los datos cargados para editarlo (HU_NTP_13 A1).
class CultivoFormPage extends StatefulWidget {
  const CultivoFormPage({
    super.key,
    required this.store,
    this.fincaId,
    this.cultivo,
  });

  final FincasStore store;

  /// Finca de la que se viene (HU_NTP_11 A3): el campo Finca ya viene con ella.
  final String? fincaId;
  final Cultivo? cultivo;

  @override
  State<CultivoFormPage> createState() => _CultivoFormPageState();
}

class _CultivoFormPageState extends State<CultivoFormPage> {
  late final Cultivo? actual = widget.cultivo;
  late String? fincaId = actual?.fincaId ?? widget.fincaId;
  late final lote = TextEditingController(text: actual?.lote ?? '');
  late final surcoInicial = TextEditingController(
    text: actual?.surcoInicial?.toString() ?? '',
  );
  late final surcoFinal = TextEditingController(
    text: actual?.surcoFinal?.toString() ?? '',
  );
  late final edad = TextEditingController(
    text: actual?.edadMeses.toString() ?? '',
  );
  late final observaciones = TextEditingController(
    text: actual?.observaciones ?? '',
  );
  late int? nombreCultivoId = actual?.nombreCultivoId;
  late int? variedadId = actual?.variedadId;
  late int? sueloId = actual?.sueloId;
  late int? etapaId = actual?.etapaId;

  List<Finca> fincas = const [];
  Catalogo? catalogo;
  String? error, surcosError, edadError, loadError;
  bool busy = false, loading = true;
  final errorKey = GlobalKey();
  final surcosKey = GlobalKey();
  final edadKey = GlobalKey();

  void mostrarError() => reveal(
    error != null ? errorKey : (surcosError != null ? surcosKey : edadKey),
  );

  bool get editando => actual != null;

  @override
  void initState() {
    super.initState();
    cargarListas();
  }

  @override
  void dispose() {
    for (final c in [lote, surcoInicial, surcoFinal, edad, observaciones]) {
      c.dispose();
    }
    super.dispose();
  }

  /// Las fincas del supervisor y las listas del servidor (o, sin señal, las guardadas).
  Future<void> cargarListas() async {
    try {
      final (misFincas, listas) = (
        await widget.store.misFincas(),
        await widget.store.catalogo(),
      );
      if (!mounted) return;
      setState(() {
        fincas = misFincas.data;
        catalogo = listas;
        // Si una lista tiene un solo valor (hoy: Uva Isabella, Isabella), ya viene elegido.
        if (listas.cultivos.length == 1) {
          nombreCultivoId ??= listas.cultivos.single.id;
        }
        if (listas.variedades.length == 1) {
          variedadId ??= listas.variedades.single.id;
        }
      });
    } on FincasFailure catch (failure) {
      if (mounted) setState(() => loadError = failure.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  int? numero(TextEditingController c) => int.tryParse(c.text.trim());

  /// Revisa en el teléfono lo mismo que el servidor, para avisar antes de enviar.
  bool validar() {
    String? general, surcos, edadMsg;
    final inicial = numero(surcoInicial), finalS = numero(surcoFinal);
    final faltan =
        [
          fincaId,
          nombreCultivoId,
          variedadId,
          sueloId,
          etapaId,
        ].contains(null) ||
        lote.text.trim().isEmpty ||
        edad.text.trim().isEmpty;
    if (faltan) {
      general = FincasTexts.obligatorios;
    } else if (numero(edad) == null || numero(edad)! < 0) {
      edadMsg = FincasTexts.edadInvalida;
    }
    if ((inicial == null) != (finalS == null)) {
      surcos = FincasTexts.surcosIncompletos;
    } else if (inicial != null && finalS! < inicial) {
      surcos = FincasTexts.surcoFinalMenor;
    }
    setState(() {
      error = general;
      surcosError = surcos;
      edadError = edadMsg;
    });
    if (general != null || surcos != null || edadMsg != null) mostrarError();
    return general == null && surcos == null && edadMsg == null;
  }

  Future<void> guardar() async {
    if (busy || !validar()) return;
    final obs = observaciones.text.trim();
    final datos = CultivoDatos(
      fincaId: fincaId,
      lote: lote.text.trim(),
      surcoInicial: numero(surcoInicial),
      surcoFinal: numero(surcoFinal),
      nombreCultivoId: nombreCultivoId,
      variedadId: variedadId,
      sueloId: sueloId,
      etapaId: etapaId,
      edadMeses: numero(edad),
      observaciones: obs.isEmpty ? null : obs,
    );
    setState(() => busy = true);
    try {
      final saved = editando
          ? await widget.store.actualizarCultivo(actual!.id, datos)
          : await widget.store.registrarCultivo(datos);
      if (mounted) Navigator.of(context).pop(saved.message);
    } on FincasFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        switch (failure.field) {
          case 'surcos':
            surcosError = failure.message;
          case 'edad_meses':
            edadError = failure.message;
          default:
            error = failure.message;
        }
      });
      mostrarError();
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  List<(int, String)> opciones(List<Opcion> lista) => [
    for (final o in lista) (o.id, o.nombre),
  ];

  @override
  Widget build(BuildContext context) {
    final listas = catalogo;
    return Scaffold(
      backgroundColor: Np.papel,
      body: SafeArea(
        child: ListView(
          key: const Key('cultivo-form-list'),
          padding: EdgeInsets.zero,
          children: [
            const NpBackBar(label: 'Atrás'),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Semantics(
                    header: true,
                    child: Text(
                      editando ? 'Editar cultivo' : 'Registrar cultivo',
                      style: npTitle,
                    ),
                  ),
                  const SizedBox(height: 12),
                  const Text(
                    'Un cultivo es lo que está sembrado en un lote de la finca. Regístrelo para que los agricultores puedan elegirlo al diagnosticar una hoja.',
                    style: npLead,
                  ),
                  const SizedBox(height: 20),
                  if (error != null || loadError != null) ...[
                    NpNote(
                      key: errorKey,
                      kind: NoteKind.red,
                      icon: NpIcons.error,
                      text: (error ?? loadError)!,
                    ),
                    const SizedBox(height: 20),
                  ],
                  if (loading)
                    const Center(
                      child: CircularProgressIndicator(color: Np.hoja),
                    )
                  else if (listas != null) ...[
                    NpSelect<String>(
                      key: const Key('cultivo-finca'),
                      label: 'Finca',
                      hint: 'Elija la finca',
                      value: fincaId,
                      items: [for (final f in fincas) (f.id, f.nombre)],
                      onChanged: (v) => setState(() => fincaId = v),
                      help: const RegistrationHelp(
                        title: 'Finca',
                        purpose:
                            'Indicar en qué finca está sembrado el cultivo.',
                        accepts: 'Una de sus fincas.',
                        example: 'Finca El Recreo',
                      ),
                    ),
                    const Padding(
                      padding: EdgeInsets.only(top: 8),
                      child: Text(
                        'La finca donde está sembrado el cultivo.',
                        style: npSmall,
                      ),
                    ),
                    const SizedBox(height: 20),
                    NpField(
                      key: const Key('cultivo-lote'),
                      label: 'Lote',
                      controller: lote,
                      maxLength: 50,
                      hint: 'El nombre o número del lote, como lo conocen en la finca.',
                      help: const RegistrationHelp(
                        title: 'Lote',
                        purpose: 'Ubicar el cultivo dentro de la finca.',
                        accepts: 'El nombre o el número del lote, como lo llaman en la finca.',
                        example: '6',
                      ),
                    ),
                    const SizedBox(height: 20),
                    _Surcos(
                      key: surcosKey,
                      inicial: surcoInicial,
                      finalS: surcoFinal,
                      error: surcosError,
                    ),
                    const SizedBox(height: 20),
                    NpSelect<int>(
                      key: const Key('cultivo-nombre'),
                      label: 'Nombre del cultivo',
                      hint: 'Elija el cultivo',
                      value: nombreCultivoId,
                      items: opciones(listas.cultivos),
                      onChanged: (v) => setState(() => nombreCultivoId = v),
                      help: const RegistrationHelp(
                        title: 'Nombre del cultivo',
                        purpose: 'Saber qué está sembrado.',
                        accepts: 'Por ahora solo Uva Isabella.',
                        example: 'Uva Isabella',
                      ),
                    ),
                    const _Help('Por ahora solo está Uva Isabella.'),
                    const SizedBox(height: 20),
                    NpSelect<int>(
                      key: const Key('cultivo-variedad'),
                      label: 'Variedad',
                      hint: 'Elija la variedad',
                      value: variedadId,
                      items: opciones(listas.variedades),
                      onChanged: (v) => setState(() => variedadId = v),
                      help: const RegistrationHelp(
                        title: 'Variedad',
                        purpose: 'Darle al análisis el contexto de la planta.',
                        accepts: 'Una variedad de la lista. La lista está pendiente de definir con los investigadores; por ahora solo Isabella.',
                        example: 'Isabella',
                      ),
                    ),
                    const _Help('La variedad de uva sembrada en este lote.'),
                    const SizedBox(height: 20),
                    NpSelect<int>(
                      key: const Key('cultivo-suelo'),
                      label: 'Tipo de suelo',
                      hint: 'Elija el tipo de suelo',
                      value: sueloId,
                      items: opciones(listas.suelos),
                      onChanged: (v) => setState(() => sueloId = v),
                      help: const RegistrationHelp(
                        title: 'Tipo de suelo',
                        purpose: 'Que el análisis y las recomendaciones tengan en cuenta el suelo.',
                        accepts: 'Un tipo de la lista, o «No lo sé». La lista está pendiente de definir con los investigadores.',
                        example: 'Franco',
                      ),
                    ),
                    const _Help(
                      'Elija el que más se parece al suelo del lote.',
                    ),
                    const SizedBox(height: 20),
                    KeyedSubtree(
                      key: edadKey,
                      child: NpField(
                        key: const Key('cultivo-edad'),
                        label: 'Edad del cultivo, en meses',
                        controller: edad,
                        error: edadError,
                        keyboardType: TextInputType.number,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                        ],
                        maxLength: 4,
                        hint: 'Meses desde la siembra. Escriba solo el número.',
                        help: const RegistrationHelp(
                          title: 'Edad del cultivo, en meses',
                          purpose: 'Saber qué tan joven es la planta, porque lo que necesita cambia con la edad.',
                          accepts: 'Solo un número entero de meses desde la siembra.',
                          example: '18',
                        ),
                      ),
                    ),
                    const SizedBox(height: 20),
                    NpSelect<int>(
                      key: const Key('cultivo-etapa'),
                      label: 'Etapa fenológica',
                      hint: 'Elija la etapa',
                      value: etapaId,
                      items: opciones(listas.etapas),
                      onChanged: (v) => setState(() => etapaId = v),
                      help: const RegistrationHelp(
                        title: 'Etapa fenológica',
                        purpose: 'Saber en qué momento está la planta, porque lo que necesita cambia en cada etapa.',
                        accepts: 'Una etapa de la lista. La lista está pendiente de definir con los investigadores.',
                        example: 'Floración',
                      ),
                    ),
                    const _Help(
                      'La etapa en la que está la planta ahora, por ejemplo brotación, floración o envero.',
                    ),
                    const SizedBox(height: 20),
                    NpField(
                      key: const Key('cultivo-observaciones'),
                      label: 'Observaciones (opcional)',
                      controller: observaciones,
                      maxLength: 500,
                      multiline: true,
                      hint: 'Cualquier dato que quiera recordar de este cultivo. Puede dejarlo vacío.',
                      help: const RegistrationHelp(
                        title: 'Observaciones',
                        purpose:
                            'Anotar algo que quiera recordar de este cultivo.',
                        accepts: 'Texto libre. Es opcional.',
                        example: 'Plantas de reposición en los surcos 1 a 3.',
                      ),
                    ),
                    const SizedBox(height: 20),
                    if (!editando)
                      const Text(
                        'La fecha de registro se guarda sola.',
                        style: npSmall,
                      ),
                    const SizedBox(height: 24),
                    FilledButton(
                      key: const Key('guardar-cultivo'),
                      style: npPrimary(),
                      onPressed: busy ? null : guardar,
                      child: Text(editando ? 'Guardar cambios' : 'Guardar'),
                    ),
                    const SizedBox(height: 12),
                    OutlinedButton(
                      style: npOutline(),
                      onPressed: () => Navigator.of(context).pop(),
                      child: const Text('Cancelar'),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Help extends StatelessWidget {
  const _Help(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 8),
    child: Text(text, style: npSmall),
  );
}

/// «Surcos que ocupa el cultivo (opcional)»: surco inicial y surco final (HU_NTP_11 A1).
class _Surcos extends StatelessWidget {
  const _Surcos({
    super.key,
    required this.inicial,
    required this.finalS,
    this.error,
  });

  final TextEditingController inicial, finalS;
  final String? error;

  Widget _numero(String label, TextEditingController c, Key key) => Expanded(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: npSmall.copyWith(fontWeight: FontWeight.w700, color: Np.uva),
        ),
        const SizedBox(height: 6),
        TextField(
          key: key,
          controller: c,
          keyboardType: TextInputType.number,
          inputFormatters: [
            FilteringTextInputFormatter.digitsOnly,
            LengthLimitingTextInputFormatter(6),
          ],
          style: const TextStyle(fontSize: 18, height: 1.5),
          decoration: InputDecoration(
            filled: true,
            fillColor: Colors.white,
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 16,
              vertical: 14,
            ),
            enabledBorder: OutlineInputBorder(
              borderRadius: BorderRadius.circular(12),
              borderSide: BorderSide(
                color: error != null ? Np.rojT : Np.borde,
                width: 2,
              ),
            ),
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          ),
        ),
      ],
    ),
  );

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      const Row(
        children: [
          Flexible(
            child: Text(
              'Surcos que ocupa el cultivo (opcional)',
              style: npLabel,
            ),
          ),
          RegistrationHelp(
            title: 'Surcos que ocupa el cultivo',
            purpose: 'Saber en qué parte del lote está sembrado este cultivo, para no confundirlo con otro cultivo del mismo lote.',
            accepts: 'Dos números: el primer surco y el último surco que ocupa el cultivo. Si ocupa un solo surco, escriba el mismo número en los dos. Es opcional.',
            example: 'Surco inicial 1 y surco final 8: el cultivo va del surco 1 al surco 8.',
          ),
        ],
      ),
      const SizedBox(height: 4),
      const Text(
        'Un surco es cada fila de plantas del lote. Escriba el primero y el último surco donde está este cultivo. Este dato es del cultivo: el surco y la planta de cada hoja los escribe el agricultor cuando diagnostica.',
        style: npSmall,
      ),
      const SizedBox(height: 12),
      Row(
        children: [
          _numero('Surco inicial', inicial, const Key('cultivo-surco-inicial')),
          const SizedBox(width: 12),
          _numero('Surco final', finalS, const Key('cultivo-surco-final')),
        ],
      ),
      if (error != null) FieldError(text: error!),
      const Padding(
        padding: EdgeInsets.only(top: 8),
        child: Text(
          'El surco final debe ser igual o mayor que el inicial. No puede repetir surcos que ya tenga otro cultivo del mismo lote.',
          style: npSmall,
        ),
      ),
    ],
  );
}
