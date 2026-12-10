import 'package:material_ui/material_ui.dart';

import '../../../ui/np.dart';
import '../data/fincas_models.dart';
import '../data/fincas_store.dart';
import 'cultivo_form_page.dart';
import 'fincas_widgets.dart';

/// M-11 Cultivos de una finca (HU_NTP_12) con «Editar» (HU_NTP_13) y
/// «Eliminar» (HU_NTP_14, M-11b).
class CultivosPage extends StatefulWidget {
  const CultivosPage({super.key, required this.store, required this.finca});

  final FincasStore store;
  final Finca finca;

  @override
  State<CultivosPage> createState() => _CultivosPageState();
}

class _CultivosPageState extends State<CultivosPage> {
  Cargado<List<Cultivo>>? data;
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
      final result = await widget.store.cultivos(widget.finca.id);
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

  Future<void> abrir(Widget page) async {
    final message = await Navigator.of(context)
        .push<String>(MaterialPageRoute(builder: (_) => page));
    if (!mounted) return;
    if (message != null) showNpSnack(context, message);
    await load();
  }

  Future<void> eliminar(Cultivo cultivo) async {
    final ok = await confirmNp(
      context,
      title: '¿Está seguro de eliminar este cultivo?',
      body: TextSpan(
        children: [
          const TextSpan(text: 'Se eliminará el cultivo del '),
          TextSpan(
            text: 'Lote ${cultivo.lote}',
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
          TextSpan(text: ' de ${cultivo.fincaNombre}.'),
        ],
      ),
      note: 'Si el cultivo ya tiene diagnósticos, no se puede eliminar.',
      confirm: 'Sí, eliminar cultivo',
    );
    if (!ok || !mounted) return;
    try {
      final message = await widget.store.eliminarCultivo(cultivo.id);
      if (!mounted) return;
      showNpSnack(context, message);
      await load();
    } on FincasFailure catch (failure) {
      if (mounted) setState(() => error = failure.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final cultivos = data?.data ?? const <Cultivo>[];
    final offline = data?.offline ?? false;
    return Scaffold(
      backgroundColor: Np.papel,
      body: SafeArea(
        child: RefreshIndicator(
          color: Np.hoja,
          onRefresh: load,
          child: ListView(
            key: const Key('cultivos-list'),
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.zero,
            children: [
              NpBackBar(label: widget.finca.nombre),
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Semantics(
                      header: true,
                      child: const Text('Cultivos', style: npTitle),
                    ),
                    const SizedBox(height: 12),
                    const Text(
                      'Los cultivos de esta finca, lote por lote. El agricultor elige uno de estos cuando va a diagnosticar una hoja.',
                      style: npLead,
                    ),
                    const SizedBox(height: 20),
                    FilledButton.icon(
                      key: const Key('registrar-cultivo'),
                      style: npPrimary(),
                      onPressed: () => abrir(
                        CultivoFormPage(
                          store: widget.store,
                          fincaId: widget.finca.id,
                        ),
                      ),
                      icon: const Icon(NpIcons.add, size: 24),
                      label: const Text('Registrar cultivo'),
                    ),
                    const SizedBox(height: 20),
                    if (error != null) ...[
                      NpNote(
                        kind: NoteKind.red,
                        icon: NpIcons.error,
                        text: error!,
                      ),
                      const SizedBox(height: 20),
                    ],
                    if (offline) ...[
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
                    else if (cultivos.isNotEmpty)
                      NpList(
                        children: [
                          for (final cultivo in cultivos)
                            Padding(
                              padding: const EdgeInsets.all(16),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(cultivo.titulo, style: npItemTitle),
                                  const SizedBox(height: 4),
                                  Text(
                                    '${cultivo.lineaCultivo}\n${cultivo.lineaEstado}\n${cultivo.registradoEl}',
                                    style: npItemText,
                                  ),
                                  const SizedBox(height: 12),
                                  Wrap(
                                    spacing: 10,
                                    runSpacing: 10,
                                    children: [
                                      NpAct(
                                        key: Key('editar-lote-${cultivo.lote}'),
                                        icon: NpIcons.edit,
                                        label: 'Editar',
                                        onPressed: offline
                                            ? null
                                            : () => abrir(
                                                CultivoFormPage(
                                                  store: widget.store,
                                                  cultivo: cultivo,
                                                ),
                                              ),
                                      ),
                                      NpAct(
                                        key: Key(
                                          'eliminar-lote-${cultivo.lote}',
                                        ),
                                        icon: NpIcons.delete,
                                        label: 'Eliminar',
                                        onPressed: offline
                                            ? null
                                            : () => eliminar(cultivo),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                        ],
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
}
