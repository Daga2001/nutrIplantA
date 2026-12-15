import 'package:material_ui/material_ui.dart';

import '../../ui/np.dart';
import '../auth/view/registration_help.dart';
import '../fincas/view/fincas_widgets.dart';
import 'recovery_repository.dart';

/// HU_NTP_03 en la app: M-03 «Recuperar el acceso». El código del administrador
/// (A2 a A4, M-03e) queda para después: aquí solo se dice a quién escribirle.
class RecuperarPage extends StatefulWidget {
  const RecuperarPage({super.key, required this.repository});

  final RecoveryRepository repository;

  @override
  State<RecuperarPage> createState() => _RecuperarPageState();
}

class _RecuperarPageState extends State<RecuperarPage> {
  final identifier = TextEditingController();
  String? fieldError, problem;
  bool busy = false;

  @override
  void dispose() {
    identifier.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    if (busy) return;
    FocusManager.instance.primaryFocus?.unfocus();
    final typed = identifier.text.trim();
    final error = checkIdentifier(typed);
    setState(() {
      fieldError = error;
      problem = null;
    });
    if (error != null) return;
    setState(() => busy = true);
    try {
      final message = await widget.repository.requestLink(typed);
      if (!mounted) return;
      await Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => EnlaceEnviadoPage(repository: widget.repository, identifier: typed, message: message),
        ),
      );
    } on RecoveryFailure catch (f) {
      if (!mounted) return;
      setState(() => f.field ? fieldError = f.message : problem = f.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: Np.papel,
    body: SafeArea(
      child: ListView(
        key: const Key('recuperar-list'),
        padding: EdgeInsets.zero,
        children: [
          const NpBackBar(label: 'Atrás'),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Semantics(header: true, child: const Text('Recuperar el acceso', style: npTitle)),
                const SizedBox(height: 12),
                const Text(
                  'Si olvidó su contraseña, puede crear una nueva. Cómo hacerlo depende de si registró un correo.',
                  style: npLead,
                ),
                const SizedBox(height: 24),
                Semantics(header: true, child: const Text('Si registró un correo', style: npH2)),
                const SizedBox(height: 8),
                const Text(
                  'Le enviamos al correo de su cuenta un enlace para crear una contraseña nueva.',
                  style: TextStyle(fontSize: 18, height: 1.5, color: Np.uva),
                ),
                const SizedBox(height: 16),
                if (problem != null) ...[
                  NpNote(kind: NoteKind.red, icon: NpIcons.error, text: problem!),
                  const SizedBox(height: 16),
                ],
                NpField(
                  key: const Key('recuperar-identificador'),
                  label: 'Usuario o correo',
                  controller: identifier,
                  maxLength: 100,
                  keyboardType: TextInputType.emailAddress,
                  autofillHints: const [AutofillHints.username],
                  error: fieldError,
                  help: const RegistrationHelp(
                    title: 'Usuario o correo',
                    purpose: 'Encontrar su cuenta para enviarle el enlace.',
                    accepts: 'Su nombre de usuario o el correo que registró.',
                    example: 'carlos.ramirez',
                  ),
                ),
                const SizedBox(height: 16),
                FilledButton(
                  key: const Key('recuperar-enviar'),
                  style: npPrimary(),
                  onPressed: busy ? null : submit,
                  child: const Text('Enviar enlace al correo'),
                ),
                const SizedBox(height: 32),
                Semantics(header: true, child: const Text('Si no registró un correo', style: npH2)),
                const SizedBox(height: 8),
                const Text(
                  'Un administrador de NutrI-PlantA le ayuda. Escríbale un correo. Puede enviarlo desde el correo de un familiar o de un conocido.',
                  style: TextStyle(fontSize: 18, height: 1.5, color: Np.uva),
                ),
                const SizedBox(height: 16),
                const Text('Escriba a:', style: npLabel),
                const SelectableText(
                  'oitel@correounivalle.edu.co',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Np.uva),
                ),
                const SizedBox(height: 6),
                const Row(
                  children: [
                    Icon(NpIcons.schedule, size: 20, color: Np.uva2),
                    SizedBox(width: 8),
                    Expanded(child: Text('Correo provisional, por definir', style: npSmall)),
                  ],
                ),
                const SizedBox(height: 16),
                const Text('En el correo escriba:', style: npLabel),
                const SizedBox(height: 6),
                for (final line in const [
                  'Su nombre completo.',
                  'Su nombre de usuario.',
                  'El nombre de la finca y el de su supervisor, si ya tiene.',
                ])
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text('•  $line', style: const TextStyle(fontSize: 18, height: 1.5, color: Np.uva)),
                  ),
                const SizedBox(height: 8),
                const Text(
                  'El administrador revisa los datos y le responde a ese mismo correo.',
                  style: TextStyle(fontSize: 18, height: 1.5, color: Np.uva),
                ),
                const SizedBox(height: 24),
                OutlinedButton(
                  style: npOutline(),
                  onPressed: () => Navigator.of(context).maybePop(),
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

/// M-03b «Revise su correo».
class EnlaceEnviadoPage extends StatefulWidget {
  const EnlaceEnviadoPage({super.key, required this.repository, required this.identifier, required this.message});

  final RecoveryRepository repository;
  final String identifier, message;

  @override
  State<EnlaceEnviadoPage> createState() => _EnlaceEnviadoPageState();
}

class _EnlaceEnviadoPageState extends State<EnlaceEnviadoPage> {
  late String message = widget.message;
  String? problem;
  bool busy = false;

  Future<void> resend() async {
    if (busy) return;
    setState(() {
      busy = true;
      problem = null;
    });
    try {
      final again = await widget.repository.requestLink(widget.identifier);
      if (mounted) setState(() => message = again);
    } on RecoveryFailure catch (f) {
      if (mounted) setState(() => problem = f.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: Np.papel,
    body: SafeArea(
      child: ListView(
        padding: EdgeInsets.zero,
        children: [
          const NpBackBar(label: 'Atrás'),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Center(
                  child: Container(
                    width: 72,
                    height: 72,
                    decoration: const BoxDecoration(color: Np.enves, shape: BoxShape.circle),
                    child: const Icon(NpIcons.markEmailRead, size: 36, color: Np.hojaOsc),
                  ),
                ),
                const SizedBox(height: 16),
                Semantics(
                  header: true,
                  child: const Text('Revise su correo', style: npTitle, textAlign: TextAlign.center),
                ),
                const SizedBox(height: 12),
                Semantics(
                  liveRegion: true,
                  child: Text(message, style: npLead, textAlign: TextAlign.center),
                ),
                const SizedBox(height: 20),
                if (problem != null) ...[
                  NpNote(kind: NoteKind.red, icon: NpIcons.error, text: problem!),
                  const SizedBox(height: 16),
                ],
                const NpNote(
                  kind: NoteKind.sky,
                  icon: NpIcons.info,
                  text:
                      'El enlace sirve una sola vez y vence en 30 minutos. Si no lo ve, busque en la carpeta de correo no deseado.',
                ),
                const SizedBox(height: 24),
                FilledButton(
                  key: const Key('enviado-volver'),
                  style: npPrimary(),
                  onPressed: () => Navigator.of(context).popUntil((route) => route.isFirst),
                  child: const Text('Volver a iniciar sesión'),
                ),
                const SizedBox(height: 12),
                OutlinedButton(
                  key: const Key('enviado-otro'),
                  style: npOutline(),
                  onPressed: busy ? null : resend,
                  child: const Text('Enviar otro enlace'),
                ),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}
