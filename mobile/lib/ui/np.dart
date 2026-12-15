/// Piezas de interfaz compartidas, con los valores de np.css del prototipo
/// «NutrI-PlantA · Diseño mejorado v2» (Guía de estilo).
library;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../features/auth/view/registration_help.dart';

abstract final class Np {
  static const hoja = Color(0xFF0B6138);
  static const hojaOsc = Color(0xFF07472A);
  static const brote = Color(0xFFD3EEDC);
  static const enves = Color(0xFFEDF2EC);
  static const papel = Color(0xFFF5F7F2);
  static const uva = Color(0xFF1D1622);
  static const uva2 = Color(0xFF4A4152);
  static const borde = Color(0xFF6B6472);
  static const linea = Color(0xFFDCE2D9);
  static const rojT = Color(0xFFA3161A);
  static const rojC = Color(0xFFFDE6E4);
  static const cieT = Color(0xFF0F4C85);
  static const cieC = Color(0xFFDDEBF8);
  static const ambT = Color(0xFF7A4500);
  static const ambC = Color(0xFFFFE9BF);
}

abstract final class NpIcons {
  static const _f = 'MaterialSymbolsRounded';
  static const error = IconData(0xf8b6, fontFamily: _f);
  static const checkCircle = IconData(0xf0be, fontFamily: _f);
  static const lockClock = IconData(0xef57, fontFamily: _f);
  static const schedule = IconData(0xe8b5, fontFamily: _f);
  static const send = IconData(0xe163, fontFamily: _f);
  static const home = IconData(0xe88a, fontFamily: _f);
  static const menu = IconData(0xe5d2, fontFamily: _f);
  static const logout = IconData(0xe9ba, fontFamily: _f);
  static const hourglass = IconData(0xea5b, fontFamily: _f);
  static const mailUnread = IconData(0xf18a, fontFamily: _f);
  static const agriculture = IconData(0xea79, fontFamily: _f);
  static const chevronRight = IconData(0xe5cc, fontFamily: _f);
  static const arrowBack = IconData(0xe5c4, fontFamily: _f);
  static const visibility = IconData(0xe8f4, fontFamily: _f);
  static const visibilityOff = IconData(0xe8f5, fontFamily: _f);
  static const radioOn = IconData(0xe837, fontFamily: _f);
  static const radioOff = IconData(0xe836, fontFamily: _f);
  static const person = IconData(0xe7fd, fontFamily: _f);
  static const add = IconData(0xe145, fontFamily: _f);
  static const edit = IconData(0xe3c9, fontFamily: _f);
  static const delete = IconData(0xe872, fontFamily: _f);
  static const grass = IconData(0xf205, fontFamily: _f);
  static const expandMore = IconData(0xe5cf, fontFamily: _f);
  static const cloudOff = IconData(0xe2c1, fontFamily: _f);
  static const inbox = IconData(0xe156, fontFamily: _f);
  static const sms = IconData(0xe625, fontFamily: _f);
  static const mail = IconData(0xe158, fontFamily: _f);
  static const phonelinkLock = IconData(0xe0dc, fontFamily: _f);
  static const lock = IconData(0xe897, fontFamily: _f);
  static const contentCopy = IconData(0xe14d, fontFamily: _f);
  static const markEmailRead = IconData(0xf18c, fontFamily: _f);
  static const info = IconData(0xe88e, fontFamily: _f);
}

const npTitle = TextStyle(
  fontSize: 28,
  height: 1.2,
  fontWeight: FontWeight.w800,
  letterSpacing: -.28,
  color: Np.uva,
);
const npLead = TextStyle(fontSize: 18, color: Np.uva2, height: 1.5);
const npSmall = TextStyle(fontSize: 16, color: Np.uva2, height: 1.45);
const npLabel = TextStyle(
  fontSize: 17,
  fontWeight: FontWeight.w700,
  height: 1.5,
);

enum NoteKind { red, ok, sky, amber }

/// Aviso de color (.note del prototipo).
class NpNote extends StatelessWidget {
  const NpNote({
    super.key,
    required this.kind,
    required this.icon,
    required this.text,
    this.detail,
  });

  final NoteKind kind;
  final IconData icon;
  final String text;
  final List<String>? detail;

  @override
  Widget build(BuildContext context) {
    final (bg, fg) = switch (kind) {
      NoteKind.red => (Np.rojC, Np.rojT),
      NoteKind.ok => (Np.brote, Np.hojaOsc),
      NoteKind.sky => (Np.cieC, Np.cieT),
      NoteKind.amber => (Np.ambC, Np.ambT),
    };
    return Semantics(
      liveRegion: true,
      container: true,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, color: fg, size: 24, weight: 500, opticalSize: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    text,
                    style: TextStyle(
                      color: fg,
                      fontSize: 17,
                      height: 1.4,
                      fontWeight: kind == NoteKind.red
                          ? FontWeight.w700
                          : FontWeight.w400,
                    ),
                  ),
                  for (final line in detail ?? const <String>[])
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text(
                        line,
                        style: TextStyle(color: fg, fontSize: 16, height: 1.4),
                      ),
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

/// Campo con título, ayuda ⓘ y texto de ayuda visible debajo (HU_NTP_02 A5).
class NpField extends StatefulWidget {
  const NpField({
    super.key,
    required this.label,
    required this.controller,
    required this.help,
    this.hint,
    this.error,
    this.secret = false,
    this.keyboardType,
    this.maxLength,
    this.autofillHints,
    this.onChanged,
    this.big = false,
    this.inputFormatters,
    this.multiline = false,
  });

  final String label;
  final TextEditingController controller;
  final RegistrationHelp help;
  final String? hint, error;
  final bool secret, big;
  final TextInputType? keyboardType;
  final int? maxLength;
  final Iterable<String>? autofillHints;
  final ValueChanged<String>? onChanged;
  final List<TextInputFormatter>? inputFormatters;

  /// Texto largo (descripción, observaciones): crece hasta 5 renglones.
  final bool multiline;

  @override
  State<NpField> createState() => _NpFieldState();
}

class _NpFieldState extends State<NpField> {
  bool visible = false;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Row(
        children: [
          Flexible(child: Text(widget.label, style: npLabel)),
          widget.help,
        ],
      ),
      const SizedBox(height: 8),
      TextField(
        controller: widget.controller,
        obscureText: widget.secret && !visible,
        enableSuggestions: !widget.secret,
        autocorrect: false,
        keyboardType: widget.keyboardType,
        autofillHints: widget.autofillHints,
        onChanged: widget.onChanged,
        maxLength: widget.maxLength,
        inputFormatters: widget.inputFormatters,
        minLines: widget.multiline ? 3 : 1,
        maxLines: widget.multiline ? 5 : 1,
        style: widget.big
            ? const TextStyle(
                fontSize: 26,
                fontWeight: FontWeight.w700,
                letterSpacing: 7.8,
              )
            : const TextStyle(fontSize: 18, height: 1.5),
        decoration: InputDecoration(
          counterText: '',
          filled: true,
          fillColor: Colors.white,
          constraints: const BoxConstraints(minHeight: 56),
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: (56 - 18 * 1.5) / 2,
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(12),
            borderSide: BorderSide(
              color: widget.error != null ? Np.rojT : Np.borde,
              width: 2,
            ),
          ),
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          suffixIcon: widget.secret
              ? TextButton.icon(
                  style: TextButton.styleFrom(
                    backgroundColor: Np.enves,
                    foregroundColor: Np.uva,
                    minimumSize: const Size(110, 44),
                    textStyle: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  onPressed: () => setState(() => visible = !visible),
                  icon: Icon(
                    visible ? NpIcons.visibilityOff : NpIcons.visibility,
                    size: 20,
                    weight: 500,
                    opticalSize: 24,
                  ),
                  label: Text(visible ? 'Ocultar' : 'Mostrar'),
                )
              : null,
        ),
      ),
      if (widget.error != null)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(NpIcons.error, color: Np.rojT, size: 22, fill: 1),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  widget.error!,
                  style: const TextStyle(
                    color: Np.rojT,
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    height: 1.35,
                  ),
                ),
              ),
            ],
          ),
        ),
      if (widget.hint != null)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text(widget.hint!, style: npSmall),
        ),
    ],
  );
}

ButtonStyle npPrimary() => FilledButton.styleFrom(
  minimumSize: const Size.fromHeight(60),
  backgroundColor: Np.hoja,
  textStyle: const TextStyle(fontSize: 19, fontWeight: FontWeight.w700),
);

ButtonStyle npOutline() => OutlinedButton.styleFrom(
  minimumSize: const Size.fromHeight(60),
  foregroundColor: Np.uva,
  side: const BorderSide(color: Np.borde, width: 2),
  textStyle: const TextStyle(fontSize: 19, fontWeight: FontWeight.w700),
);

ButtonStyle npText() => TextButton.styleFrom(
  minimumSize: const Size.fromHeight(52),
  foregroundColor: Np.hoja,
  textStyle: const TextStyle(
    fontSize: 19,
    fontWeight: FontWeight.w700,
    decoration: TextDecoration.underline,
  ),
);

/// Marca «NutrI-PlantA» como texto (la hoja del logo es decorativa).
class NpBrand extends StatelessWidget {
  const NpBrand({super.key});

  @override
  Widget build(BuildContext context) => Semantics(
    label: 'NutrI-PlantA',
    excludeSemantics: true,
    child: const Text(
      'NutrI-PlantA',
      style: TextStyle(
        fontSize: 24,
        fontWeight: FontWeight.w800,
        letterSpacing: -.6,
        color: Np.uva,
      ),
    ),
  );
}
