// Todas las pruebas robot de la app en una sola corrida (un solo APK):
// registro (HU_NTP_01) e iniciar y cerrar sesión (HU_NTP_02 y HU_NTP_04).
import 'registro_test.dart' as registro;
import 'sesion_test.dart' as sesion;

void main() {
  registro.main();
  sesion.main();
}
