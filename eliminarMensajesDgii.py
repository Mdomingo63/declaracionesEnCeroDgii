import json
import os
import sys
import tempfile
import time
import threading
from pathlib import Path
from typing import Optional
import keyring
from selenium import webdriver
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, WebDriverException
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTextEdit, QLabel, QSpinBox, QCheckBox, QDialog,
    QDialogButtonBox, QFormLayout, QHeaderView, QLineEdit, QMessageBox,
    QTableWidget, QTableWidgetItem, QAbstractItemView
)
from PySide6.QtCore import QThread, Signal, QTimer, Qt
from rutas_configuracion import directorio_configuracion

SERVICIO_KEYRING = "dgii_ofv"
RUTA_CONFIG_RNCS = directorio_configuracion() / "config_rncs.json"
RUTA_CONFIG_RNC_LEGACY = directorio_configuracion() / "config_rnc.json"
RUTA_NOMBRES = directorio_configuracion() / "config_nombres.json"

URL_LOGIN = "https://www.dgii.gov.do/OFV/login.aspx"
XPATH_USUARIO = '//*[@id="ctl00_ContentPlaceHolder1_txtUsuario"]'
XPATH_CLAVE = '//*[@id="Table2"]/tbody/tr[3]/td[2]//input'
XPATH_TOKEN = '//*[@id="ctl00_ContentPlaceHolder1_txtpasscodeTarjetaToken"]'
XPATH_ENTRAR = '//*[@id="ctl00_ContentPlaceHolder1_BtnAceptar"]'
XPATH_CONTINUAR_TOKEN = '//*[@id="ctl00_ContentPlaceHolder1_BtnAceptarTarjetaToken"]'
XPATH_CONTRIBUYENTE = '//*[@id="cabecera"]/div[3]/table/tbody/tr/td[2]/font/b'
XPATH_POPUP = '//*[@id="lblMensaje"]'
XPATH_CERRAR_POPUP = '//*[@id="cboxClose"]'
XPATH_ALERTA = '//*[@id="alert"]/a/div[2]'
XPATH_BADGE_NOTIFICACIONES = '//*[@id="ctl00_ContentPlaceHolder1_badgeNotificacion"]'
XPATH_BADGE_MENSAJES = '//*[@id="ctl00_ContentPlaceHolder1_badgeMensajes"]'
XPATH_BOTON_MENSAJES = '//*[@id="ctl00_ContentPlaceHolder1_btnMensaje"]'
XPATH_TABLA = '//*[@id="ctl00_ContentPlaceHolder1_GVMensajes"]'
XPATH_SIGUIENTE = '//*[@id="ctl00_ContentPlaceHolder1_btnSig"]'
XPATH_ELIMINAR = '//*[@id="ctl00_ContentPlaceHolder1_btnEliminar"]'
XPATH_SALIR = '//*[@id="menus"]/li[5]/a'
TIEMPO_ESPERA_TOKEN = 180
TIEMPO_ESTABLE_TOKEN = 2


def xpaths_enlace_mensaje(indice):
    """XPaths candidatos del enlace del mensaje en la fila `indice` (base 1) de la tabla."""
    return (
        f'({XPATH_TABLA}//tr[td]/td[2]//a)[{indice}]',
        f'({XPATH_TABLA}//tr[td]//a)[{indice}]',
    )


def ruta_config_rncs():
    return RUTA_CONFIG_RNC_LEGACY if RUTA_CONFIG_RNC_LEGACY.exists() else RUTA_CONFIG_RNCS


def cargar_contribuyentes():
    archivo = ruta_config_rncs()
    rncs = None
    if archivo.exists():
        with archivo.open(encoding="utf-8") as f:
            rncs = json.load(f)
        if not isinstance(rncs, list) or not all(isinstance(rnc, str) for rnc in rncs):
            raise ValueError("la configuración debe ser una lista JSON de RNC como texto")
    nombres = {}
    if RUTA_NOMBRES.exists():
        with RUTA_NOMBRES.open(encoding="utf-8") as f:
            nombres = json.load(f)
        if not isinstance(nombres, dict) or not all(
            isinstance(rnc, str) and isinstance(nombre, str)
            for rnc, nombre in nombres.items()
        ):
            raise ValueError("la configuración de nombres debe asociar RNC y nombres como texto")
    if rncs is None:
        rncs = list(nombres)
    return list(dict.fromkeys(rnc.strip() for rnc in rncs if rnc.strip())), nombres


def escribir_json(archivo, datos):
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=archivo.parent, delete=False
        ) as f:
            temporal = Path(f.name)
            json.dump(datos, f, ensure_ascii=False, indent=4)
            f.write("\n")
        os.replace(temporal, archivo)
    finally:
        if temporal is not None and temporal.exists():
            temporal.unlink()


def guardar_contribuyentes(rncs, nombres):
    nombres_anteriores = RUTA_NOMBRES.read_bytes() if RUTA_NOMBRES.exists() else None
    escribir_json(RUTA_NOMBRES, nombres)
    try:
        escribir_json(ruta_config_rncs(), rncs)
    except OSError as error:
        try:
            if nombres_anteriores is None:
                RUTA_NOMBRES.unlink()
            else:
                # El contenido anterior ya fue validado al cargarlo.
                escribir_json(RUTA_NOMBRES, json.loads(nombres_anteriores))
        except (OSError, ValueError) as restauracion:
            raise OSError(
                f"No se guardó la lista de RNC ({error}) y no se pudieron "
                f"restaurar los nombres ({restauracion})."
            ) from error
        raise


class RegistroContribuyente(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Registrar contribuyente")
        layout = QVBoxLayout(self)
        formulario = QFormLayout()
        self.nombre = QLineEdit()
        self.rnc = QLineEdit()
        self.clave = QLineEdit()
        self.clave.setEchoMode(QLineEdit.EchoMode.Password)
        formulario.addRow("Nombre:", self.nombre)
        formulario.addRow("RNC o cédula:", self.rnc)
        formulario.addRow("Clave DGII:", self.clave)
        layout.addLayout(formulario)
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)


class AutomationWorker(QThread):
    """Hilo que ejecuta toda la automatización con Selenium."""

    log_signal = Signal(str)
    finished_signal = Signal(str)
    review_signal = Signal(str, str, int, int)

    def __init__(self, cuentas, segundos_revision, presentar_declaraciones=None):
        super().__init__()
        self.cuentas = cuentas
        self.segundos_revision = segundos_revision
        self.presentar_declaraciones = presentar_declaraciones
        self.driver: Optional[WebDriver] = None
        self._sesion_activa = False
        self._decision_event = threading.Event()
        self._stop_event = threading.Event()
        self._decision = None

    def log(self, msg):
        self.log_signal.emit(msg)

    def decidir(self, decision):
        self._decision = decision
        self._decision_event.set()

    def detener(self):
        self._stop_event.set()
        self._decision_event.set()

    def run(self):
        resultados = []
        try:
            self._abrir_navegador()
            for rnc, clave in self.cuentas:
                if self._stop_event.is_set():
                    break
                try:
                    nombre, revisados, eliminados = self._procesar_cuenta(rnc, clave)
                    resultado = (
                        f"{rnc} ({nombre}): {revisados} revisados, {eliminados} eliminados"
                    )
                    if self.presentar_declaraciones is not None and not self._stop_event.is_set():
                        resultado += "; declaraciones en cero procesadas"
                    resultados.append(resultado)
                except Exception as e:
                    resultados.append(f"{rnc}: error ({e})")
                    self.log(f"{rnc}: no se pudo completar la cuenta ({e})")
                finally:
                    self._cerrar_sesion()
            estado = "Detenido por el usuario. " if self._stop_event.is_set() else "Proceso terminado. "
            self.finished_signal.emit(estado + " | ".join(resultados))
        except Exception as e:
            self.finished_signal.emit(f"Error del proceso: {e}")
        finally:
            self._cerrar_navegador()

    # ------------------------------------------------------------------
    # Flujo principal por cuenta
    # ------------------------------------------------------------------
    def _procesar_cuenta(self, usuario, clave):
        nombre = self._iniciar_sesion(usuario, clave)
        if nombre is None:
            return usuario, 0, 0
        self.log(f"Cuenta {usuario}: {nombre}")

        notificaciones = 0
        # El emergente sale al iniciar sesión cuando hay Notificaciones obligatorias.
        if self._hay_popup_notificaciones():
            self.log(f"{nombre}: aviso emergente detectado; se cierra para ver las notificaciones.")
            self._cerrar_popup()
            self._stop_event.wait(2)
            notificaciones = self._procesar_notificaciones(nombre)
        else:
            self.log(f"{nombre}: no apareció el aviso emergente; se continúa con los mensajes.")
            if self._visible(XPATH_ALERTA, 5):
                self._click(XPATH_ALERTA)
                self._stop_event.wait(3)

        revisados, eliminados = self._procesar_mensajes(usuario, nombre)
        if notificaciones == 0 and revisados == 0 and not self._stop_event.is_set():
            self.log(f"{nombre}: sin notificaciones ni mensajes; se pasa a la siguiente cuenta.")
        if self.presentar_declaraciones is not None and not self._stop_event.is_set():
            self.log(f"{nombre}: iniciando las declaraciones en cero.")
            if not self.presentar_declaraciones(self._driver(), log=self.log):
                raise RuntimeError("no se pudieron completar todas las declaraciones en cero")
        return nombre, revisados, eliminados

    # ------------------------------------------------------------------
    # Inicio de sesión
    # ------------------------------------------------------------------
    def _iniciar_sesion(self, usuario, clave):
        driver = self._driver()
        driver.get(URL_LOGIN)

        campo_usuario = WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.XPATH, XPATH_USUARIO))
        )
        campo_usuario.clear()
        campo_usuario.send_keys(usuario)

        campo_clave = driver.find_element(By.XPATH, XPATH_CLAVE)
        campo_clave.clear()
        campo_clave.send_keys(clave)

        campo_token = self._visible(XPATH_TOKEN, 3)
        if campo_token is None:
            self._click(XPATH_ENTRAR)
            campo_token = self._visible(XPATH_TOKEN, 5)

        if campo_token is not None and not self._esperar_token(campo_token):
            return None

        contribuyente = self._visible(XPATH_CONTRIBUYENTE, 20)
        if contribuyente is None:
            raise RuntimeError("no se confirmó el inicio de sesión")
        self._sesion_activa = True
        return contribuyente.text.strip()

    def _esperar_token(self, campo_token):
        """Espera a que el usuario escriba el token/tarjeta y pulsa Continuar."""
        self.log(
            "La DGII solicita tarjeta o token digital. Escríbelo en el navegador; "
            f"Continuar se pulsará automáticamente. Tienes hasta {TIEMPO_ESPERA_TOKEN // 60} minutos."
        )
        try:
            campo_token.click()
        except WebDriverException:
            self.log("[AVISO] Haz clic manualmente en el campo de tarjeta/token para escribirlo.")

        limite = time.monotonic() + TIEMPO_ESPERA_TOKEN
        anterior = ""
        estable_desde = time.monotonic()
        while time.monotonic() < limite and not self._stop_event.is_set():
            try:
                actual = campo_token.get_attribute("value") or ""
            except WebDriverException:
                break
            ahora = time.monotonic()
            if actual and actual == anterior:
                if ahora - estable_desde >= TIEMPO_ESTABLE_TOKEN:
                    self._click(XPATH_CONTINUAR_TOKEN)
                    self.log("Token ingresado; se pulsó Continuar automáticamente.")
                    return True
            else:
                anterior = actual
                estable_desde = ahora
            self._stop_event.wait(0.5)

        if self._stop_event.is_set():
            return False
        raise TimeoutError("no se ingresó la tarjeta o token a tiempo")

    # ------------------------------------------------------------------
    # Notificaciones (no se pueden eliminar)
    # ------------------------------------------------------------------
    def _procesar_notificaciones(self, nombre):
        total = self._cantidad(XPATH_BADGE_NOTIFICACIONES)
        self.log(f"{nombre}: {total} notificaciones.")
        if total == 0 or not self._abrir_mensaje(1):
            return 0

        leidas = 1
        while not self._stop_event.is_set() and leidas < total:
            if self._cantidad(XPATH_BADGE_NOTIFICACIONES) == 0:
                break
            try:
                self._click(XPATH_SIGUIENTE)
            except (TimeoutException, NoSuchElementException):
                break
            self._stop_event.wait(2)
            leidas += 1
        self.log(f"{nombre}: {leidas} notificaciones leídas.")
        return leidas

    # ------------------------------------------------------------------
    # Mensajes (el usuario lee y decide)
    # ------------------------------------------------------------------
    def _procesar_mensajes(self, usuario, nombre):
        total = self._cantidad(XPATH_BADGE_MENSAJES)
        self.log(f"{nombre}: {total} mensajes.")
        if total == 0:
            return 0, 0

        if self._visible(XPATH_BOTON_MENSAJES, 3):
            self._click(XPATH_BOTON_MENSAJES)
            self._stop_event.wait(2)
        if not self._abrir_mensaje(1):
            self.log(f"{nombre}: no se encontró ningún mensaje en la tabla.")
            return 0, 0

        revisados = eliminados = conservados = 0
        while not self._stop_event.is_set() and revisados < total:
            self._decision = None
            self._decision_event.clear()
            self.review_signal.emit(usuario, nombre, revisados + 1, total)
            self._decision_event.wait()
            if self._stop_event.is_set():
                break

            if self._decision == "eliminar":
                if not self._eliminar_mensaje_actual():
                    self.log(f"{nombre}: no se confirmó el borrado; el mensaje sigue abierto.")
                    continue
                eliminados += 1
                revisados += 1
                self.log(f"{nombre}: mensaje eliminado.")
                if self._cantidad(XPATH_BADGE_MENSAJES) == 0:
                    break
                # Los mensajes conservados quedan al inicio de la tabla.
                if not self._abrir_mensaje(conservados + 1):
                    break
            else:
                conservados += 1
                revisados += 1
                self.log(f"{nombre}: mensaje conservado.")
                if revisados >= total:
                    break
                try:
                    self._click(XPATH_SIGUIENTE)
                except (TimeoutException, NoSuchElementException):
                    break
                self._stop_event.wait(2)

        return revisados, eliminados

    def _eliminar_mensaje_actual(self):
        driver = self._driver()
        try:
            boton = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, XPATH_ELIMINAR))
            )
            boton.click()
        except (TimeoutException, WebDriverException):
            return False

        try:
            alerta = WebDriverWait(driver, 3).until(EC.alert_is_present())
            self.log(f"Confirmación de la página: \"{alerta.text}\"; se acepta.")
            alerta.accept()
        except TimeoutException:
            try:
                ActionChains(driver).send_keys(Keys.ENTER).perform()
            except WebDriverException:
                return False

        try:
            WebDriverWait(driver, 10).until(EC.staleness_of(boton))
        except TimeoutException:
            return False
        return True

    # ------------------------------------------------------------------
    # Auxiliares
    # ------------------------------------------------------------------
    def _driver(self):
        if self.driver is None:
            raise RuntimeError("el navegador no está disponible")
        return self.driver

    def _abrir_mensaje(self, indice):
        """Abre el mensaje de la fila `indice` de la tabla."""
        for xpath in xpaths_enlace_mensaje(indice):
            try:
                WebDriverWait(self._driver(), 6).until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                ).click()
                self._stop_event.wait(2)
                return True
            except (TimeoutException, WebDriverException):
                continue
        return False

    def _hay_popup_notificaciones(self, espera=10):
        """True si aparece el emergente (lblMensaje) o su botón de cerrar."""
        driver = self._driver()

        def popup_presente(d):
            for xpath in (XPATH_POPUP, XPATH_CERRAR_POPUP):
                if any(e.is_displayed() for e in d.find_elements(By.XPATH, xpath)):
                    return True
            return False

        try:
            return bool(WebDriverWait(driver, espera).until(popup_presente))
        except TimeoutException:
            return False

    def _cerrar_popup(self):
        driver = self._driver()
        boton = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, XPATH_CERRAR_POPUP))
        )
        try:
            boton.click()
        except WebDriverException:
            driver.execute_script("arguments[0].click();", boton)

    def _visible(self, xpath, espera):
        try:
            return WebDriverWait(self._driver(), espera).until(
                EC.visibility_of_element_located((By.XPATH, xpath))
            )
        except TimeoutException:
            return None

    def _click(self, xpath, espera=10):
        WebDriverWait(self._driver(), espera).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        ).click()

    def _cantidad(self, xpath):
        """Número mostrado en un badge; 0 si no existe o no es legible."""
        try:
            badge = WebDriverWait(self._driver(), 5).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
        except TimeoutException:
            return 0
        digitos = "".join(c for c in badge.text if c.isdigit())
        return int(digitos) if digitos else 0

    def _abrir_navegador(self):
        options = Options()
        options.add_argument('--disable-gpu')
        options.add_argument('--no-sandbox')
        options.add_argument('--start-maximized')
        self.driver = webdriver.Chrome(options=options)

    def _cerrar_sesion(self):
        if self.driver is None or not self._sesion_activa:
            return
        try:
            self._click(XPATH_SALIR, 5)
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, XPATH_USUARIO))
            )
            self._sesion_activa = False
            self.log("Sesión cerrada correctamente.")
            self._stop_event.wait(2)
        except (TimeoutException, WebDriverException):
            self.log("[AVISO] No se pudo encontrar el botón de salir.")

    def _cerrar_navegador(self):
        if self.driver:
            try:
                self.driver.quit()
                self.log("Navegador cerrado.")
            except Exception:
                pass
            self.driver = None


# ======================================================================
# Interfaz gráfica con PySide6
# ======================================================================
class MainWindow(QMainWindow):
    def __init__(self, presentar_declaraciones=None):
        super().__init__()
        self.presentar_declaraciones = presentar_declaraciones
        titulo = "Mensajes y Declaraciones en Cero" if presentar_declaraciones else "Automatización de Mensajes"
        self.setWindowTitle(f"DGII - {titulo}")
        self.setMinimumSize(800, 700)
        self.worker = None
        self.resultado_proceso = ""
        self.rncs = []
        self.nombres = {}
        self.seleccionados = set()
        self.datos_validos = False
        self.revision_pendiente = False
        self.segundos_restantes = 0
        self.timer_revision = QTimer(self)
        self.timer_revision.timeout.connect(self._actualizar_cuenta_regresiva)
        self._construir_ui()
        self._cargar_contribuyentes()

    def _construir_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        self.setStyleSheet("""
            QWidget { background: #111827; color: #e5e7eb; font-size: 13px; }
            QLineEdit, QSpinBox, QTextEdit, QTableWidget {
                background: #1f2937; border: 1px solid #374151;
                border-radius: 5px; padding: 5px;
            }
            QHeaderView::section { background: #374151; color: #f9fafb; padding: 6px; border: 0; }
            QPushButton { background: #475569; color: white; border: 0; border-radius: 5px; padding: 8px 12px; }
            QPushButton:hover { background: #64748b; }
            QPushButton:disabled { color: #6b7280; background: #1f2937; }
            QPushButton#iniciar { background: #2563eb; color: white; }
            QPushButton#iniciar:disabled { background: #1f2937; color: #6b7280; }
            QTableWidget { gridline-color: #374151; alternate-background-color: #263345; }
            QTableWidget::item:checked { background: #10b981; color: white; }
            QCheckBox { spacing: 8px; }
            QTableWidget::indicator, QCheckBox::indicator {
                width: 16px; height: 16px; border: 1px solid #94a3b8;
                border-radius: 3px; background: white;
            }
            QTableWidget::indicator:checked, QCheckBox::indicator:checked {
                background: #10b981; border: 3px solid white;
                width: 12px; height: 12px;
            }
            QCheckBox::indicator:indeterminate {
                background: #64748b; border: 3px solid white;
                width: 12px; height: 12px;
            }
        """)

        titulo = QHBoxLayout()
        titulo.addWidget(QLabel("<b>Contribuyentes</b>"))
        titulo.addStretch()
        self.btn_registrar = QPushButton("+ Registrar")
        self.btn_registrar.clicked.connect(self._registrar_contribuyente)
        titulo.addWidget(self.btn_registrar)
        layout.addLayout(titulo)

        self.busqueda = QLineEdit()
        self.busqueda.setPlaceholderText("Buscar por nombre o RNC")
        self.busqueda.textChanged.connect(self._filtrar_contribuyentes)
        layout.addWidget(self.busqueda)

        seleccion = QHBoxLayout()
        self.seleccionar_visibles = QCheckBox("Seleccionar resultados visibles")
        self.seleccionar_visibles.setTristate(True)
        self.seleccionar_visibles.clicked.connect(self._alternar_visibles)
        seleccion.addWidget(self.seleccionar_visibles)
        self.etiqueta_seleccion = QLabel()
        seleccion.addWidget(self.etiqueta_seleccion)
        seleccion.addStretch()
        self.btn_deseleccionar = QPushButton("Deseleccionar todo")
        self.btn_deseleccionar.clicked.connect(self._deseleccionar_todo)
        seleccion.addWidget(self.btn_deseleccionar)
        self.btn_eliminar_clientes = QPushButton("Eliminar seleccionados")
        self.btn_eliminar_clientes.clicked.connect(self._eliminar_contribuyentes)
        seleccion.addWidget(self.btn_eliminar_clientes)
        layout.addLayout(seleccion)

        self.tabla = QTableWidget(0, 3)
        self.tabla.setHorizontalHeaderLabels(["Seleccionar", "Nombre", "RNC"])
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.itemChanged.connect(self._cambiar_seleccion)
        layout.addWidget(self.tabla, 3)

        opciones = QHBoxLayout()
        opciones.addWidget(QLabel("Pausa para leer cada mensaje (segundos):"))
        self.input_segundos = QSpinBox()
        self.input_segundos.setRange(0, 300)
        self.input_segundos.setValue(5)
        opciones.addWidget(self.input_segundos)
        opciones.addStretch()
        layout.addLayout(opciones)

        botones = QHBoxLayout()
        self.btn_iniciar = QPushButton("▶  Iniciar Proceso")
        self.btn_iniciar.setObjectName("iniciar")
        self.btn_iniciar.clicked.connect(self._iniciar_proceso)

        self.btn_detener = QPushButton("■  Detener")
        self.btn_detener.clicked.connect(self._detener_proceso)
        self.btn_detener.setEnabled(False)

        self.btn_eliminar = QPushButton("Eliminar mensaje leído")
        self.btn_eliminar.clicked.connect(lambda: self._decidir_mensaje("eliminar"))
        self.btn_eliminar.setEnabled(False)

        self.btn_conservar = QPushButton("Conservar y siguiente")
        self.btn_conservar.clicked.connect(lambda: self._decidir_mensaje("conservar"))
        self.btn_conservar.setEnabled(False)

        botones.addWidget(self.btn_iniciar)
        botones.addWidget(self.btn_detener)
        botones.addWidget(self.btn_eliminar)
        botones.addWidget(self.btn_conservar)
        layout.addLayout(botones)

        layout.addWidget(QLabel("Registro de actividad:"))
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        layout.addWidget(self.log_area, 2)

    def _cargar_contribuyentes(self):
        try:
            self.rncs, self.nombres = cargar_contribuyentes()
        except (OSError, ValueError) as error:
            self.datos_validos = False
            self._agregar_log(f"[ERROR] No se pudieron cargar los contribuyentes: {error}")
            self._actualizar_controles()
            return
        self.datos_validos = True
        self.seleccionados.intersection_update(self.rncs)
        self.tabla.setSortingEnabled(False)
        self.tabla.blockSignals(True)
        self.tabla.setRowCount(len(self.rncs))
        for fila, rnc in enumerate(self.rncs):
            # Columna 0: Checkbox (más visible)
            casilla_check = QTableWidgetItem()
            casilla_check.setData(Qt.ItemDataRole.UserRole, rnc)
            casilla_check.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable
            )
            casilla_check.setCheckState(
                Qt.CheckState.Checked if rnc in self.seleccionados else Qt.CheckState.Unchecked
            )
            casilla_check.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla.setItem(fila, 0, casilla_check)
            
            # Columna 1: Nombre del contribuyente
            casilla_nombre = QTableWidgetItem(self.nombres.get(rnc, "") or "Sin nombre")
            casilla_nombre.setFlags(casilla_nombre.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.tabla.setItem(fila, 1, casilla_nombre)
            
            # Columna 2: RNC
            casilla_rnc = QTableWidgetItem(rnc)
            casilla_rnc.setFlags(casilla_rnc.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            casilla_rnc.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabla.setItem(fila, 2, casilla_rnc)
            
            # Aumentar altura de la fila para mejor visualización
            self.tabla.setRowHeight(fila, 32)
            
        self.tabla.blockSignals(False)
        self.tabla.setSortingEnabled(True)
        self._filtrar_contribuyentes()

    def _celda(self, fila, columna):
        item = self.tabla.item(fila, columna)
        if item is None:
            raise RuntimeError(f"Falta la celda de la tabla en fila {fila}, columna {columna}.")
        return item

    def _filtrar_contribuyentes(self, _texto=None):
        texto = self.busqueda.text().strip().casefold()
        for fila in range(self.tabla.rowCount()):
            nombre = self._celda(fila, 1).text().casefold()
            rnc = self._celda(fila, 2).text().casefold()
            self.tabla.setRowHidden(fila, texto not in nombre and texto not in rnc)
        self._actualizar_controles()

    def _visibles(self):
        return {
            self._celda(fila, 0).data(Qt.ItemDataRole.UserRole)
            for fila in range(self.tabla.rowCount()) if not self.tabla.isRowHidden(fila)
        }

    def _actualizar_controles(self):
        visibles = self._visibles()
        marcados = len(visibles & self.seleccionados)
        estado = Qt.CheckState.Unchecked
        if marcados:
            estado = Qt.CheckState.Checked if marcados == len(visibles) else Qt.CheckState.PartiallyChecked
        self.seleccionar_visibles.blockSignals(True)
        self.seleccionar_visibles.setCheckState(estado)
        self.seleccionar_visibles.blockSignals(False)
        activos = self.datos_validos and not (self.worker and self.worker.isRunning())
        self.seleccionar_visibles.setEnabled(bool(visibles) and activos)
        self.tabla.setEnabled(activos)
        self.busqueda.setEnabled(activos)
        self.btn_registrar.setEnabled(activos)
        self.btn_deseleccionar.setEnabled(bool(self.seleccionados) and activos)
        self.btn_eliminar_clientes.setEnabled(bool(self.seleccionados) and activos)
        self.btn_iniciar.setEnabled(bool(self.seleccionados) and activos)
        self.etiqueta_seleccion.setText(
            f"{len(self.seleccionados)} seleccionados ({len(self.seleccionados - visibles)} ocultos)"
        )

    def _cambiar_seleccion(self, item):
        if item.column() != 0:
            return
        rnc = item.data(Qt.ItemDataRole.UserRole)
        if item.checkState() == Qt.CheckState.Checked:
            self.seleccionados.add(rnc)
        else:
            self.seleccionados.discard(rnc)
        self._actualizar_controles()

    def _alternar_visibles(self):
        visibles = self._visibles()
        if visibles <= self.seleccionados:
            self.seleccionados.difference_update(visibles)
        else:
            self.seleccionados.update(visibles)
        self._reflejar_seleccion()

    def _deseleccionar_todo(self):
        self.seleccionados.clear()
        self._reflejar_seleccion()

    def _reflejar_seleccion(self):
        senales_bloqueadas = self.tabla.blockSignals(True)
        try:
            for fila in range(self.tabla.rowCount()):
                item = self._celda(fila, 0)
                item.setCheckState(
                    Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in self.seleccionados
                    else Qt.CheckState.Unchecked
                )
        finally:
            self.tabla.blockSignals(senales_bloqueadas)
        self._actualizar_controles()

    def _resumen_seleccion(self, rncs):
        lineas = [f"{self.nombres.get(rnc, '') or 'Sin nombre'} — {rnc}" for rnc in rncs[:10]]
        if len(rncs) > 10:
            lineas.append(f"... y {len(rncs) - 10} más.")
        return "\n".join(lineas)

    def _registrar_contribuyente(self):
        dialogo = RegistroContribuyente(self)
        while dialogo.exec() == QDialog.DialogCode.Accepted:
            nombre = dialogo.nombre.text().strip()
            rnc = dialogo.rnc.text().strip()
            clave = dialogo.clave.text()
            if not nombre or not rnc.isascii() or not rnc.isdigit() or len(rnc) not in (9, 11) or not clave.strip():
                QMessageBox.warning(self, "Datos inválidos", "Indica nombre, RNC de 9 o cédula de 11 dígitos y clave.")
                continue
            if rnc in self.rncs:
                QMessageBox.warning(self, "RNC duplicado", "Este contribuyente ya está registrado.")
                continue
            try:
                clave_anterior = keyring.get_password(SERVICIO_KEYRING, rnc)
            except Exception as error:
                QMessageBox.critical(self, "Error de credenciales", f"No se pudo consultar la clave: {error}")
                return
            if clave_anterior is not None and QMessageBox.question(
                self, "Clave existente",
                "Ya existe una clave guardada para este RNC. ¿Deseas reemplazarla?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            ) != QMessageBox.StandardButton.Yes:
                return
            try:
                keyring.set_password(SERVICIO_KEYRING, rnc, clave)
            except Exception as error:
                QMessageBox.critical(self, "Error de credenciales", f"No se pudo guardar la clave: {error}")
                return
            try:
                guardar_contribuyentes(self.rncs + [rnc], {**self.nombres, rnc: nombre})
            except OSError as error:
                try:
                    if clave_anterior is None:
                        keyring.delete_password(SERVICIO_KEYRING, rnc)
                    else:
                        keyring.set_password(SERVICIO_KEYRING, rnc, clave_anterior)
                except Exception as restauracion:
                    QMessageBox.critical(self, "Error al registrar", f"{error}\nNo se pudo restaurar la clave: {restauracion}")
                    self._cargar_contribuyentes()
                    return
                QMessageBox.critical(self, "Error al registrar", str(error))
                self._cargar_contribuyentes()
                return
            self._cargar_contribuyentes()
            self._agregar_log(f"Contribuyente registrado: {nombre} ({rnc}).")
            return

    def _eliminar_contribuyentes(self):
        rncs = [rnc for rnc in self.rncs if rnc in self.seleccionados]
        if not rncs:
            return
        dialogo = QMessageBox(self)
        dialogo.setIcon(QMessageBox.Icon.Warning)
        dialogo.setWindowTitle("Eliminar contribuyentes")
        dialogo.setText(f"¿Eliminar {len(rncs)} contribuyentes seleccionados, incluidos los ocultos?")
        dialogo.setInformativeText(self._resumen_seleccion(rncs))
        borrar_claves = QCheckBox("Eliminar también las claves guardadas")
        dialogo.setCheckBox(borrar_claves)
        dialogo.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        dialogo.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if dialogo.exec() != QMessageBox.StandardButton.Yes:
            return
        try:
            guardar_contribuyentes(
                [rnc for rnc in self.rncs if rnc not in self.seleccionados],
                {rnc: nombre for rnc, nombre in self.nombres.items() if rnc not in self.seleccionados},
            )
        except OSError as error:
            QMessageBox.critical(self, "Error al eliminar", f"No se pudo actualizar la lista: {error}")
            self._cargar_contribuyentes()
            return
        errores = []
        if borrar_claves.isChecked():
            for rnc in rncs:
                try:
                    if keyring.get_password(SERVICIO_KEYRING, rnc) is not None:
                        keyring.delete_password(SERVICIO_KEYRING, rnc)
                except Exception as error:
                    errores.append(f"{rnc}: {error}")
        self._cargar_contribuyentes()
        self._agregar_log(f"Se eliminaron {len(rncs)} contribuyentes de la lista.")
        if errores:
            QMessageBox.warning(self, "Claves no eliminadas", "Se eliminaron los contribuyentes, pero falló el borrado de estas claves:\n" + "\n".join(errores))

    # ------------------------------------------------------------------
    def _iniciar_proceso(self):
        rncs = [rnc for rnc in self.rncs if rnc in self.seleccionados]
        if not rncs:
            self._agregar_log("[ERROR] Selecciona al menos un contribuyente.")
            return

        cuentas = []
        sin_clave = []
        for rnc in rncs:
            try:
                clave = keyring.get_password(SERVICIO_KEYRING, rnc)
            except Exception as e:
                self._agregar_log(f"[ERROR] No se pudo consultar el keyring: {e}")
                return
            if clave:
                cuentas.append((rnc, clave))
            else:
                sin_clave.append(rnc)
        if not cuentas:
            self._agregar_log("[ERROR] Ningún contribuyente seleccionado tiene clave guardada.")
            return

        aviso = f"Se procesarán {len(cuentas)} contribuyentes:\n{self._resumen_seleccion([rnc for rnc, _ in cuentas])}"
        if sin_clave:
            aviso += f"\n\nSe omitirán {len(sin_clave)} sin clave:\n{self._resumen_seleccion(sin_clave)}"
        if QMessageBox.question(
            self, "Confirmar proceso", aviso,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        self.log_area.clear()
        self._agregar_log(f"Iniciando {len(cuentas)} cuentas; {len(sin_clave)} sin clave guardada se omitirán.")
        self.btn_iniciar.setEnabled(False)
        self.btn_detener.setEnabled(True)
        self.input_segundos.setEnabled(False)
        self.worker = AutomationWorker(
            cuentas,
            self.input_segundos.value(),
            presentar_declaraciones=self.presentar_declaraciones,
        )
        self.worker.log_signal.connect(self._agregar_log)
        self.worker.review_signal.connect(self._mostrar_revision)
        self.worker.finished_signal.connect(self._guardar_resultado_proceso)
        self.worker.finished.connect(self._proceso_finalizado)
        self.worker.start()
        self._actualizar_controles()

    def _detener_proceso(self):
        if self.worker and self.worker.isRunning():
            self.worker.detener()
            self._agregar_log("Se detendrá al terminar el mensaje actual.")
            self.btn_detener.setEnabled(False)

    def _mostrar_revision(self, rnc, nombre, numero, total):
        self.revision_pendiente = True
        self.segundos_restantes = self.input_segundos.value()
        self._agregar_log(f"\n{nombre} ({rnc}) | Mensaje {numero} de {total}")
        self._agregar_log("Lee el mensaje en el navegador y luego elige Eliminar o Conservar.")
        self.btn_eliminar.setEnabled(False)
        self.btn_conservar.setEnabled(False)
        if self.segundos_restantes == 0:
            self._habilitar_decision()
        else:
            self._agregar_log(f"Decisión disponible en {self.segundos_restantes} segundos.")
            self.timer_revision.start(1000)

    def _actualizar_cuenta_regresiva(self):
        self.segundos_restantes -= 1
        if self.segundos_restantes <= 0:
            self.timer_revision.stop()
            self._habilitar_decision()

    def _habilitar_decision(self):
        self.btn_eliminar.setEnabled(True)
        self.btn_conservar.setEnabled(True)

    def _decidir_mensaje(self, decision):
        if self.revision_pendiente and self.worker:
            self.revision_pendiente = False
            self.timer_revision.stop()
            self.btn_eliminar.setEnabled(False)
            self.btn_conservar.setEnabled(False)
            self.worker.decidir(decision)

    def _guardar_resultado_proceso(self, mensaje):
        self.resultado_proceso = mensaje

    def _proceso_finalizado(self):
        self.timer_revision.stop()
        self.revision_pendiente = False
        self._agregar_log(f"\n{self.resultado_proceso}")
        self.btn_detener.setEnabled(False)
        self.btn_eliminar.setEnabled(False)
        self.btn_conservar.setEnabled(False)
        self.input_segundos.setEnabled(True)
        self.worker = None
        self._actualizar_controles()

    def _agregar_log(self, texto):
        self.log_area.append(texto)
        bar = self.log_area.verticalScrollBar()
        bar.setValue(bar.maximum())

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(
                self, "Proceso en curso",
                "Detén el proceso y espera a que termine antes de cerrar la ventana.",
            )
            event.ignore()
            return
        super().closeEvent(event)


# ======================================================================
# Punto de entrada
# ======================================================================
def main(presentar_declaraciones=None):
    app = QApplication(sys.argv)
    ventana = MainWindow(presentar_declaraciones=presentar_declaraciones)
    ventana.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
