import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../ui/np.dart';
import '../auth/view/registration_help.dart';
import '../fincas/view/fincas_widgets.dart';
import '../session/data/session_models.dart';
import 'app_codigos_page.dart';
import 'security_repository.dart';

/// M-20 y M-20s Mi perfil, solo la parte de seguridad de esta entrega (HU_NTP_05 A3 y A5):
/// celular comprobado por SMS y verificación en dos pasos.
class MiPerfilPage extends StatefulWidget {
  const MiPerfilPage({super.key, required this.repository, required this.user});

  final SecurityRepository repository;
  final SessionUser user;

  @override
  State<MiPerfilPage> createState() => _MiPerfilPageState();
}

class _MiPerfilPageState extends State<MiPerfilPage> {
  final celular = TextEditingController();
  final codigo = TextEditingController();
  final errorKey = GlobalKey();
  Seguridad? estado;
  String? ok, error, campoError, enviado;
  int espera = 0;
  Timer? timer;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    cargar();
  }

  @override
  void dispose() {
    timer?.cancel();
    celular.dispose();
    codigo.dispose();
    super.dispose();
  }

  Future<void> cargar() async {
    try {
      final s = await widget.repository.estado();
      if (mounted) setState(() => estado = s);
    } on PerfilFailure catch (f) {
      if (mounted) setState(() => error = f.message);
    }
  }

  void contar(int segundos) {
    timer?.cancel();
    setState(() => espera = segundos);
    timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted || espera <= 1) {
        t.cancel();
        if (mounted) setState(() => espera = 0);
        return;
      }
      setState(() => espera -= 1);
    });
  }

  Future<void> enviarCodigo() async {
    setState(() {
      ok = null;
      error = null;
      campoError = null;
    });
    if (celular.text.replaceAll(RegExp(r'\D'), '').length < 10) {
      setState(() => campoError = PerfilTexts.celularMal);
      return;
    }
    try {
      final (mensaje, segundos) = await widget.repository.enviarCodigo(celular.text);
      if (!mounted) return;
      setState(() => enviado = mensaje);
      contar(segundos);
    } on PerfilFailure catch (f) {
      if (!mounted) return;
      setState(() => campoError = f.message);
      if (f.retryAfter != null) contar(f.retryAfter!);
    }
  }

  Future<void> guardarCelular() async {
    setState(() {
      ok = null;
      error = null;
      campoError = null;
    });
    if (!RegExp(r'^\d{6}$').hasMatch(codigo.text.trim())) {
      setState(() => campoError = PerfilTexts.codigoFalta);
      return;
    }
    setState(() => busy = true);
    try {
      final s = await widget.repository.verificarCelular(celular.text, codigo.text.trim());
      if (!mounted) return;
      setState(() {
        estado = s;
        ok = s.message ?? PerfilTexts.ok;
        enviado = null;
        celular.clear();
        codigo.clear();
      });
      reveal(errorKey);
    } on PerfilFailure catch (f) {
      if (mounted) setState(() => campoError = f.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> cambiarDosPasos(bool activo) async {
    if (busy) return;
    setState(() {
      busy = true;
      ok = null;
      error = null;
    });
    try {
      final s = await widget.repository.dosPasos(activo);
      if (mounted) {
        setState(() {
          estado = s;
          ok = s.message ?? PerfilTexts.ok;
        });
      }
    } on PerfilFailure catch (f) {
      if (mounted) setState(() => error = f.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
    reveal(errorKey);
  }

  Future<void> abrirApp() async {
    final mensaje = await Navigator.of(context).push<String>(
      MaterialPageRoute(builder: (_) => AppCodigosPage(repository: widget.repository)),
    );
    if (!mounted) return;
    if (mensaje != null) setState(() => ok = mensaje);
    await cargar();
  }

  Widget fila(IconData icon, String titulo, String detalle, {bool listo = false, VoidCallback? onTap, Key? key}) =>
      InkWell(
        key: key,
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          child: Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: const BoxDecoration(color: Np.enves, shape: BoxShape.circle),
                child: Icon(icon, color: Np.hojaOsc, size: 24),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [Text(titulo, style: npItemTitle), Text(detalle, style: npItemText)],
                ),
              ),
              if (listo)
                Container(
                  padding: const EdgeInsets.fromLTRB(8, 4, 12, 4),
                  decoration: BoxDecoration(color: Np.brote, borderRadius: BorderRadius.circular(16)),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(NpIcons.checkCircle, color: Np.hojaOsc, size: 18),
                      SizedBox(width: 6),
                      Text('Listo', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Np.hojaOsc)),
                    ],
                  ),
                )
              else if (onTap != null)
                const Icon(NpIcons.chevronRight, color: Np.uva, size: 24),
            ],
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final s = estado;
    final rol = widget.user.isSupervisor ? 'Supervisor' : 'Agricultor';
    return Scaffold(
      backgroundColor: Np.papel,
      body: SafeArea(
        child: ListView(
          key: const Key('perfil-list'),
          padding: EdgeInsets.zero,
          children: [
            const NpBackBar(label: 'Menú'),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Semantics(header: true, child: const Text('Mi perfil', style: npTitle)),
                  const SizedBox(height: 12),
                  const Text('Aquí ve sus datos y protege su cuenta con un código al iniciar sesión.', style: npLead),
                  const SizedBox(height: 20),
                  KeyedSubtree(
                    key: errorKey,
                    child: Column(
                      children: [
                        if (ok != null) ...[
                          NpNote(kind: NoteKind.ok, icon: NpIcons.checkCircle, text: ok!),
                          const SizedBox(height: 20),
                        ],
                        if (error != null) ...[
                          NpNote(kind: NoteKind.red, icon: NpIcons.error, text: error!),
                          const SizedBox(height: 20),
                        ],
                      ],
                    ),
                  ),
                  Text('Rol', style: npSmall),
                  Text(rol, style: npLabel),
                  const SizedBox(height: 8),
                  Text('Nombre completo', style: npSmall),
                  Text(widget.user.fullName, style: npLabel),
                  const SizedBox(height: 20),
                  NpField(
                    key: const Key('perfil-celular'),
                    label: 'Celular (opcional)',
                    controller: celular,
                    keyboardType: TextInputType.phone,
                    maxLength: 16,
                    hint: s?.celular != null
                        ? 'Celular comprobado: terminado en ${s!.celular}. Antes de guardar otro le enviaremos un código por SMS.'
                        : 'Antes de guardarlo le enviaremos un código por SMS para comprobar que es suyo.',
                    help: const RegistrationHelp(
                      title: 'Celular',
                      purpose: 'Recibir avisos y códigos por mensaje de texto.',
                      accepts: 'Un número de celular de 10 dígitos. Es opcional.',
                      example: '300 123 4567',
                    ),
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton.icon(
                    key: const Key('perfil-enviar-sms'),
                    style: npOutline(),
                    onPressed: espera > 0 ? null : enviarCodigo,
                    icon: const Icon(NpIcons.sms, size: 24),
                    label: Text(espera > 0 ? 'Enviar código por SMS ($espera s)' : 'Enviar código por SMS'),
                  ),
                  if (enviado != null) ...[
                    const SizedBox(height: 12),
                    NpNote(kind: NoteKind.sky, icon: NpIcons.send, text: enviado!),
                  ],
                  const SizedBox(height: 20),
                  NpField(
                    key: const Key('perfil-codigo'),
                    label: 'Código que le llegó por SMS',
                    controller: codigo,
                    keyboardType: TextInputType.number,
                    inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                    maxLength: 6,
                    error: campoError,
                    hint: 'Los 6 números del mensaje de texto que le enviamos.',
                    help: const RegistrationHelp(
                      title: 'Código que le llegó por SMS',
                      purpose: 'Comprobar que el celular es suyo.',
                      accepts: 'Los 6 números del mensaje de texto que le enviamos.',
                      example: '305871',
                    ),
                  ),
                  const SizedBox(height: 20),
                  FilledButton(
                    key: const Key('perfil-guardar'),
                    style: npPrimary(),
                    onPressed: busy ? null : guardarCelular,
                    child: const Text('Guardar cambios'),
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton(
                    style: npOutline(),
                    onPressed: () => Navigator.of(context).maybePop(),
                    child: const Text('Cancelar'),
                  ),
                  const SizedBox(height: 32),
                  Semantics(header: true, child: const Text('Verificación en dos pasos', style: npH2)),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      const Expanded(
                        child: Text(
                          'Pedir un código cada vez que inicie sesión',
                          style: TextStyle(fontSize: 18, height: 1.35, color: Np.uva),
                        ),
                      ),
                      if (s?.siempreActiva ?? false)
                        const Row(
                          children: [
                            Icon(NpIcons.lock, color: Np.hojaOsc, size: 20),
                            SizedBox(width: 6),
                            Text('Siempre activa', style: TextStyle(fontWeight: FontWeight.w700, color: Np.hojaOsc)),
                          ],
                        )
                      else
                        Semantics(
                          label: 'Pedir un código cada vez que inicie sesión',
                          child: Switch(
                            key: const Key('perfil-dos-pasos'),
                            value: s?.dosPasos ?? false,
                            activeTrackColor: Np.hoja,
                            onChanged: s == null || busy ? null : cambiarDosPasos,
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Protege su cuenta si alguien conoce su contraseña. El código le llega al correo, por SMS o lo muestra una app de códigos, como usted elija.',
                    style: npSmall,
                  ),
                  const SizedBox(height: 16),
                  if (s != null)
                    NpList(
                      children: [
                        fila(NpIcons.mail, 'Correo', s.correo ? 'Configurado' : 'Sin correo registrado', listo: s.correo),
                        fila(
                          NpIcons.sms,
                          'Mensaje de texto (SMS)',
                          s.celular != null ? 'Celular terminado en ${s.celular}' : 'Sin celular comprobado',
                          listo: s.celular != null,
                        ),
                        fila(
                          NpIcons.phonelinkLock,
                          'App de códigos',
                          s.appCodigos ? 'Configurada' : 'Sirve sin correo ni celular. Toque para configurarla.',
                          listo: s.appCodigos,
                          onTap: abrirApp,
                          key: const Key('perfil-app-codigos'),
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
