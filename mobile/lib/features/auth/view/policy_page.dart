import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'registration_back_bar.dart';
import 'registration_icons.dart';

/// Text is extracted verbatim from approved M-02c, not rewritten legal wording.
class PolicyPage extends StatelessWidget {
  const PolicyPage({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: const Color(0xFFF5F7F2),
    body: SafeArea(
      child: FutureBuilder<String>(
        future: rootBundle.loadString('assets/mobile-policy-summary.json'),
        builder: (context, snapshot) {
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final blocks = (jsonDecode(snapshot.data!) as List)
              .cast<Map<String, dynamic>>();
          final secondHeading = blocks.indexWhere(
            (block) =>
                block['text'] == 'La política completa tiene estas partes',
          );
          Widget section(
            List<Map<String, dynamic>> entries, {
            required bool summary,
          }) => Container(
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              color: Colors.white,
              border: Border.all(color: const Color(0xFFDCE2D9)),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  entries.first['text'] as String,
                  style: const TextStyle(
                    fontSize: 21,
                    height: 1.3,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF1D1622),
                  ),
                ),
                const SizedBox(height: 12),
                for (var i = 1; i < entries.length; i++) ...[
                  if (i > 1) SizedBox(height: summary ? 12 : 6),
                  if (summary)
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(
                          RegistrationIcons.checkCircle,
                          size: 24,
                          weight: 500,
                          opticalSize: 24,
                          fill: 1,
                          color: Color(0xFF0B6138),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            entries[i]['text'] as String,
                            style: const TextStyle(
                              fontSize: 17,
                              height: 1.4,
                              color: Color(0xFF1D1622),
                            ),
                          ),
                        ),
                      ],
                    )
                  else
                    Text(
                      entries[i]['text'] as String,
                      style: const TextStyle(
                        fontSize: 17,
                        height: 1.45,
                        color: Color(0xFF1D1622),
                      ),
                    ),
                ],
              ],
            ),
          );
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 28),
            children: [
              RegistrationBackBar(onPressed: () => Navigator.pop(context)),
              const SizedBox(height: 8),
              const Text(
                'Política de tratamiento de datos personales',
                style: TextStyle(
                  fontSize: 28,
                  height: 1.2,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -.28,
                  color: Color(0xFF1D1622),
                ),
              ),
              const SizedBox(height: 12),
              const Text(
                'Aquí le contamos qué datos suyos guarda la app, para qué los usamos y cómo puede verlos, corregirlos o borrarlos.',
                style: TextStyle(
                  fontSize: 18,
                  height: 1.5,
                  color: Color(0xFF4A4152),
                ),
              ),
              const SizedBox(height: 12),
              const Text(
                'Versión 1.0 · 16 de noviembre de 2026',
                style: TextStyle(
                  fontSize: 16,
                  height: 1.45,
                  color: Color(0xFF4A4152),
                ),
              ),
              const SizedBox(height: 20),
              section(blocks.sublist(0, secondHeading), summary: true),
              const SizedBox(height: 20),
              section(blocks.sublist(secondHeading), summary: false),
              const SizedBox(height: 20),
              Wrap(
                spacing: 10,
                runSpacing: 10,
                children: [
                  for (final label in [
                    'Leer la política completa',
                    'Descargar en PDF',
                  ])
                    OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: const Color(0xFF1D1622),
                        minimumSize: const Size(0, 48),
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        side: const BorderSide(
                          color: Color(0xFFDCE2D9),
                          width: 2,
                        ),
                        textStyle: const TextStyle(
                          fontSize: 17,
                          height: 1.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      onPressed:
                          const String.fromEnvironment('POLICY_DOCUMENT_URL')
                              .isEmpty
                          ? null
                          : () async {
                              const url = String.fromEnvironment(
                                'POLICY_DOCUMENT_URL',
                              );
                              if (url.isNotEmpty) {
                                await launchUrl(
                                  Uri.parse(url),
                                  mode: LaunchMode.externalApplication,
                                );
                              }
                            },
                      icon: Icon(
                        label == 'Descargar en PDF'
                            ? RegistrationIcons.download
                            : RegistrationIcons.menuBook,
                        size: 20,
                        weight: 500,
                        opticalSize: 24,
                      ),
                      label: Text(label),
                    ),
                ],
              ),
              const SizedBox(height: 20),
              FilledButton.icon(
                onPressed: () => Navigator.pop(context),
                style: FilledButton.styleFrom(
                  minimumSize: const Size.fromHeight(60),
                  backgroundColor: const Color(0xFF0B6138),
                  textStyle: const TextStyle(
                    fontSize: 19,
                    height: 1.2,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                icon: const Icon(
                  RegistrationIcons.arrowBack,
                  size: 24,
                  weight: 500,
                  opticalSize: 24,
                ),
                label: const Text('Volver al registro'),
              ),
            ],
          );
        },
      ),
    ),
  );
}
