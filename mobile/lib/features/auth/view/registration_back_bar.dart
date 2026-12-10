import 'package:material_ui/material_ui.dart';

import 'registration_icons.dart';

/// Shared M02/M02c back bar from the supplied np.css (.bar and .back).
class RegistrationBackBar extends StatelessWidget {
  const RegistrationBackBar({super.key, required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => SizedBox(
    height: 64,
    child: Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Align(
        alignment: Alignment.centerLeft,
        child: Transform.translate(
          offset: const Offset(-12, 0),
          child: TextButton.icon(
            onPressed: onPressed,
            style: TextButton.styleFrom(
              foregroundColor: const Color(0xFF1D1622),
              minimumSize: const Size(0, 48),
              padding: const EdgeInsets.only(left: 8, right: 16),
              textStyle: const TextStyle(
                fontSize: 18,
                height: 1.5,
                fontWeight: FontWeight.w700,
              ),
            ),
            icon: const Icon(
              RegistrationIcons.arrowBack,
              size: 24,
              weight: 500,
              opticalSize: 24,
            ),
            label: const Text('Atrás'),
          ),
        ),
      ),
    ),
  );
}
