import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../../auth/view/registration_help.dart';
import '../data/session_models.dart';
import '../session_controller.dart';
import 'second_step_page.dart';

/// HU_NTP_02 en la app: M-01 Inicio de sesión, M-01b Datos incorrectos y
/// M-01c Bloqueo de 15 minutos. El segundo paso (M-01d) es otra pantalla.
class LoginPage extends StatefulWidget {
  const LoginPage({
    super.key,
    required this.session,
    required this.onRegister,
    required this.onForgotPassword,
  });

  final SessionController session;
  final VoidCallback onRegister;
  final VoidCallback onForgotPassword;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

/// «9:47 a. m.», como en M-01c.
String formatRetryTime(DateTime moment) {
  final local = moment.toLocal();
  final hour = local.hour % 12 == 0 ? 12 : local.hour % 12;
  final minute = local.minute.toString().padLeft(2, '0');
  return '$hour:$minute ${local.hour < 12 ? 'a. m.' : 'p. m.'}';
}

class _LoginPageState extends State<LoginPage> {
  final identifier = TextEditingController();
  final password = TextEditingController();
  bool remember = false;
  bool busy = false;
  String? identifierError;
  SessionFailure? failure;

  @override
  void dispose() {
    identifier.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    if (busy) return;
    FocusManager.instance.primaryFocus?.unfocus();
    final typed = identifier.text.trim();
    setState(() {
      identifierError = null;
      failure = null;
      widget.session.farewell = null;
    });
    if (typed.isEmpty || password.text.isEmpty) {
      setState(
        () => failure = const SessionFailure('missing', SessionTexts.missing),
      );
      return;
    }
    if (typed.contains('@') &&
        (typed.length > 100 ||
            !RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(typed))) {
      setState(() => identifierError = SessionTexts.emailFormat);
      return;
    }
    setState(() => busy = true);
    try {
      final result = await widget.session.repository.login(
        typed,
        password.text,
        remember,
      );
      if (!mounted) return;
      password.clear();
      if (result is SecondStepRequired) {
        await Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) =>
                SecondStepPage(session: widget.session, challenge: result),
          ),
        );
      } else {
        await widget.session.complete(result as Authenticated);
      }
    } on SessionFailure catch (error) {
      if (!mounted) return;
      setState(() {
        if (error.code == 'email_format') {
          identifierError = error.message;
        } else {
          failure = error;
        }
      });
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Widget? notice() {
    final f = failure;
    final farewell = widget.session.farewell;
    if (f == null) {
      return farewell == null
          ? null
          : farewell == SessionTexts.expired
          ? NpNote(kind: NoteKind.sky, icon: NpIcons.schedule, text: farewell)
          : NpNote(kind: NoteKind.ok, icon: NpIcons.checkCircle, text: farewell);
    }
    return switch (f.code) {
      'invalid_credentials' => NpNote(
        kind: NoteKind.red,
        icon: NpIcons.error,
        text: f.message,
        detail: [SessionTexts.invalidDetail, ?f.hint],
      ),
      'login_locked' => NpNote(
        kind: NoteKind.red,
        icon: NpIcons.lockClock,
        text: f.message,
      ),
      'account_pending' => NpNote(
        kind: NoteKind.sky,
        icon: NpIcons.hourglass,
        text: f.message,
        detail: [?f.note],
      ),
      _ => NpNote(kind: NoteKind.red, icon: NpIcons.error, text: f.message),
    };
  }

  @override
  Widget build(BuildContext context) {
    final locked = failure?.code == 'login_locked';
    final top = notice();
    return Scaffold(
      backgroundColor: Np.papel,
      body: SafeArea(
        child: AutofillGroup(
          child: ListView(
            key: const Key('login-list'),
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
            children: [
              const NpBrand(),
              const SizedBox(height: 24),
              const Text('Iniciar sesión', style: npTitle),
              const SizedBox(height: 12),
              const Text(
                'Use su usuario o su correo, y la contraseña que eligió al registrarse.',
                style: npLead,
              ),
              if (top != null) ...[const SizedBox(height: 20), top],
              const SizedBox(height: 20),
              NpField(
                label: 'Usuario o correo',
                controller: identifier,
                error: identifierError,
                maxLength: 100,
                keyboardType: TextInputType.emailAddress,
                autofillHints: const [AutofillHints.username],
                help: const RegistrationHelp(
                  title: 'Usuario o correo',
                  purpose: 'Saber quién es usted para entrar a su cuenta.',
                  accepts:
                      'El nombre de usuario que eligió al registrarse o, si lo registró, su correo electrónico.',
                  example: 'carlos.ramirez o carlos.ramirez@correo.com',
                ),
                hint:
                    'El usuario que eligió al registrarse, o su correo si lo registró.',
              ),
              const SizedBox(height: 20),
              NpField(
                label: 'Contraseña',
                controller: password,
                secret: true,
                maxLength: 64,
                autofillHints: const [AutofillHints.password],
                help: const RegistrationHelp(
                  title: 'Contraseña',
                  purpose: 'Proteger su cuenta para que nadie más entre.',
                  accepts:
                      'La contraseña que eligió al registrarse. Las mayúsculas y minúsculas cuentan.',
                  example: 'Uva-Isabella7',
                ),
                hint: 'Toque "Mostrar" si quiere ver lo que escribe.',
              ),
              if (locked) ...[
                const SizedBox(height: 20),
                if (failure!.retryAt != null)
                  Row(
                    children: [
                      Icon(NpIcons.schedule, color: Np.uva, size: 24),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Podrá intentar a las ${formatRetryTime(failure!.retryAt!)}',
                          style: npLabel,
                        ),
                      ),
                    ],
                  ),
                const SizedBox(height: 8),
                const Text(SessionTexts.lockedNext, style: npSmall),
                const SizedBox(height: 12),
                OutlinedButton(
                  onPressed: widget.onForgotPassword,
                  style: npOutline(),
                  child: const Text('Crear una contraseña nueva'),
                ),
              ],
              const SizedBox(height: 16),
              CheckboxListTile(
                value: remember,
                onChanged: (value) => setState(() => remember = value ?? false),
                contentPadding: EdgeInsets.zero,
                controlAffinity: ListTileControlAffinity.leading,
                title: const Text(
                  'Recordarme en este celular',
                  style: TextStyle(fontSize: 17),
                ),
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: busy ? null : submit,
                style: npPrimary(),
                child: Text(busy ? 'Entrando…' : 'Iniciar sesión'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: widget.onForgotPassword,
                style: npText(),
                child: const Text('¿Olvidó su contraseña?'),
              ),
              const SizedBox(height: 16),
              const Text(
                '¿Todavía no tiene cuenta?',
                textAlign: TextAlign.center,
                style: npLead,
              ),
              const SizedBox(height: 8),
              OutlinedButton(
                onPressed: widget.onRegister,
                style: npOutline(),
                child: const Text('Registrarme'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
