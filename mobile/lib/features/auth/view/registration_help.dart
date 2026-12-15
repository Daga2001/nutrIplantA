import 'package:material_ui/material_ui.dart';

import 'registration_icons.dart';

/// Ayuda con las etiquetas, ejemplos y énfasis del diseño M-02/M-02s.
class RegistrationHelp extends StatelessWidget {
  const RegistrationHelp({
    super.key,
    required this.title,
    required this.purpose,
    required this.accepts,
    required this.example,
  });

  final String title, purpose, accepts, example;

  @override
  Widget build(BuildContext context) => Tooltip(
    triggerMode: TooltipTriggerMode.tap,
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
    decoration: BoxDecoration(
      color: const Color(0xFFDDEBF8),
      border: Border.all(color: const Color(0xFF0F4C85), width: 2),
      borderRadius: BorderRadius.circular(14),
      boxShadow: const [
        BoxShadow(
          color: Color(0x2E0F4C85),
          offset: Offset(0, 6),
          blurRadius: 16,
        ),
      ],
    ),
    richMessage: TextSpan(
      style: const TextStyle(
        fontFamily: 'Atkinson',
        fontSize: 16,
        height: 1.45,
        color: Color(0xFF1D1622),
      ),
      children: [
        const TextSpan(
          text: 'Para qué sirve: ',
          style: TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF0F4C85)),
        ),
        TextSpan(text: '$purpose\n'),
        const TextSpan(
          text: 'Qué acepta: ',
          style: TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF0F4C85)),
        ),
        TextSpan(text: '$accepts\n'),
        const TextSpan(
          text: 'Ejemplo: ',
          style: TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF0F4C85)),
        ),
        TextSpan(text: example),
      ],
    ),
    child: Semantics(
      label: 'Ayuda sobre: $title',
      button: true,
      child: const SizedBox(
        width: 44,
        height: 24,
        child: Icon(
          RegistrationIcons.info,
          color: Color(0xFF0B6138),
          size: 20,
          weight: 500,
          opticalSize: 24,
        ),
      ),
    ),
  );
}
