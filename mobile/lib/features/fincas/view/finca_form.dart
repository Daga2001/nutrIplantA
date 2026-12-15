import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../../auth/view/registration_help.dart';
import '../data/fincas_models.dart';
import '../data/fincas_store.dart';
import 'fincas_widgets.dart';

/// Campos de la finca: M-09 Registrar finca y «Datos de la finca» en M-10.
class FincaFields extends StatelessWidget {
  const FincaFields({
    super.key,
    required this.nombre,
    required this.ubicacion,
    required this.descripcion,
    this.nombreError,
    this.nombreKey,
  });

  final TextEditingController nombre, ubicacion, descripcion;
  final String? nombreError;

  /// Para llevar a la vista el campo cuando tiene un error.
  final GlobalKey? nombreKey;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      KeyedSubtree(
        key: nombreKey,
        child: NpField(
          key: const Key('finca-nombre'),
          label: 'Nombre de la finca',
          controller: nombre,
          maxLength: 100,
          error: nombreError,
          // El nombre es único en todo el sistema (decisión de David, 5 dic. 2026).
          hint: 'No puede repetir el nombre de otra finca.',
          help: const RegistrationHelp(
            title: 'Nombre de la finca',
            purpose: 'Reconocer la finca en la app.',
            accepts: 'Un nombre que no tenga ninguna otra finca.',
            example: 'Finca El Recreo',
          ),
        ),
      ),
      const SizedBox(height: 20),
      NpField(
        key: const Key('finca-ubicacion'),
        label: 'Ubicación',
        controller: ubicacion,
        maxLength: 200,
        hint: 'Vereda y municipio.',
        help: const RegistrationHelp(
          title: 'Ubicación',
          purpose: 'Saber dónde queda la finca.',
          accepts: 'La vereda y el municipio, escritos.',
          example: 'Vereda El Lucero, Roldanillo',
        ),
      ),
      const SizedBox(height: 20),
      NpField(
        key: const Key('finca-descripcion'),
        label: 'Descripción (opcional)',
        controller: descripcion,
        maxLength: 500,
        multiline: true,
        hint: 'Algo que ayude a reconocer la finca. Puede dejarlo vacío.',
        help: const RegistrationHelp(
          title: 'Descripción',
          purpose: 'Anotar algo que ayude a reconocer la finca.',
          accepts: 'Texto libre. Es opcional.',
          example: 'Finca familiar con 4 lotes.',
        ),
      ),
    ],
  );
}

/// Revisa en el teléfono lo mismo que revisa el servidor, para avisar antes de enviar.
(String?, String?) validarFinca(FincaDatos datos) {
  if (datos.nombre.isEmpty || datos.ubicacion.isEmpty) {
    return (FincasTexts.obligatorios, null);
  }
  if (datos.nombre.length < 3 || datos.nombre.length > 100) {
    return (null, FincasTexts.nombreLargo);
  }
  return (null, null);
}

FincaDatos leerFinca(
  TextEditingController n,
  TextEditingController u,
  TextEditingController d,
) {
  final descripcion = d.text.trim();
  return FincaDatos(
    nombre: n.text.trim(),
    ubicacion: u.text.trim(),
    descripcion: descripcion.isEmpty ? null : descripcion,
  );
}

/// M-09 Registrar finca (HU_NTP_07). Al guardar vuelve a Mis fincas con el mensaje.
class RegistrarFincaPage extends StatefulWidget {
  const RegistrarFincaPage({super.key, required this.store});

  final FincasStore store;

  @override
  State<RegistrarFincaPage> createState() => _RegistrarFincaPageState();
}

class _RegistrarFincaPageState extends State<RegistrarFincaPage> {
  final nombre = TextEditingController();
  final ubicacion = TextEditingController();
  final descripcion = TextEditingController();
  String? error, nombreError;
  final errorKey = GlobalKey();
  final nombreKey = GlobalKey();

  void mostrarError() => reveal(error != null ? errorKey : nombreKey);
  bool busy = false;

  @override
  void dispose() {
    nombre.dispose();
    ubicacion.dispose();
    descripcion.dispose();
    super.dispose();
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
      final saved = await widget.store.registrar(datos);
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
        key: const Key('registrar-finca-list'),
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
                  child: const Text('Registrar finca', style: npTitle),
                ),
                const SizedBox(height: 12),
                const Text(
                  'Registre la finca para después agregar sus cultivos e invitar a los agricultores.',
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
                FincaFields(
                  nombre: nombre,
                  ubicacion: ubicacion,
                  descripcion: descripcion,
                  nombreError: nombreError,
                  nombreKey: nombreKey,
                ),
                const SizedBox(height: 24),
                FilledButton(
                  key: const Key('guardar-finca'),
                  style: npPrimary(),
                  onPressed: busy ? null : guardar,
                  child: const Text('Guardar'),
                ),
                const SizedBox(height: 12),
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
