# Guía: Nueva Interfaz de Selección de Contribuyentes

## 🎯 Objetivo

Facilitar la selección de contribuyentes/clientes para procesar declaraciones en cero en la DGII, con una interfaz visual más clara e intuitiva.

## ✨ Qué Cambió

### Antes ❌
- Tabla con 2 columnas: Nombre | RNC
- Checkbox integrado en la columna de nombre
- Difícil ver qué está seleccionado
- Espacio reducido para hacer clic

### Ahora ✅
- Tabla con 3 columnas: **☑️ Checkbox | Nombre | RNC**
- Checkbox prominente y fácil de ver en primera columna
- Altura aumentada (32px) para mejor accesibilidad
- Visual más claro y profesional

---

## 📋 Cómo Funciona

### 1️⃣ Abre la Aplicación
```bash
python declaracionCeroDgii.py
```

Verás la ventana principal con:
- Lista de todos tus contribuyentes
- Campo de búsqueda
- Botones de control

### 2️⃣ Selecciona Contribuyentes
Haz clic en la **casilla de verificación (☑️)** al lado del nombre del contribuyente.

**Opciones**:
- ☑️ Marcado (verde) = se va a procesar
- ☐ Desmarcado = no se va a procesar

### 3️⃣ (Opcional) Busca Clientes
Si tienes muchos clientes:
```
📝 Buscar por nombre o RNC
```
Escribe parte del nombre o RNC. La lista se filtrará automáticamente.

### 4️⃣ Acciones Rápidas

| Botón | Función |
|-------|---------|
| ☑ Seleccionar resultados visibles | Marca todos los que ves en la búsqueda |
| Deseleccionar todo | Desmarca todos sin excepción |
| Eliminar seleccionados | Elimina clientes de la lista (cuidado) |

### 5️⃣ Inicia el Proceso
Haz clic en **"▶ Iniciar Proceso"**

Se te pedirá confirmación:
```
¿Está seguro? Se procesarán estos clientes:
- ALTAGRACIA ESPINAL (00109491563)
- ANDRES ARANDA (501481808)
... (resto de clientes seleccionados)

[SI] [CANCELAR]
```

Haz clic en **[SI]** para confirmar.

---

## 🎮 Ejemplos de Uso

### Ejemplo 1: Procesar TODOS los Clientes
1. Abre la app → ves 20 clientes
2. Haz clic en "**Seleccionar resultados visibles**"
3. Verás todos los 20 con ☑️
4. Haz clic en "**▶ Iniciar Proceso**"
5. Se procesan automáticamente

### Ejemplo 2: Procesar Solo Algunos
1. Escribe "**JUAN**" en la búsqueda
2. Aparecen 2 clientes: Juan Bautista, Juan Villa
3. Haz clic en la casilla de **Juan Bautista** ✓
4. Haz clic en la casilla de **Juan Villa** ✓
5. Haz clic en "**▶ Iniciar Proceso**"
6. Se procesan solo esos 2

### Ejemplo 3: Deseleccionar Rápidamente
1. Tienes 15 clientes marcados (☑️)
2. Cambias de idea
3. Haz clic en "**Deseleccionar todo**"
4. Todos se desmarcan (☐)
5. Ahora marca solo los que necesites

---

## 🔍 Detalles de la Tabla

### Estructura Visual

```
┌─────────────────────────────────────────────────────────────┐
│  ☑  │ ALTAGRACIA ESPINAL              │ 00109491563         │
├─────┼──────────────────────────────────┼─────────────────────┤
│  ☐  │ ANDRES ARANDA                   │ 501481808           │
├─────┼──────────────────────────────────┼─────────────────────┤
│  ☑  │ HACIENDA FELICIDAD              │ 101594918           │
└─────┴──────────────────────────────────┴─────────────────────┘
```

### Columnas

| # | Nombre | Contenido | Función |
|---|--------|-----------|---------|
| 1 | (vacío) | ☑️ / ☐ Checkbox | Marcar/desmarcar para procesar |
| 2 | Contribuyente | Nombre del cliente | Identificar al cliente |
| 3 | RNC / cédula | Número de identificación | Referencia rápida |

---

## 🛠️ Funciones Principales

### Campo de Búsqueda
```
📝 Buscar por nombre o RNC
```

**Busca por**:
- Nombre completo o parcial: `JUAN`, `ALTAGRACIA`, `RODRIGUEZ`
- RNC completo o parcial: `001`, `501`, `00114`

**Mantiene selecciones**: Aunque el cliente no aparezca en la búsqueda, sigue marcado

### Contador de Selección
```
20 seleccionados (0 ocultos)
```

Muestra:
- Cuántos clientes están marcados en total
- Cuántos están ocultos por la búsqueda

### Pausa entre Mensajes
```
Pausa para leer cada mensaje (segundos): [5]
```

Tiempo que esperará en cada mensaje para que leas su contenido.
- 0 = sin pausa (muy rápido)
- 5 = pausa de 5 segundos (recomendado)
- 30+ = pausa larga (si necesitas revisar bien)

---

## ⚙️ Requisitos Previos

Antes de usar la app, asegúrate de:

1. ✅ Haber ejecutado `setup_credenciales_dgii.py`
   ```bash
   python setup_credenciales_dgii.py
   ```

2. ✅ Haber registrado tus clientes con sus claves
   - Nombre
   - RNC o cédula
   - Clave DGII

3. ✅ Tener archivo `config_nombres.json` con los nombres

---

## 📞 Qué Hace la App

Una vez que inicias el proceso:

1. **Login Automático** 🔐
   - Se conecta a DGII (https://www.dgii.gov.do)
   - Ingresa credenciales guardadas automáticamente

2. **Token/Tarjeta** (si aplica)
   - Si DGII lo solicita, debes escribirlo en el navegador
   - La app lo detecta automáticamente
   - Tienes 3 minutos para escribirlo

3. **Procesa Mensajes** 📨
   - Lee y elimina notificaciones pendientes
   - Lee y te pide confirmar cada mensaje

4. **Presenta Declaraciones** 📋
   - IR3: Impuesto sobre la Renta
   - 606: Compras
   - 607: Ventas
   - ITBIS: Impuesto sobre Transferencia de Bienes Industrializados

5. **Logout** 🚪
   - Cierra la sesión automáticamente

---

## ⚠️ Notas Importantes

### Claves
- Se guardan en **Windows Credential Manager** (seguro)
- NO se guardan en archivos de texto
- Solo tú tienes acceso (vinculado a tu usuario Windows)

### Datos
- El archivo `config_nombres.json` contiene solo nombres y RNC
- NO contiene claves nunca

### Internet
- Necesitas conexión a internet
- La app abre un navegador Chrome
- Debe haber acceso a dgii.gov.do

### Token/Tarjeta
- Si la DGII solicita token digital o tarjeta:
  - Verás un navegador esperando
  - Escribe el código en el campo
  - La app presiona "Continuar" automáticamente
  - Tienes 3 minutos (180 segundos)

---

## 🎓 Tutoriales Paso a Paso

### Tutorial 1: Mi Primer Uso

1. Abre PowerShell/CMD en la carpeta del proyecto
2. Ejecuta: `python declaracionCeroDgii.py`
3. Verás una ventana con tus clientes
4. Haz clic en la casilla de un cliente
5. Haz clic en "▶ Iniciar Proceso"
6. Confirma en el diálogo
7. ¡Listo! Se procesa automáticamente

### Tutorial 2: Procesar Solo Algunos Clientes

1. Abre la app: `python declaracionCeroDgii.py`
2. En el campo de búsqueda, escribe: `JUAN`
3. Aparecen los clientes con "JUAN" en el nombre
4. Haz clic en la casilla de los que quieras
5. Los demás (no visibles) se deseleccionarán automáticamente cuando hagas clic en "Deseleccionar todo"
6. Haz clic en "▶ Iniciar Proceso"

### Tutorial 3: Registrar Un Nuevo Cliente

1. Haz clic en "**+ Registrar**"
2. Completa el formulario:
   - **Nombre**: Nombre del cliente (ej: "Juan Perez")
   - **RNC**: Número de identificación (9 u 11 dígitos)
   - **Clave DGII**: Contraseña DGII del cliente
3. Haz clic en "**Guardar**"
4. ¡Listo! El cliente aparecerá en la lista

---

## 🐛 Solución de Problemas

### "No se ven los clientes"
- Verifica que `config_nombres.json` existe
- Verifica que tiene contenido válido JSON
- Reinicia la app

### "Falta la clave para un cliente"
- Haz clic en "**+ Registrar**" para agregar la clave
- O ejecuta `python setup_credenciales_dgii.py`

### "El navegador no se abre"
- Verifica que Chrome está instalado
- Verifica que tienes conexión a internet
- Reinicia la app

### "El token/tarjeta no se envía"
- Escribe manualmente en el navegador que ves
- Si no puedes escribir, da clic en el campo primero
- Tienes 3 minutos (180 segundos)

### "Se congela en un mensaje"
- Haz clic en "**■ Detener**" para cancelar
- Revisaré el navegador manualmente
- Reinicia la app

---

## 📊 Estados de Proceso

### Durante la Ejecución

```
Iniciando 5 cuentas; 0 sin clave guardada se omitirán.
Cuenta 00109491563: ALTAGRACIA ESPINAL
Aviso emergente detectado; se cierra para ver las notificaciones.
5 notificaciones.
5 notificaciones leídas.
5 mensajes.
Revisando mensaje 1 de 5...
✓ [Mensaje leído, esperando tu decisión...]
```

### Decisiones sobre Mensajes

Cuando un mensaje se abre, puedes:
- **Eliminar mensaje leído**: Lo borra de DGII
- **Conservar y siguiente**: Lo mantiene y pasa al siguiente

### Finalizados

```
Proceso terminado.
00109491563 (ALTAGRACIA ESPINAL): 5 revisados, 5 eliminados; declaraciones en cero procesadas
```

---

## 🎨 Interfaz Visual

### Colores
- **Fondo**: Gris oscuro (#111827)
- **Texto**: Gris claro (#e5e7eb)
- **Checkbox marcado**: Verde (#10b981)
- **Botones**: Gris (#374151)
- **Botón Iniciar**: Azul (#2563eb)

### Elementos
- **Tabla**: Filas de 32px de alto (accesible)
- **Búsqueda**: Campo en la parte superior
- **Contador**: Muestra cuántos seleccionados
- **Log**: Muestra lo que está haciendo en tiempo real

---

## 📝 Cambios Respecto a la Versión Anterior

| Aspecto | Antes | Ahora |
|---------|-------|-------|
| Columnas de tabla | 2 | 3 |
| Checkbox | Integrado en nombre | Primera columna |
| Altura de fila | Auto | 32px |
| Visualización | Compacta | Espaciosa |
| Accesibilidad | Media | Alta |

---

## ✅ Checklist Antes de Usar

- [ ] Python 3.7+ instalado
- [ ] Dependencias instaladas: `pip install -r requirements.txt`
- [ ] Credenciales guardadas: `python setup_credenciales_dgii.py`
- [ ] Archivo `config_nombres.json` existe
- [ ] Chrome instalado
- [ ] Internet disponible

---

## 📞 Soporte

Si tienes problemas:

1. **Verifica el LOG**: Mira qué dice el registro de actividad
2. **Reinicia**: Cierra y abre la app de nuevo
3. **Revisa credenciales**: Ejecuta `python setup_credenciales_dgii.py`
4. **Revisa archivos**: Verifica que `config_nombres.json` es válido

---

## 📚 Documentación Adicional

- **[CAMBIOS_INTERFAZ.md](CAMBIOS_INTERFAZ.md)**: Detalles de mejoras implementadas
- **[DEMO_INTERFAZ.md](DEMO_INTERFAZ.md)**: Visualización de cómo se ve
- **[CAMBIOS_TECNICOS.md](CAMBIOS_TECNICOS.md)**: Detalles técnicos para desarrolladores
- **[README.md](README.md)**: Información general del proyecto

---

**Versión**: 2.0  
**Fecha de actualización**: 2026-12-04  
**Estado**: ✅ Listo para usar

¡Disfruta la nueva interfaz! 🎉
