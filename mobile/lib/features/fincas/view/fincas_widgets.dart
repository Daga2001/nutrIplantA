import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';

/// Barra de arriba con «← Atrás» o el nombre de la pantalla anterior (.bar .back).
class NpBackBar extends StatelessWidget {
  const NpBackBar({super.key, required this.label, this.onBack});

  final String label;
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(8, 8, 8, 0),
    child: Align(
      alignment: Alignment.centerLeft,
      child: TextButton.icon(
        onPressed: onBack ?? () => Navigator.of(context).maybePop(),
        style: TextButton.styleFrom(
          minimumSize: const Size(48, 48),
          padding: const EdgeInsets.fromLTRB(8, 0, 16, 0),
          foregroundColor: Np.uva,
          textStyle: const TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w700,
            fontFamily: 'Atkinson',
          ),
          shape: const StadiumBorder(),
        ),
        icon: const Icon(
          NpIcons.arrowBack,
          size: 24,
          weight: 500,
          opticalSize: 24,
        ),
        label: Text(label, overflow: TextOverflow.ellipsis),
      ),
    ),
  );
}

/// Botón de una fila: ícono y palabra, nunca solo ícono (.act).
class NpAct extends StatelessWidget {
  const NpAct({
    super.key,
    required this.icon,
    required this.label,
    required this.onPressed,
  });

  final IconData icon;
  final String label;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) => OutlinedButton.icon(
    onPressed: onPressed,
    style: OutlinedButton.styleFrom(
      minimumSize: const Size(48, 48),
      padding: const EdgeInsets.symmetric(horizontal: 14),
      backgroundColor: Colors.white,
      foregroundColor: Np.uva,
      side: const BorderSide(color: Np.linea, width: 2),
      shape: const StadiumBorder(),
      textStyle: const TextStyle(
        fontSize: 17,
        fontWeight: FontWeight.w700,
        fontFamily: 'Atkinson',
      ),
    ),
    icon: Icon(icon, size: 20, weight: 500, opticalSize: 24),
    label: Text(label),
  );
}

/// Caja blanca con borde que agrupa tarjetas o accesos (.list).
class NpList extends StatelessWidget {
  const NpList({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
    decoration: BoxDecoration(
      color: Colors.white,
      border: Border.all(color: Np.linea),
      borderRadius: BorderRadius.circular(20),
    ),
    clipBehavior: Clip.antiAlias,
    child: Column(
      children: [
        for (var i = 0; i < children.length; i++) ...[
          if (i > 0) const Divider(height: 1, thickness: 1, color: Np.linea),
          children[i],
        ],
      ],
    ),
  );
}

const npH2 = TextStyle(
  fontSize: 21,
  height: 1.3,
  fontWeight: FontWeight.w800,
  color: Np.uva,
);
const npCardTitle = TextStyle(
  fontSize: 20,
  fontWeight: FontWeight.w800,
  color: Np.uva,
);
const npItemTitle = TextStyle(
  fontSize: 18,
  fontWeight: FontWeight.w700,
  height: 1.3,
  color: Np.uva,
);
const npItemText = TextStyle(fontSize: 16, color: Np.uva2, height: 1.4);

/// Mensaje inferior oscuro con ícono (.snack).
void showNpSnack(BuildContext context, String message) {
  final messenger = ScaffoldMessenger.of(context);
  messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        behavior: SnackBarBehavior.floating,
        backgroundColor: Np.uva,
        margin: const EdgeInsets.fromLTRB(12, 0, 12, 16),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        duration: const Duration(seconds: 5),
        content: Semantics(
          liveRegion: true,
          child: Row(
            children: [
              const Icon(
                NpIcons.checkCircle,
                color: Colors.white,
                fill: 1,
                size: 24,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  message,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
}

/// Ventana de confirmación (.dlg) con el botón oscuro que dice lo que hace.
Future<bool> confirmNp(
  BuildContext context, {
  required String title,
  required InlineSpan body,
  required String note,
  required String confirm,
}) async {
  final result = await showDialog<bool>(
    context: context,
    barrierColor: const Color(0x991D1622),
    builder: (context) => Dialog(
      backgroundColor: Colors.white,
      insetPadding: const EdgeInsets.all(20),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Semantics(header: true, child: Text(title, style: npH2)),
            const SizedBox(height: 16),
            Text.rich(
              body,
              style: const TextStyle(fontSize: 18, color: Np.uva, height: 1.45),
            ),
            const SizedBox(height: 16),
            Text(note, style: npSmall),
            const SizedBox(height: 16),
            FilledButton.icon(
              key: const Key('confirmar-eliminar'),
              style: npPrimary().copyWith(
                backgroundColor: const WidgetStatePropertyAll(Np.uva),
              ),
              onPressed: () => Navigator.of(context).pop(true),
              icon: const Icon(NpIcons.delete, size: 24),
              label: Text(confirm),
            ),
            const SizedBox(height: 12),
            OutlinedButton(
              style: npOutline(),
              onPressed: () => Navigator.of(context).pop(false),
              child: const Text('Cancelar'),
            ),
          ],
        ),
      ),
    ),
  );
  return result ?? false;
}

/// Aviso de que se ven los datos guardados en el teléfono.
class OfflineNote extends StatelessWidget {
  const OfflineNote({super.key, required this.text});

  final String text;

  @override
  Widget build(BuildContext context) =>
      NpNote(kind: NoteKind.amber, icon: NpIcons.cloudOff, text: text);
}

/// Lista desplegable con el mismo aspecto de NpField (.selw).
class NpSelect<T> extends StatelessWidget {
  const NpSelect({
    super.key,
    required this.label,
    required this.help,
    required this.hint,
    required this.value,
    required this.items,
    required this.onChanged,
    this.error,
  });

  final String label;
  final Widget help;
  final String hint;
  final T? value;
  final List<(T, String)> items;
  final ValueChanged<T?>? onChanged;
  final String? error;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Row(
        children: [
          Flexible(child: Text(label, style: npLabel)),
          help,
        ],
      ),
      const SizedBox(height: 8),
      DropdownButtonFormField<T>(
        initialValue: items.any((i) => i.$1 == value) ? value : null,
        isExpanded: true,
        icon: const Icon(NpIcons.expandMore, color: Np.uva, size: 24),
        style: const TextStyle(
          fontSize: 18,
          height: 1.5,
          color: Np.uva,
          fontFamily: 'Atkinson',
        ),
        dropdownColor: Colors.white,
        borderRadius: BorderRadius.circular(12),
        decoration: InputDecoration(
          filled: true,
          fillColor: Colors.white,
          constraints: const BoxConstraints(minHeight: 56),
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 14,
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(12),
            borderSide: BorderSide(
              color: error != null ? Np.rojT : Np.borde,
              width: 2,
            ),
          ),
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
        ),
        hint: Text(hint, style: const TextStyle(fontSize: 18, color: Np.uva2)),
        items: [
          for (final (id, text) in items)
            DropdownMenuItem<T>(value: id, child: Text(text)),
        ],
        onChanged: onChanged,
      ),
      if (error != null) FieldError(text: error!),
    ],
  );
}

class FieldError extends StatelessWidget {
  const FieldError({super.key, required this.text});

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 8),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Icon(NpIcons.error, color: Np.rojT, size: 22, fill: 1),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            text,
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
  );
}

/// Lleva a la vista un aviso o un campo con error después de dibujarlo, para
/// que quien tocó «Guardar» al final del formulario vea qué pasó.
void reveal(GlobalKey key) => WidgetsBinding.instance.addPostFrameCallback((_) {
  final target = key.currentContext;
  if (target != null && target.mounted) {
    Scrollable.ensureVisible(
      target,
      duration: const Duration(milliseconds: 250),
      alignment: .1,
    );
  }
});
