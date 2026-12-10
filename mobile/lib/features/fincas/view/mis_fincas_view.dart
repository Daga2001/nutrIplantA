import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../data/fincas_models.dart';
import '../data/fincas_store.dart';
import 'detalle_finca_page.dart';
import 'finca_form.dart';
import 'fincas_widgets.dart';

/// M-08 Mis fincas (HU_NTP_08) con «Registrar finca» (HU_NTP_07), «Editar»
/// (HU_NTP_09) y «Eliminar» (HU_NTP_10, M-08b). Va dentro de la pestaña Fincas.
class MisFincasView extends StatefulWidget {
  const MisFincasView({super.key, required this.store});

  final FincasStore store;

  @override
  State<MisFincasView> createState() => _MisFincasViewState();
}

class _MisFincasViewState extends State<MisFincasView> {
  Cargado<List<Finca>>? data;
  String? error;
  bool loading = true;

  @override
  void initState() {
    super.initState();
    load();
  }

  Future<void> load() async {
    setState(() => loading = true);
    try {
      final result = await widget.store.misFincas();
      if (mounted) {
        setState(() {
          data = result;
          error = null;
        });
      }
    } on FincasFailure catch (failure) {
      if (mounted) setState(() => error = failure.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> open(Widget page) async {
    final message = await Navigator.of(context)
        .push<String>(MaterialPageRoute(builder: (_) => page));
    if (!mounted) return;
    if (message != null) showNpSnack(context, message);
    await load();
  }

  Future<void> eliminar(Finca finca) async {
    final ok = await confirmNp(
      context,
      title: '¿Está seguro de eliminar esta finca?',
      body: TextSpan(
        children: [
          const TextSpan(text: 'Se eliminará '),
          TextSpan(
            text: finca.nombre,
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
          const TextSpan(text: '. Esta acción no se puede deshacer.'),
        ],
      ),
      note: 'Si la finca tiene cultivos, no se puede eliminar: primero hay que eliminar sus cultivos.',
      confirm: 'Sí, eliminar finca',
    );
    if (!ok || !mounted) return;
    try {
      final message = await widget.store.eliminar(finca.id);
      if (!mounted) return;
      showNpSnack(context, message);
      await load();
    } on FincasFailure catch (failure) {
      if (mounted) setState(() => error = failure.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final fincas = data?.data ?? const <Finca>[];
    return RefreshIndicator(
      color: Np.hoja,
      onRefresh: load,
      child: ListView(
        key: const Key('fincas-list'),
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
        children: [
          Semantics(
            header: true,
            child: const Text('Mis fincas', style: npTitle),
          ),
          const SizedBox(height: 12),
          const Text(
            'Estas son las fincas que usted administra. Entre a una para ver sus cultivos, sus integrantes y sus datos.',
            style: npLead,
          ),
          const SizedBox(height: 20),
          FilledButton.icon(
            key: const Key('registrar-finca'),
            style: npPrimary(),
            onPressed: () => open(RegistrarFincaPage(store: widget.store)),
            icon: const Icon(NpIcons.add, size: 24),
            label: const Text('Registrar finca'),
          ),
          const SizedBox(height: 20),
          if (error != null) ...[
            NpNote(kind: NoteKind.red, icon: NpIcons.error, text: error!),
            const SizedBox(height: 20),
          ],
          if (data?.offline ?? false) ...[
            const OfflineNote(text: FincasTexts.sinConexion),
            const SizedBox(height: 20),
          ],
          if (loading && data == null)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: CircularProgressIndicator(color: Np.hoja),
              ),
            )
          else if (data?.message != null)
            NpNote(
              kind: NoteKind.sky,
              icon: NpIcons.inbox,
              text: data!.message!,
            )
          else if (fincas.isNotEmpty)
            NpList(
              children: [
                for (final finca in fincas)
                  _FincaCard(
                    finca: finca,
                    offline: data!.offline,
                    onOpen: () => open(
                      DetalleFincaPage(store: widget.store, finca: finca),
                    ),
                    onDelete: () => eliminar(finca),
                  ),
              ],
            ),
        ],
      ),
    );
  }
}

class _FincaCard extends StatelessWidget {
  const _FincaCard({
    required this.finca,
    required this.offline,
    required this.onOpen,
    required this.onDelete,
  });

  final Finca finca;
  final bool offline;
  final VoidCallback onOpen, onDelete;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.all(16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        InkWell(
          key: Key('finca-${finca.nombre}'),
          onTap: onOpen,
          borderRadius: BorderRadius.circular(8),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 48),
            child: Row(
              children: [
                Expanded(child: Text(finca.nombre, style: npCardTitle)),
                const Icon(NpIcons.chevronRight, color: Np.uva, size: 24),
              ],
            ),
          ),
        ),
        const SizedBox(height: 4),
        Text('${finca.resumen}\n${finca.creadaEl}', style: npItemText),
        const SizedBox(height: 12),
        // «Integrantes» (HU_NTP_27) no está en esta entrega.
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            NpAct(icon: NpIcons.edit, label: 'Editar', onPressed: onOpen),
            NpAct(
              key: Key('eliminar-${finca.nombre}'),
              icon: NpIcons.delete,
              label: 'Eliminar',
              onPressed: offline ? null : onDelete,
            ),
          ],
        ),
      ],
    ),
  );
}
