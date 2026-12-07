import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../bloc/registration_cubit.dart';
import '../bloc/username_availability_cubit.dart';
import '../data/registration_repository.dart';
import 'policy_page.dart';
import 'registration_back_bar.dart';
import 'registration_help.dart';
import 'registration_icons.dart';

const leaf = Color(0xFF0B6138);
const ink = Color(0xFF1D1622);
const paper = Color(0xFFF5F7F2);
const muted = Color(0xFF4A4152);
const duplicateUsername =
    'Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.';

class RegistrationPage extends StatefulWidget {
  const RegistrationPage({
    super.key,
    required this.repository,
    this.onReturnToLogin,
  });
  final RegistrationRepository repository;
  final VoidCallback? onReturnToLogin;
  @override
  State<RegistrationPage> createState() => _RegistrationPageState();
}

class _RegistrationPageState extends State<RegistrationPage> {
  final fields = {
    for (final key in [
      'full_name',
      'username',
      'password',
      'confirm_password',
      'email',
    ])
      key: TextEditingController(),
  };
  final visible = <String, bool>{};
  late final RegistrationCubit cubit;
  late final UsernameAvailabilityCubit availability;
  StreamSubscription<UsernameAvailabilityState>? availabilitySubscription;
  bool consent = false;
  String role = 'AGRICULTOR';
  @override
  void initState() {
    super.initState();
    cubit = RegistrationCubit(widget.repository);
    final repository = widget.repository;
    availability = UsernameAvailabilityCubit((username) {
      if (repository is UsernameAvailabilityRepository) {
        return (repository as UsernameAvailabilityRepository)
            .checkUsernameAvailability(username);
      }
      return Future<bool>.error(StateError('Availability not configured'));
    });
    availabilitySubscription = availability.stream.listen((_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    for (final c in fields.values) {
      c.dispose();
    }
    cubit.close();
    availabilitySubscription?.cancel();
    availability.close();
    super.dispose();
  }

  RegistrationInput get input => RegistrationInput(
    fullName: fields['full_name']!.text,
    username: fields['username']!.text,
    password: fields['password']!.text,
    confirmation: fields['confirm_password']!.text,
    email: fields['email']!.text,
    role: role,
    accepted: consent,
  );
  void leave() {
    if (widget.onReturnToLogin != null) {
      widget.onReturnToLogin!();
    } else {
      Navigator.maybePop(context);
    }
  }

  Widget error(String? message) => message == null
      ? const SizedBox.shrink()
      : Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Padding(
              padding: EdgeInsets.only(top: 1),
              child: Icon(
                RegistrationIcons.error,
                color: Color(0xFFA3161A),
                size: 22,
                weight: 500,
                opticalSize: 24,
                fill: 1,
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                message,
                style: const TextStyle(
                  color: Color(0xFFA3161A),
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  height: 1.35,
                ),
              ),
            ),
          ],
        );
  Widget field(
    String key,
    String title,
    RegistrationHelp help,
    Map<String, String> errors, {
    String? hint,
    Widget? after,
  }) {
    final secret = key == 'password' || key == 'confirm_password';
    final fieldErrors = {
      ...errors,
      if (key == 'username' && availability.state.available == false)
        'username': duplicateUsername,
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Flexible(
              child: key == 'email'
                  ? const Text.rich(
                      TextSpan(
                        children: [
                          TextSpan(text: 'Correo electrónico '),
                          TextSpan(
                            text: '(opcional, recomendado)',
                            style: TextStyle(
                              fontWeight: FontWeight.w400,
                              color: muted,
                            ),
                          ),
                        ],
                      ),
                      style: TextStyle(
                        fontSize: 17,
                        height: 1.5,
                        fontWeight: FontWeight.w700,
                      ),
                    )
                  : Text(
                      title,
                      style: const TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.w700,
                        height: 1.5,
                      ),
                    ),
            ),
            help,
          ],
        ),
        const SizedBox(height: 8),
        TextField(
          controller: fields[key],
          obscureText: secret && !(visible[key] ?? false),
          enableSuggestions: !secret,
          autocorrect: !secret && key == 'full_name',
          keyboardType: key == 'email'
              ? TextInputType.emailAddress
              : TextInputType.text,
          onChanged: (value) {
            if (key == 'username') {
              cubit.clearUsernameError(value);
              availability.edit(value);
            }
            setState(() {});
          },
          style: const TextStyle(fontSize: 18, height: 1.5),
          decoration: InputDecoration(
            filled: true,
            fillColor: Colors.white,
            constraints: const BoxConstraints(minHeight: 56),
            hintText: key == 'email' ? 'nombre@correo.com' : null,
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 16,
              // Match the export's visible 56px outline, not only the outer box.
              vertical: (56 - 18 * 1.5) / 2,
            ),
            enabledBorder: OutlineInputBorder(
              borderRadius: BorderRadius.circular(12),
              borderSide: BorderSide(
                color: fieldErrors.containsKey(key)
                    ? const Color(0xFFA3161A)
                    : const Color(0xFF6B6472),
                width: 2,
              ),
            ),
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
            suffixIcon: secret
                ? TextButton.icon(
                    style: TextButton.styleFrom(
                      backgroundColor: const Color(0xFFEDF2EC),
                      foregroundColor: ink,
                      minimumSize: const Size(110, 44),
                      textStyle: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    onPressed: () =>
                        setState(() => visible[key] = !(visible[key] ?? false)),
                    icon: Icon(
                      (visible[key] ?? false)
                          ? RegistrationIcons.visibilityOff
                          : RegistrationIcons.visibility,
                      size: 20,
                      weight: 500,
                      opticalSize: 24,
                    ),
                    label: Text(
                      (visible[key] ?? false) ? 'Ocultar' : 'Mostrar',
                    ),
                  )
                : null,
          ),
        ),
        if (fieldErrors[key] != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: error(fieldErrors[key]),
          ),
        if (after != null)
          Padding(padding: const EdgeInsets.only(top: 8), child: after),
        if (hint != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              hint,
              style: const TextStyle(fontSize: 16, color: muted, height: 1.4),
            ),
          ),
      ],
    );
  }

  Widget rules(List<String> labels, List<bool> checks) => Container(
    width: double.infinity,
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
    decoration: BoxDecoration(
      color: const Color(0xFFEDF2EC),
      borderRadius: BorderRadius.circular(12),
    ),
    child: Column(
      children: List.generate(
        labels.length,
        (i) => Padding(
          padding: EdgeInsets.only(top: i == 0 ? 0 : 6),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(
                checks[i]
                    ? RegistrationIcons.checkCircle
                    : RegistrationIcons.radioUnchecked,
                color: checks[i] ? const Color(0xFF07472A) : muted,
                weight: 500,
                opticalSize: 24,
                fill: checks[i] ? 1 : 0,
                size: 20,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  labels[i],
                  style: TextStyle(
                    fontSize: 16,
                    color: checks[i] ? const Color(0xFF07472A) : muted,
                    fontWeight: checks[i] ? FontWeight.w700 : FontWeight.w400,
                    height: 1.5,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    ),
  );
  Widget option(String value, String title, String description) => Semantics(
    selected: role == value,
    checked: role == value,
    inMutuallyExclusiveGroup: true,
    child: InkWell(
      onTap: () => setState(() => role = value),
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: role == value ? const Color(0xFFF1FAF4) : Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: role == value ? leaf : const Color(0xFFDCE2D9),
            width: 2,
          ),
        ),
        child: Row(
          children: [
            Icon(
              role == value
                  ? RegistrationIcons.radioChecked
                  : RegistrationIcons.radioUnchecked,
              color: role == value ? leaf : muted,
              weight: 500,
              opticalSize: 24,
              size: 26,
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      height: 1.5,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    description,
                    style: const TextStyle(
                      fontSize: 16,
                      color: muted,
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
  @override
  Widget build(
    BuildContext context,
  ) => BlocListener<RegistrationCubit, RegistrationState>(
    bloc: cubit,
    listener: (context, state) {
      if (state.errors['username'] == duplicateUsername) {
        availability.markTaken();
      }
      if (state.status == RegistrationStatus.success) {
        for (final key in ['password', 'confirm_password']) {
          fields[key]!.clear();
        }
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(state.message)));
        leave();
      }
    },
    child: Scaffold(
      backgroundColor: paper,
      body: SafeArea(
        child: BlocBuilder<RegistrationCubit, RegistrationState>(
          bloc: cubit,
          builder: (context, state) => ListView(
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 28),
            children: [
              RegistrationBackBar(onPressed: leave),
              const SizedBox(height: 8),
              const Text(
                'Crear cuenta',
                style: TextStyle(
                  fontSize: 28,
                  height: 1.2,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -.28,
                ),
              ),
              const SizedBox(height: 12),
              const Text(
                'Llene sus datos. Toma unos 2 minutos. Solo el correo es opcional.',
                style: TextStyle(fontSize: 18, color: muted, height: 1.5),
              ),
              if (state.message.isNotEmpty &&
                  state.status != RegistrationStatus.success)
                Padding(
                  padding: const EdgeInsets.only(top: 20),
                  child: error(state.message),
                ),
              const SizedBox(height: 20),
              field(
                'full_name',
                'Nombre completo',
                RegistrationHelp(
                  title: 'Nombre completo',
                  purpose: role == 'SUPERVISOR'
                      ? 'Saber quién es usted. Así lo ven las demás personas de sus fincas.'
                      : 'Saber quién es usted. Así lo ven el supervisor y las demás personas de la finca.',
                  accepts: 'Su nombre y sus apellidos, de 3 a 100 letras.',
                  example: role == 'SUPERVISOR' ? 'Laura Méndez' : 'Carlos Ramírez',
                ),
                state.errors,
                hint: 'Su nombre y sus apellidos, como quiere que aparezcan en la app.',
              ),
              const SizedBox(height: 20),
              field(
                'username',
                'Nombre de usuario',
                const RegistrationHelp(
                  title: 'Nombre de usuario',
                  purpose: 'Es el nombre con el que entra a la app. No tiene que ser su nombre real.',
                  accepts: 'De 4 a 20 caracteres: letras sin tilde, números, punto (.) y guion bajo (_). Sin espacios. No puede ser igual al de otra persona. «Carlos» y «carlos» cuentan como el mismo usuario.',
                  example: 'carlos.ramirez o carlos_r58',
                ),
                state.errors,
                hint: 'Con este usuario va a entrar a la app. Anótelo en un lugar seguro.',
                after: rules(
                  [
                    'De 4 a 20 caracteres',
                    'Solo letras sin tilde, números, punto y guion bajo',
                    'Sin espacios',
                    'Nadie más lo tiene',
                  ],
                  [
                    input.username.length >= 4 && input.username.length <= 20,
                    RegExp(r'^[A-Za-z0-9._]+$').hasMatch(input.username),
                    input.username.isNotEmpty &&
                        !RegExp(r'\s').hasMatch(input.username),
                    availability.state.available == true,
                  ],
                ),
              ),
              const SizedBox(height: 20),
              field(
                'password',
                'Contraseña',
                const RegistrationHelp(
                  title: 'Contraseña',
                  purpose: 'Proteger su cuenta para que nadie más entre.',
                  accepts: 'De 8 a 64 caracteres, con una mayúscula, una minúscula, un número y un carácter especial.',
                  example: 'Uva-Isabella7 (invente una suya).',
                ),
                state.errors,
                after: rules([
                  'Entre 8 y 64 caracteres',
                  'Una mayúscula y una minúscula',
                  'Un número',
                  'Un carácter especial, como ! o #',
                ], input.passwordRules),
              ),
              const SizedBox(height: 20),
              field(
                'confirm_password',
                'Confirmar contraseña',
                const RegistrationHelp(
                  title: 'Confirmar contraseña',
                  purpose: 'Comprobar que escribió bien la contraseña.',
                  accepts: 'Exactamente la misma contraseña del campo anterior.',
                  example: 'Si arriba escribió Uva-Isabella7, aquí también.',
                ),
                state.errors,
                hint: 'Escriba otra vez la misma contraseña, para comprobar que quedó bien.',
              ),
              const SizedBox(height: 20),
              field(
                'email',
                'Correo electrónico (opcional, recomendado)',
                const RegistrationHelp(
                  title: 'Correo electrónico',
                  purpose: 'Recibir los avisos de la app, recuperar su contraseña sin ayuda y recibir el código de la verificación en dos pasos, que protege más su cuenta.',
                  accepts: 'Un correo que usted revise: lleva @ y un punto, sin espacios. Es opcional.',
                  example: 'carlos.ramirez@correo.com',
                ),
                state.errors,
                after: Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: const Color(0xFFDDEBF8),
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(
                        RegistrationIcons.mail,
                        color: Color(0xFF0F4C85),
                        weight: 500,
                        opticalSize: 24,
                      ),
                      SizedBox(width: 12),
                      Expanded(
                        child: Text.rich(
                          TextSpan(
                            children: [
                              TextSpan(
                                text: 'Le recomendamos escribir un correo.',
                                style: TextStyle(fontWeight: FontWeight.w700),
                              ),
                              TextSpan(
                                text: ' Con él le llegan las notificaciones de la app, puede recuperar su contraseña usted mismo y puede recibir el código de la verificación en dos pasos, que protege más su cuenta. Si no tiene correo, puede seguir sin él y agregarlo después en Mi perfil.',
                              ),
                            ],
                          ),
                          style: TextStyle(
                            fontSize: 17,
                            height: 1.4,
                            color: Color(0xFF0F4C85),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 20),
              Row(
                children: [
                  const Flexible(
                    child: Text(
                      '¿Cómo va a usar NutrI-PlantA?',
                      style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
                    ),
                  ),
                  RegistrationHelp(
                    title: '¿Cómo va a usar NutrI-PlantA?',
                    purpose: 'Mostrarle las pantallas que necesita.',
                    accepts: 'Agricultor: diagnostica hojas en las fincas donde lo inviten. Supervisor: además administra fincas, cultivos y agricultores.',
                    example: role == 'SUPERVISOR'
                        ? 'Si va a registrar fincas e invitar agricultores, elija Supervisor.'
                        : 'Si solo va a tomar fotos de hojas, elija Agricultor.',
                  ),
                ],
              ),
              const SizedBox(height: 8),
              option(
                'AGRICULTOR',
                'Agricultor',
                'Diagnostico hojas en las fincas donde me inviten.',
              ),
              const SizedBox(height: 10),
              option(
                'SUPERVISOR',
                'Supervisor',
                'Administro fincas, cultivos y agricultores.',
              ),
              const SizedBox(height: 20),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SizedBox(
                    width: 28,
                    height: 28,
                    child: Checkbox(
                      value: consent,
                      onChanged: (v) => setState(() => consent = v ?? false),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Acepto la política de tratamiento de datos personales.',
                          style: TextStyle(fontSize: 17, height: 1.4),
                        ),
                        TextButton(
                          onPressed: () => Navigator.of(context).push(
                            MaterialPageRoute<void>(
                              builder: (_) => const PolicyPage(),
                            ),
                          ),
                          child: const Text(
                            'Leer la política',
                            style: TextStyle(
                              fontSize: 17,
                              decoration: TextDecoration.underline,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              error(state.errors['policy_accepted']),
              const SizedBox(height: 20),
              FilledButton(
                onPressed: state.status == RegistrationStatus.submitting
                    ? null
                    : () => cubit.submit(input),
                style: FilledButton.styleFrom(
                  minimumSize: const Size.fromHeight(60),
                  backgroundColor: leaf,
                ),
                child: Text(
                  state.status == RegistrationStatus.submitting
                      ? 'Registrando…'
                      : 'Registrarme',
                  style: const TextStyle(
                    fontSize: 19,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              const SizedBox(height: 12),
              OutlinedButton(
                onPressed: leave,
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size.fromHeight(60),
                  side: const BorderSide(color: Color(0xFF6B6472), width: 2),
                ),
                child: const Text(
                  'Cancelar',
                  style: TextStyle(
                    fontSize: 19,
                    color: ink,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    ),
  );
}
