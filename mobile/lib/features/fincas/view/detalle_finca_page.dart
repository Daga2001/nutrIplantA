import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../data/fincas_models.dart';
import '../data/fincas_store.dart';
import 'cultivo_form_page.dart';
import 'cultivos_page.dart';
import 'finca_form.dart';
import 'fincas_widgets.dart';

/// M-10 Detalle de finca (HU_NTP_08 A4) con el formulario «Datos de la finca»
/// (HU_NTP_09). Integrantes, Agricultores y Supervisores no están en esta entrega.
class DetalleFincaPage extends StatefulWidget {
  const DetalleFincaPage({super.key, required this.store, required this.finca});

  final FincasStore store;
  final Finca finca;

  @override
  State<DetalleFincaPage> createState() => _DetalleFincaPageState();
}

class _DetalleFincaPageState extends State<DetalleFincaPage> {
  late Finca finca = widget.finca;
  late final nombre = TextEditingController(text: finca.nombre);
  late final ubicacion = TextEditingController(text: finca.ubicacion);
  late final descripcion = TextEditingController(text: finca.descripcion ?? '');
  String? error, nombreError;
  final errorKey = GlobalKey();
  final nombreKey = GlobalKey();

  void mostrarError() => reveal(error != null ? errorKey : nombreKey);
  bool busy = false;

  @override
  void initState() {
    super.initState();
    refrescar();
  }

  @override
  void dispose() {
    nombre.dispose();
    ubicacion.dispose();
    descripcion.dispose();
    super.dispose();
  }

  /// Trae el número de cultivos al día (sin señal se queda con el que había).
  Future<void> refrescar() async {
    try {
      final fresca = await widget.store.detalle(finca.id);
      if (mounted) setState(() => finca = fresca);
    } on FincasFailure catch (failure) {
      if (mounted && !failure.offline) setState(() => error = failure.message);
    }
  }

  Future<void> abrir(Widget page) async {
    final message = await Navigator.of(context)
        .push<String>(MaterialPageRoute(builder: (_) => page));
    if (!mounted) return;
    if (message != null) showNpSnack(context, message);
    await refrescar();
  }

  Future<void> guardar() async {
    if (busy) return;
    final datos = leerFinca(nombre, ubicacion, descripcion);
    final (general, campo) = validarFinca(datos);
    setState(() {
      error = general;
      nombreError = campo;
    });
    if (general != null || campo != null) {
      mostrarError();
      return;
    }
    setState(() => busy = true);
    try {
      final saved = await widget.store.actualizar(finca.id, datos);
      // Como en el prototipo, vuelve a Mis fincas con el mensaje del numeral 4.
      if (mounted) Navigator.of(context).pop(saved.message);
    } on FincasFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        if (failure.field == 'nombre') {
          nombreError = failure.message;
        } else {
          error = failure.message;
        }
      });
      mostrarError();
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: Np.papel,
    body: SafeArea(
      child: ListView(
        key: const Key('detalle-finca-list'),
        padding: EdgeInsets.zero,
        children: [
          const NpBackBar(label: 'Mis fincas'),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Semantics(
                  header: true,
                  child: Text(finca.nombre, style: npTitle),
                ),
                const SizedBox(height: 4),
                Text(finca.ubicacion, style: npSmall),
                const SizedBox(height: 20),
                const Text(
                  'Aquí administra esta finca: sus cultivos, las personas que trabajan en ella y sus datos.',
                  style: npLead,
                ),
                const SizedBox(height: 20),
                if (error != null) ...[
                  NpNote(
                    key: errorKey,
                    kind: NoteKind.red,
                    icon: NpIcons.error,
                    text: error!,
                  ),
                  const SizedBox(height: 20),
                ],
                NpList(
                  children: [
                    InkWell(
                      key: const Key('ir-cultivos'),
                      onTap: () => abrir(
                        CultivosPage(store: widget.store, finca: finca),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 16,
                          vertical: 14,
                        ),
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(minHeight: 48),
                          child: Row(
                            children: [
                              Container(
                                width: 48,
                                height: 48,
                                decoration: const BoxDecoration(
                                  color: Np.enves,
                                  shape: BoxShape.circle,
                                ),
                                child: const Icon(
                                  NpIcons.grass,
                                  color: Np.hojaOsc,
                                  size: 24,
                                ),
                              ),
                              const SizedBox(width: 14),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    const Text('Cultivos', style: npItemTitle),
                                    Text(
                                      '${finca.cultivos} registrados',
                                      style: npItemText,
                                    ),
                                  ],
                                ),
                              ),
                              const Icon(
                                NpIcons.chevronRight,
                                color: Np.uva,
                                size: 24,
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 20),
                FilledButton.icon(
                  key: const Key('detalle-registrar-cultivo'),
                  style: npPrimary().copyWith(
                    backgroundColor: const WidgetStatePropertyAll(Np.brote),
                    foregroundColor: const WidgetStatePropertyAll(Np.hojaOsc),
                  ),
                  onPressed: () => abrir(
                    CultivoFormPage(store: widget.store, fincaId: finca.id),
                  ),
                  icon: const Icon(NpIcons.add, size: 24),
                  label: const Text('Registrar cultivo'),
                ),
                const SizedBox(height: 28),
                Semantics(
                  header: true,
                  child: const Text('Datos de la finca', style: npH2),
                ),
                const SizedBox(height: 20),
                FincaFields(
                  nombre: nombre,
                  ubicacion: ubicacion,
                  descripcion: descripcion,
                  nombreError: nombreError,
                  nombreKey: nombreKey,
                ),
                const SizedBox(height: 24),
                FilledButton(
                  key: const Key('guardar-cambios-finca'),
                  style: npPrimary(),
                  onPressed: busy ? null : guardar,
                  child: const Text('Guardar cambios'),
                ),
                const SizedBox(height: 12),
                // Numeral 2.5: descarta los cambios y vuelve a Mis fincas.
                OutlinedButton(
                  style: npOutline(),
                  onPressed: () => Navigator.of(context).pop(),
                  child: const Text('Cancelar'),
                ),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}
