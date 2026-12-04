# Declaraciones en cero DGII

## Iniciar

Instala las dependencias de `requirements.txt` y ejecuta:

```powershell
python declaracionCeroDgii.py
```

Marca la casilla junto al nombre de cada contribuyente y pulsa «Iniciar
Proceso»: se procesarán únicamente los seleccionados, después de confirmar.
La ventana permite buscar por nombre o RNC. La casilla superior afecta solo a los resultados
visibles; las selecciones ocultas se conservan. «Deseleccionar todo» limpia
toda la selección. Los clientes sin clave se identifican y se omiten.

El proceso existente también revisa mensajes y puede solicitar el token en el
navegador. Para cerrar la aplicación durante un proceso, pulsa «Detener» y
espera a que termine.

## Registrar y eliminar

«Registrar» solicita nombre, RNC o cédula y clave DGII. La clave se guarda en el
administrador de credenciales del sistema, no en los archivos JSON. Para
eliminar contribuyentes, selecciónalos y confirma; borrar sus claves es una
opción independiente, desmarcada por defecto.

Los RNC siguen almacenados como lista de texto en `config_rnc.json`, o en
`config_rncs.json` si el primero no existe. Los nombres se guardan por RNC en
`config_nombres.json`. Si no existe ninguno de los archivos de lista, la
aplicación carga los RNC desde las claves de `config_nombres.json`. Si hay una
lista, esta determina qué contribuyentes aparecen y sus nombres se buscan en el
archivo de nombres. Solo necesitas una de las dos variantes de la lista; si
están las dos, se usa `config_rnc.json`. Estos archivos contienen información
de clientes: protégelos y haz copias de seguridad apropiadas. Las claves del
administrador de credenciales requieren su propia estrategia de respaldo.

Aunque `.gitignore` excluye estos archivos, `config_rnc.json` ya está bajo
seguimiento de Git en este repositorio; ignorarlo no lo retira del seguimiento
ni de su historial.

## Ejecutable para Windows

Para generar una versión actualizada, instala PyInstaller en el entorno de
Python y ejecuta:

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name DeclaracionesDGII declaracionCeroDgii.py
```

El ejecutable se genera en `dist`. Copia junto a él la lista de RNC y
`config_nombres.json`; no los incluyas dentro del ejecutable. La aplicación
guarda los cambios en esa misma carpeta, que debe permitir escritura.
Las claves permanecen en el administrador de credenciales del usuario de
Windows y no se trasladan con los JSON.

## Pruebas

```powershell
python -m unittest -v test_contribuyentes
```

Las pruebas usan archivos y credenciales simulados; no envían declaraciones.
