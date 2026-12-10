// Todas las pruebas robot de la app en una sola corrida (un solo APK):
// registro (HU_NTP_01), iniciar y cerrar sesión (HU_NTP_02 y HU_NTP_04) y
// fincas y cultivos del supervisor (HU_NTP_07 a HU_NTP_14) y recuperar la
// contraseña (HU_NTP_03), que va al final porque deja un enlace en el buzón.
import 'fincas_test.dart' as fincas;
import 'recuperar_test.dart' as recuperar;
import 'registro_test.dart' as registro;
import 'sesion_test.dart' as sesion;

void main() {
  registro.main();
  sesion.main();
  fincas.main();
  recuperar.main();
}
