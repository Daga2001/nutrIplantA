import 'package:material_ui/material_ui.dart';

import '../../ui/np.dart';
import '../session/data/session_models.dart';
import '../session/session_controller.dart';

/// Inicio del agricultor (M-00a) y del supervisor (M-00b), con el menú
/// inferior (NavM). Solo aparecen las secciones que ya existen en la app.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, required this.session, this.extraTabs = const [], this.onOpenProfile});

  final SessionController session;

  /// Abre Mi perfil (M-20 y M-20s) desde el menú.
  final void Function(BuildContext context)? onOpenProfile;

  /// Secciones que agregan otras historias (por ejemplo, Fincas del supervisor).
  final List<HomeTab> extraTabs;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class HomeTab {
  const HomeTab({
    required this.label,
    required this.icon,
    required this.builder,
    this.roles = const {'AGRICULTOR', 'SUPERVISOR'},
  });

  final String label;
  final IconData icon;
  final WidgetBuilder builder;
  final Set<String> roles;
}

String greeting(DateTime now) => now.hour < 12
    ? 'Buenos días'
    : now.hour < 19
    ? 'Buenas tardes'
    : 'Buenas noches';

class _HomeShellState extends State<HomeShell> {
  int index = 0;

  @override
  Widget build(BuildContext context) {
    final user = widget.session.user!;
    final tabs = <HomeTab>[
      HomeTab(
        label: 'Inicio',
        icon: NpIcons.home,
        builder: (_) => HomeContent(session: widget.session),
      ),
      ...widget.extraTabs.where((t) => t.roles.contains(user.role)),
      HomeTab(
        label: 'Menú',
        icon: NpIcons.menu,
        builder: (_) => MenuContent(session: widget.session, onOpenProfile: widget.onOpenProfile),
      ),
    ];
    if (index >= tabs.length) index = 0;
    return Scaffold(
      backgroundColor: Np.papel,
      body: SafeArea(child: tabs[index].builder(context)),
      bottomNavigationBar: NavigationBar(
        selectedIndex: index,
        backgroundColor: Colors.white,
        indicatorColor: Np.brote,
        onDestinationSelected: (value) => setState(() => index = value),
        destinations: [
          for (final tab in tabs)
            NavigationDestination(icon: Icon(tab.icon), label: tab.label),
        ],
      ),
    );
  }
}

class HomeContent extends StatelessWidget {
  const HomeContent({super.key, required this.session});

  final SessionController session;

  @override
  Widget build(BuildContext context) {
    final user = session.user!;
    final welcome = session.welcome;
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
      children: [
        const NpBrand(),
        const SizedBox(height: 20),
        if (welcome != null && welcome.isNotEmpty) ...[
          NpNote(kind: NoteKind.ok, icon: NpIcons.checkCircle, text: welcome),
          const SizedBox(height: 20),
        ],
        Text('${greeting(DateTime.now())}, ${user.firstName}', style: npTitle),
        const SizedBox(height: 12),
        Text(
          user.isSupervisor
              ? 'Desde aquí puede diagnosticar una hoja y revisar sus fincas, el historial y las estadísticas.'
              : 'Desde aquí puede diagnosticar una hoja y ver sus resultados, sus fincas y sus invitaciones.',
          style: npLead,
        ),
      ],
    );
  }
}

String initials(String fullName) => fullName
    .trim()
    .split(RegExp(r'\s+'))
    .take(2)
    .map((part) => part.isEmpty ? '' : part[0].toUpperCase())
    .join();

/// M-21 Menú del agricultor y M-21s Menú del supervisor (HU_NTP_04 A1).
class MenuContent extends StatefulWidget {
  const MenuContent({super.key, required this.session, this.onOpenProfile});

  final SessionController session;
  final void Function(BuildContext context)? onOpenProfile;

  @override
  State<MenuContent> createState() => _MenuContentState();
}

class _MenuContentState extends State<MenuContent> {
  bool busy = false;
  String? error;

  Future<void> logout() async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await widget.session.logout();
    } on SessionFailure {
      if (mounted) {
        setState(() {
          error = SessionTexts.logoutFailed;
          busy = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = widget.session.user;
    if (user == null) return const SizedBox.shrink();
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
      children: [
        const Text('Menú', style: npTitle),
        const SizedBox(height: 12),
        Text(
          user.isSupervisor
              ? 'Desde aquí llega a su perfil, sus avisos y la configuración.'
              : 'Desde aquí llega a su perfil, sus fincas, sus invitaciones, sus avisos y la configuración.',
          style: npLead,
        ),
        if (error != null) ...[
          const SizedBox(height: 20),
          NpNote(kind: NoteKind.red, icon: NpIcons.error, text: error!),
        ],
        const SizedBox(height: 20),
        Material(
          color: Colors.white,
          clipBehavior: Clip.antiAlias,
          shape: RoundedRectangleBorder(
            side: const BorderSide(color: Np.linea),
            borderRadius: BorderRadius.circular(20),
          ),
          child: Column(
            children: [
              ListTile(
                key: const Key('menu-mi-perfil'),
                minVerticalPadding: 14,
                onTap: widget.onOpenProfile == null ? null : () => widget.onOpenProfile!(context),
                trailing: widget.onOpenProfile == null ? null : Icon(NpIcons.chevronRight, color: Np.uva),
                leading: CircleAvatar(
                  radius: 24,
                  backgroundColor: Np.enves,
                  foregroundColor: Np.hojaOsc,
                  child: Text(
                    initials(user.fullName),
                    style: const TextStyle(fontWeight: FontWeight.w800),
                  ),
                ),
                title: Text(
                  user.fullName,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                subtitle: Text(
                  user.isSupervisor ? 'Supervisor' : 'Agricultor',
                  style: const TextStyle(fontSize: 16, color: Np.uva2),
                ),
              ),
              const Divider(height: 1, color: Np.linea),
              ListTile(
                minVerticalPadding: 14,
                enabled: !busy,
                onTap: logout,
                leading: Icon(NpIcons.logout, color: Np.uva),
                title: const Text(
                  'Cerrar sesión',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
