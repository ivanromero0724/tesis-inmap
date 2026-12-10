# InMAP Bogotá | Explorador fuente–receptor

Prototipo de la tesis de maestría. Explora los efectos de reducir las emisiones de PM₂.₅ primario en una sola celda emisora, manteniendo constantes las demás fuentes. Escenario base de 2018.

## Ejecutar

```bash
pip install -r requirements.txt
streamlit run app.py
```

En Streamlit Community Cloud, selecciona este repositorio, la rama main y app.py.

## Datos

El aplicativo carga automáticamente los insumos cuando están disponibles en estas rutas del repositorio. Si faltan, también se pueden cargar desde la interfaz:

- data/MALLA_VARIABLES.gpkg
- data/S_PM25_PM2_5_RED_05.csv

El GeoPackage requiere celda_id, Bogota, PM2_5_E_base_2018, PM25_base, pob_sc_bog y geometría. El CSV requiere celda_id_receptora como índice y columnas identificadas por las celdas emisoras. Ambas dimensiones deben coincidir con las celdas Bogota = 1.

## Cálculo

Para una fuente j y una fracción q de reducción: d_i = S_ij * E_j * q. La concentración resultante es C_i - d_i. La matriz se expresa en (µg/m³)/(t/año), con disminuciones positivas. Se muestran sensibilidad, disminución de concentración y concentración resultante; mapa, indicadores, ranking de receptoras y descarga CSV.

Matriz de referencia: perturbación del 5%. Las demás reducciones se estiman bajo el supuesto de proporcionalidad; no se ejecuta InMAP en tiempo real. La cobertura se limita a las receptoras incluidas en la matriz (77 en los datos iniciales). La escala de color se adapta a cada escenario. No incluye todavía estimación sanitaria ni optimización.
