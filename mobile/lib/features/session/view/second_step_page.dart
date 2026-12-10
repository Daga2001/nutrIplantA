import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../../auth/view/registration_back_bar.dart';
import '../../auth/view/registration_help.dart';
import '../data/session_models.dart';
import '../session_controller.dart';

/// HU_NTP_02 A2: M-01d Segundo paso al iniciar sesión.
class SecondStepPage extends StatefulWidget {
  const SecondStepPage({
    super.key,
    required this.session,
    required this.challenge,
  });

  final SessionController session;
  final SecondStepRequired challenge;

  @override
  State<SecondStepPage> createState() => _SecondStepPageState();
}

const _labels = {
  SecondStepMethod.email: 'Correo electrónico',
  SecondStepMethod.sms: 'Mensaje de texto (SMS)',
  SecondStepMethod.totp: 'App de códigos',
};

String _detail(SecondStepOption option) => switch (option.method) {
  SecondStepMethod.email => option.destination ?? '',
  SecondStepMethod.sms => 'Celular terminado en ${option.destination ?? ''}',
  SecondStepMethod.totp => 'Google Authenticator u otra app gratuita',
};

class _SecondStepPageState extends State<SecondStepPage> {
  late SecondStepMethod method = widget.challenge.defaultMethod;
  final code = TextEditingController();
  final sent = <SecondStepMethod>{};
  ({bool ok, String text})? notice;
  int wait = 0;
  bool busy = false;
  Timer? timer;

  @override
  void dispose() {
    timer?.cancel();
    code.dispose();
    super.dispose();
  }

  void countdown(int seconds) {
    timer?.cancel();
    setState(() => wait = seconds);
    timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted) return t.cancel();
      setState(() => wait = wait > 0 ? wait - 1 : 0);
      if (wait == 0) t.cancel();
    });
  }

  void handle(SessionFailure failure) {
    if (failure.code == 'challenge_expired') {
      Navigator.of(context).pop();
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(failure.message)));
      return;
    }
    if (failure.code == 'resend_too_soon' && failure.retryAfter != null) {
      countdown(failure.retryAfter!);
    }
    setState(() => notice = (ok: false, text: failure.message));
  }

  Future<void> send() async {
    if (busy || method == SecondStepMethod.totp) return;
    setState(() {
      busy = true;
      notice = null;
    });
    try {
      final result = await widget.session.repository.sendCode(
        widget.challenge.challengeId,
        method,
      );
      if (!mounted) return;
      sent.add(method);
      setState(() => notice = (ok: true, text: result.message));
      countdown(result.resendAfter);
    } on SessionFailure catch (failure) {
      if (mounted) handle(failure);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> verify() async {
    if (busy || code.text.length != 6) return;
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      busy = true;
      notice = null;
    });
    try {
      final result = await widget.session.repository.verify(
        widget.challenge.challengeId,
        method,
        code.text,
      );
      if (!mounted) return;
      Navigator.of(context).popUntil((route) => route.isFirst);
      await widget.session.complete(result);
    } on SessionFailure catch (failure) {
      if (!mounted) return;
      code.clear();
      handle(failure);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Widget option(SecondStepOption item) {
    final on = item.method == method;
    return Semantics(
      checked: on,
      inMutuallyExclusiveGroup: true,
      child: InkWell(
        onTap: () => setState(() {
          method = item.method;
          notice = null;
          code.clear();
        }),
        borderRadius: BorderRadius.circular(16),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: BoxDecoration(
            color: on ? const Color(0xFFF1FAF4) : Colors.white,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: on ? Np.hoja : Np.linea, width: 2),
          ),
          child: Row(
            children: [
              Icon(
                on ? NpIcons.radioOn : NpIcons.radioOff,
                color: on ? Np.hoja : Np.uva2,
                size: 26,
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _labels[item.method]!,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        height: 1.5,
                      ),
                    ),
                    Text(
                      _detail(item),
                      style: const TextStyle(
                        fontSize: 16,
                        color: Np.uva2,
                        height: 1.5,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final codes = method != SecondStepMethod.totp;
    return Scaffold(
      backgroundColor: Np.papel,
      body: SafeArea(
        child: ListView(
          key: const Key('second-step-list'),
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 28),
          children: [
            RegistrationBackBar(onPressed: () => Navigator.of(context).pop()),
            const SizedBox(height: 8),
            const Text('Confirme que es usted', style: npTitle),
            const SizedBox(height: 12),
            const Text(
              'Para proteger su cuenta, escriba un código de 6 números.',
              style: npLead,
            ),
            const SizedBox(height: 20),
            const Row(
              children: [
                Flexible(
                  child: Text('¿Cómo quiere recibir el código?', style: npLabel),
                ),
                RegistrationHelp(
                  title: '¿Cómo quiere recibir el código?',
                  purpose: 'Elegir por dónde le llega el código para entrar.',
                  accepts:
                      'Correo, mensaje de texto o una app de códigos. Solo aparecen las formas que ya configuró en Mi perfil.',
                  example: 'App de códigos, si no tiene correo ni celular.',
                ),
              ],
            ),
            const SizedBox(height: 8),
            for (final item in widget.challenge.options) ...[
              option(item),
              const SizedBox(height: 10),
            ],
            const Text(
              'Solo aparecen las formas que usted configuró en Mi perfil. Si no tiene correo ni celular, use una app de códigos.',
              style: npSmall,
            ),
            if (codes && !sent.contains(method)) ...[
              const SizedBox(height: 16),
              OutlinedButton.icon(
                onPressed: busy ? null : send,
                style: npOutline(),
                icon: Icon(NpIcons.send),
                label: const Text('Enviar código'),
              ),
            ],
            // El aviso va junto al código, donde la persona está mirando.
            if (notice != null) ...[
              const SizedBox(height: 20),
              NpNote(
                kind: notice!.ok ? NoteKind.ok : NoteKind.red,
                icon: notice!.ok ? NpIcons.checkCircle : NpIcons.error,
                text: notice!.text,
              ),
            ],
            const SizedBox(height: 20),
            NpField(
              label: 'Código de verificación',
              controller: code,
              big: true,
              maxLength: 6,
              keyboardType: TextInputType.number,
              autofillHints: const [AutofillHints.oneTimeCode],
              onChanged: (value) {
                final digits = value.replaceAll(RegExp(r'\D'), '');
                if (digits != value) {
                  code.value = TextEditingValue(
                    text: digits,
                    selection: TextSelection.collapsed(offset: digits.length),
                  );
                }
                setState(() {});
              },
              help: const RegistrationHelp(
                title: 'Código de verificación',
                purpose: 'Confirmar que es usted quien está entrando.',
                accepts:
                    'Los 6 números que le llegaron o que muestra la app de códigos. Por correo o SMS vencen en 5 minutos; en la app cambian cada 30 segundos.',
                example: '482913',
              ),
              hint:
                  'Tiene 6 números. Si eligió la app de códigos, ábrala y copie el código que muestra para NutrI-PlantA.',
            ),
            const SizedBox(height: 20),
            FilledButton(
              onPressed: busy || code.text.length != 6 ? null : verify,
              style: npPrimary(),
              child: const Text('Verificar y entrar'),
            ),
            if (codes && sent.contains(method)) ...[
              const SizedBox(height: 8),
              TextButton(
                onPressed: busy || wait > 0 ? null : send,
                style: npText(),
                child: Text(
                  wait > 0 ? 'Reenviar código ($wait s)' : 'Reenviar código',
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
