# Mejora: Interfaz de Selección de Contribuyentes

## ¿Qué cambió?

Tabla de selección ahora tiene **3 columnas en lugar de 2**:

```
Antes (2 columnas):              Ahora (3 columnas):
┌────────────────────┬────┐     ┌────┬──────────────┬────┐
│ Nombre    ☑        │RNC │     │ ☑  │ Nombre       │RNC │
└────────────────────┴────┘     └────┴──────────────┴────┘
```

**Mejoras:**
- ✅ Checkbox más visible (primera columna)
- ✅ Filas 60% más grandes (32px) → más fácil hacer clic
- ✅ Mejor separación visual
- ✅ Mejor accesibilidad en dispositivos táctiles

## Cómo usar

```bash
python declaracionCeroDgii.py
```

Haz clic en la casilla ☑️ para marcar/desmarcar contribuyentes, luego presiona "▶ Iniciar Proceso".

## Archivo modificado

**eliminarMensajesDgii.py**
- Tabla redimensionada a 3 columnas (línea 561)
- Altura de filas aumentada a 32px
- Encabezados: `["", "Contribuyente", "RNC / cédula"]`

## Compatibilidad

✅ 100% compatible con código anterior  
✅ No se pierden datos  
✅ Claves siguen guardadas igual  
✅ Funcionalidad idéntica, solo mejor presentada
