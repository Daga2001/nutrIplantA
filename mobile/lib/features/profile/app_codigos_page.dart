import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../ui/np.dart';
import '../auth/view/registration_help.dart';
import '../fincas/view/fincas_widgets.dart';
import 'security_repository.dart';

/// M-20e Configurar la app de códigos (HU_NTP_05 A5).
class AppCodigosPage extends StatefulWidget {
  const AppCodigosPage({super.key, required this.repository});

  final SecurityRepository repository;

  @override
  State<AppCodigosPage> createState() => _AppCodigosPageState();
}

class _AppCodigosPageState extends State<AppCodigosPage> {
  final codigo = TextEditingController();
  AppCodigos? setup;
  String? error, copiado;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    widget.repository
        .iniciarApp()
        .then((value) {
          if (mounted) setState(() => setup = value);
        })
        .catchError((Object e) {
          if (mounted) setState(() => error = e is PerfilFailure ? e.message : PerfilTexts.fallo);
        });
  }

  @override
  void dispose() {
    codigo.dispose();
    super.dispose();
  }

  Future<void> activar() async {
    if (!RegExp(r'^\d{6}$').hasMatch(codigo.text)) {
      setState(() => error = PerfilTexts.appCodigoFalta);
      return;
    }
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final s = await widget.repository.activarApp(codigo.text);
      if (mounted) Navigator.of(context).pop(s.message ?? PerfilTexts.ok);
    } on PerfilFailure catch (f) {
      if (mounted) setState(() => error = f.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: Np.papel,
    body: SafeArea(
      child: ListView(
        key: const Key('app-codigos-list'),
        padding: EdgeInsets.zero,
        children: [
          const NpBackBar(label: 'Mi perfil'),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Semantics(header: true, child: const Text('Configurar la app de códigos', style: npTitle)),
                const SizedBox(height: 12),
                const Text(
                  'Una app de códigos muestra un número nuevo cada 30 segundos. Sirve para la verificación en dos pasos aunque no tenga correo ni señal. Es gratis.',
                  style: npLead,
                ),
                const SizedBox(height: 20),
                if (error != null) ...[
                  NpNote(kind: NoteKind.red, icon: NpIcons.error, text: error!),
                  const SizedBox(height: 20),
                ],
                const Text.rich(
                  TextSpan(
                    children: [
                      TextSpan(text: 'Instale '),
                      TextSpan(text: 'Google Authenticator', style: TextStyle(fontWeight: FontWeight.w700)),
                      TextSpan(
                        text:
                            ' u otra app de códigos desde la tienda de su celular. En esa app toque «Agregar» y luego «Escanear código QR». Escanee este código. Si usa la app en este mismo celular, toque «Copiar la clave» y péguela en la app.',
                      ),
                    ],
                  ),
                  style: TextStyle(fontSize: 18, height: 1.5, color: Np.uva),
                ),
                const SizedBox(height: 20),
                Center(
                  child: Container(
                    width: 220,
                    height: 220,
                    decoration: BoxDecoration(
                      color: Colors.white,
                      border: Border.all(color: Np.linea),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: setup == null
                        ? const Center(child: CircularProgressIndicator(color: Np.hoja))
                        : Image.memory(
                            Uint8List.fromList(setup!.qrPng),
                            filterQuality: FilterQuality.none,
                            semanticLabel: 'Código QR para agregar NutrI-PlantA a su app de códigos',
                          ),
                  ),
                ),
                const SizedBox(height: 12),
                if (setup != null)
                  Center(
                    child: SelectableText(
                      setup!.clave,
                      key: const Key('app-codigos-clave'),
                      style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, letterSpacing: 1),
                    ),
                  ),
                const SizedBox(height: 12),
                Center(
                  child: NpAct(
                    icon: NpIcons.contentCopy,
                    label: copiado ?? 'Copiar la clave',
                    onPressed: setup == null
                        ? null
                        : () async {
                            await Clipboard.setData(ClipboardData(text: setup!.clave.replaceAll(' ', '')));
                            if (mounted) setState(() => copiado = 'Clave copiada');
                          },
                  ),
                ),
                const SizedBox(height: 24),
                NpField(
                  key: const Key('app-codigos-codigo'),
                  label: 'Código de la app',
                  controller: codigo,
                  big: true,
                  keyboardType: TextInputType.number,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  maxLength: 6,
                  hint: 'Escriba los 6 números que muestra la app ahora.',
                  help: const RegistrationHelp(
                    title: 'Código de la app',
                    purpose: 'Comprobar que la app quedó bien configurada.',
                    accepts: 'Los 6 números que muestra la app para NutrI-PlantA. Cambian cada 30 segundos.',
                    example: '305 118',
                  ),
                ),
                const SizedBox(height: 24),
                FilledButton(
                  key: const Key('app-codigos-activar'),
                  style: npPrimary(),
                  onPressed: busy || setup == null ? null : activar,
                  child: const Text('Activar la app de códigos'),
                ),
                const SizedBox(height: 12),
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
