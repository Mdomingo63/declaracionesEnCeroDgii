import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

import eliminarMensajesDgii as app
import rutas_configuracion


class RutasConfiguracionTest(unittest.TestCase):
    def test_fuente_usa_directorio_del_modulo(self):
        with patch.object(rutas_configuracion.sys, "frozen", False, create=True):
            self.assertEqual(
                rutas_configuracion.directorio_configuracion(),
                Path(rutas_configuracion.__file__).resolve().parent,
            )

    def test_ejecutable_usa_su_directorio_y_no_el_temporal(self):
        with tempfile.TemporaryDirectory() as directorio:
            ejecutable = Path(directorio) / "declaraciones.exe"
            with patch.object(rutas_configuracion.sys, "frozen", True, create=True), \
                 patch.object(rutas_configuracion.sys, "executable", str(ejecutable)):
                self.assertEqual(rutas_configuracion.directorio_configuracion(), ejecutable.parent)


class ContribuyentesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        directorio = Path(self.temp.name)
        self.lista = directorio / "config_rnc.json"
        self.nombres = directorio / "config_nombres.json"
        self.lista.write_text(json.dumps(["000000001", "000000002", "000000001"]), encoding="utf-8")
        self.nombres.write_text(json.dumps({"000000001": "Alfa", "000000002": "Beta"}), encoding="utf-8")
        self.patches = [
            patch.object(app, "RUTA_CONFIG_RNC_LEGACY", self.lista),
            patch.object(app, "RUTA_CONFIG_RNCS", directorio / "config_rncs.json"),
            patch.object(app, "RUTA_NOMBRES", self.nombres),
        ]
        for reemplazo in self.patches:
            reemplazo.start()
        self.ventana = app.MainWindow(presentar_declaraciones=lambda *args, **kwargs: True)

    def tearDown(self):
        self.ventana.close()
        for reemplazo in reversed(self.patches):
            reemplazo.stop()
        self.temp.cleanup()

    def test_busqueda_y_seleccion_visible_conservan_ocultos(self):
        self.assertEqual(len(self.ventana.rncs), 2)
        self.ventana.seleccionar_visibles.click()
        self.assertEqual(self.ventana.seleccionados, {"000000001", "000000002"})
        self.ventana.busqueda.setText("alfa")
        self.ventana.seleccionar_visibles.click()
        self.assertEqual(self.ventana.seleccionados, {"000000002"})
        self.assertIn("1 ocultos", self.ventana.etiqueta_seleccion.text())
        self.ventana.seleccionar_visibles.click()
        self.assertEqual(self.ventana.seleccionados, {"000000001", "000000002"})
        self.ventana.btn_deseleccionar.click()
        self.assertFalse(self.ventana.seleccionados)

    def test_sin_lista_rnc_carga_los_contribuyentes_desde_config_nombres(self):
        self.lista.unlink()
        self.ventana._cargar_contribuyentes()
        self.assertEqual(self.ventana.rncs, ["000000001", "000000002"])
        self.assertEqual(self.ventana.tabla.item(0, 1).text(), "Alfa")
        self.assertEqual(self.ventana.tabla.item(0, 2).text(), "000000001")
        self.assertEqual(
            self.ventana.tabla.horizontalHeaderItem(0).text(),
            "Seleccionar",
        )
        self.assertEqual(
            self.ventana.tabla.item(0, 0).checkState(),
            Qt.CheckState.Unchecked,
        )

    def test_celda_ausente_se_informa_y_restablece_las_senales(self):
        self.ventana.tabla.takeItem(0, 0)
        with self.assertRaisesRegex(RuntimeError, "Falta la celda"):
            self.ventana._reflejar_seleccion()
        self.assertFalse(self.ventana.tabla.signalsBlocked())

    def test_columna_rnc_ajustada_y_centrada(self):
        rncs = ["000000001", "00000000002"]
        with patch.object(app, "cargar_contribuyentes", return_value=(rncs, {})):
            self.ventana._cargar_contribuyentes()
        self.ventana.resize(1000, 800)
        self.ventana.show()
        self.qt.processEvents()
        tabla = self.ventana.tabla
        ancho_rnc = tabla.columnWidth(2)
        self.assertGreaterEqual(
            ancho_rnc, tabla.fontMetrics().horizontalAdvance(rncs[1])
        )
        self.assertLess(ancho_rnc, tabla.columnWidth(1))
        for fila in range(tabla.rowCount()):
            self.assertEqual(
                tabla.item(fila, 2).textAlignment(), Qt.AlignmentFlag.AlignCenter
            )
        self.ventana.resize(1200, 800)
        self.qt.processEvents()
        self.assertEqual(tabla.columnWidth(2), ancho_rnc)

    def test_setenta_contribuyentes_tienen_desplazamiento_y_busqueda(self):
        rncs = [str(numero).zfill(9) for numero in range(70)]
        nombres = {rnc: f"Cliente {numero}" for numero, rnc in enumerate(rncs)}
        with patch.object(app, "cargar_contribuyentes", return_value=(rncs, nombres)):
            self.ventana._cargar_contribuyentes()
        self.ventana.resize(1000, 800)
        self.ventana.show()
        self.qt.processEvents()
        self.assertEqual(self.ventana.tabla.rowCount(), 70)
        self.assertGreater(self.ventana.tabla.verticalScrollBar().maximum(), 0)
        self.ventana.busqueda.setText("Cliente 69")
        self.ventana.seleccionar_visibles.click()
        self.assertEqual(self.ventana.seleccionados, {rncs[69]})

    def test_iniciar_solo_seleccionados_con_clave(self):
        self.ventana.seleccionar_visibles.click()
        worker = MagicMock()
        worker.isRunning.return_value = True
        with patch.object(app.keyring, "get_password", side_effect=lambda servicio, rnc: "clave" if rnc.endswith("1") else None), \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes) as confirmar, \
             patch.object(app, "AutomationWorker", return_value=worker) as crear:
            self.ventana._iniciar_proceso()
        self.assertEqual(crear.call_args.args[0], [("000000001", "clave")])
        self.assertIn("Se omitirán 1 sin clave", confirmar.call_args.args[2])
        worker.start.assert_called_once()
        self.assertFalse(self.ventana.btn_registrar.isEnabled())
        self.ventana.worker = None

    def test_casillas_individuales_y_todos_envian_solo_las_cuentas_marcadas(self):
        rncs = ["000000001", "000000002", "000000003"]
        nombres = dict(zip(rncs, ["Alfa", "Beta", "Gamma"]))
        with patch.object(app, "cargar_contribuyentes", return_value=(rncs, nombres)):
            self.ventana._cargar_contribuyentes()
        self.ventana.tabla.sortItems(0, Qt.SortOrder.AscendingOrder)
        self.ventana.show()
        self.qt.processEvents()

        def marcar(rnc):
            for fila in range(self.ventana.tabla.rowCount()):
                item = self.ventana._celda(fila, 0)
                if item.data(Qt.ItemDataRole.UserRole) == rnc:
                    self.assertEqual(item.text(), "")
                    self.assertEqual(self.ventana._celda(fila, 1).text(), nombres[rnc])
                    rect = self.ventana.tabla.visualItemRect(item)
                    QTest.mouseClick(
                        self.ventana.tabla.viewport(), Qt.MouseButton.LeftButton,
                        pos=QPoint(rect.left() + 10, rect.center().y()),
                    )
                    return
            self.fail(f"No se encontró la casilla de {rnc}")

        def comprobar_inicio(esperados):
            worker = MagicMock()
            worker.isRunning.return_value = True
            with patch.object(app.keyring, "get_password", return_value="clave") as consultar, \
                 patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), \
                 patch.object(app, "AutomationWorker", return_value=worker) as crear:
                self.ventana.btn_iniciar.click()
            self.assertEqual(crear.call_args.args[0], [(rnc, "clave") for rnc in esperados])
            self.assertEqual([llamada.args[1] for llamada in consultar.call_args_list], esperados)
            worker.start.assert_called_once()
            self.ventana.worker = None
            self.ventana._actualizar_controles()

        marcar(rncs[0])
        comprobar_inicio(rncs[:1])
        marcar(rncs[1])
        comprobar_inicio(rncs[:2])
        self.ventana.seleccionar_visibles.click()
        comprobar_inicio(rncs)
        marcar(rncs[1])
        comprobar_inicio([rncs[0], rncs[2]])

    def test_cancelar_inicio_no_arranca_navegador(self):
        self.ventana.seleccionar_visibles.click()
        with patch.object(app.keyring, "get_password", return_value="clave"), \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No), \
             patch.object(app, "AutomationWorker") as crear:
            self.ventana._iniciar_proceso()
        crear.assert_not_called()

    def test_registrar_persiste_nombre_rnc_y_clave(self):
        def registrar(dialogo):
            dialogo.nombre.setText("Gamma")
            dialogo.rnc.setText("000000003")
            dialogo.clave.setText("clave")
            return QDialog.DialogCode.Accepted

        with patch.object(app.RegistroContribuyente, "exec", registrar), \
             patch.object(app.keyring, "get_password", return_value=None), \
             patch.object(app.keyring, "set_password") as guardar:
            self.ventana._registrar_contribuyente()
        self.assertEqual(app.cargar_contribuyentes()[0], ["000000001", "000000002", "000000003"])
        self.assertEqual(app.cargar_contribuyentes()[1]["000000003"], "Gamma")
        guardar.assert_called_once_with(app.SERVICIO_KEYRING, "000000003", "clave")
        self.assertNotIn("clave", self.nombres.read_text(encoding="utf-8"))

    def test_error_al_registrar_restaura_clave_preexistente(self):
        def registrar(dialogo):
            dialogo.nombre.setText("Gamma")
            dialogo.rnc.setText("000000003")
            dialogo.clave.setText("nueva")
            return QDialog.DialogCode.Accepted

        with patch.object(app.RegistroContribuyente, "exec", registrar), \
             patch.object(app.keyring, "get_password", return_value="anterior"), \
             patch.object(app.keyring, "set_password") as guardar, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes), \
             patch.object(app, "guardar_contribuyentes", side_effect=OSError("sin acceso")), \
             patch.object(QMessageBox, "critical"):
            self.ventana._registrar_contribuyente()
        self.assertEqual(guardar.call_count, 2)
        guardar.assert_called_with(app.SERVICIO_KEYRING, "000000003", "anterior")
        self.assertNotIn("000000003", self.ventana.rncs)

    def test_registrar_no_reemplaza_clave_existente_sin_confirmacion(self):
        def registrar(dialogo):
            dialogo.nombre.setText("Gamma")
            dialogo.rnc.setText("000000003")
            dialogo.clave.setText("nueva")
            return QDialog.DialogCode.Accepted

        with patch.object(app.RegistroContribuyente, "exec", registrar), \
             patch.object(app.keyring, "get_password", return_value="anterior"), \
             patch.object(app.keyring, "set_password") as guardar, \
             patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            self.ventana._registrar_contribuyente()
        guardar.assert_not_called()
        self.assertNotIn("000000003", self.ventana.rncs)

    def test_eliminar_seleccion_oculta_y_clave_solo_si_se_solicita(self):
        self.ventana.seleccionar_visibles.click()
        self.ventana.busqueda.setText("alfa")

        def confirmar(dialogo):
            dialogo.checkBox().setChecked(True)
            return QMessageBox.StandardButton.Yes

        with patch.object(QMessageBox, "exec", confirmar), \
             patch.object(app.keyring, "get_password", return_value="clave"), \
             patch.object(app.keyring, "delete_password") as eliminar:
            self.ventana._eliminar_contribuyentes()
        self.assertEqual(app.cargar_contribuyentes(), ([], {}))
        self.assertEqual(eliminar.call_count, 2)

    def test_eliminar_sin_marcar_no_borra_claves(self):
        self.ventana.seleccionar_visibles.click()
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes), \
             patch.object(app.keyring, "delete_password") as eliminar:
            self.ventana._eliminar_contribuyentes()
        self.assertEqual(app.cargar_contribuyentes(), ([], {}))
        eliminar.assert_not_called()

    def test_error_al_guardar_lista_restaura_nombres(self):
        escribir_real = app.escribir_json

        def fallar_lista(ruta, datos):
            if ruta == self.lista:
                raise OSError("sin acceso")
            escribir_real(ruta, datos)

        with patch.object(app, "escribir_json", side_effect=fallar_lista):
            with self.assertRaises(OSError):
                app.guardar_contribuyentes(["000000001"], {"000000001": "Nuevo"})
        self.assertEqual(app.cargar_contribuyentes()[1]["000000001"], "Alfa")

    def test_archivo_invalido_no_permite_sobrescribir(self):
        self.lista.write_text("{}", encoding="utf-8")
        self.ventana._cargar_contribuyentes()
        self.assertFalse(self.ventana.btn_registrar.isEnabled())
        self.assertFalse(self.ventana.btn_iniciar.isEnabled())
        self.assertIn("[ERROR]", self.ventana.log_area.toPlainText())


if __name__ == "__main__":
    unittest.main()
