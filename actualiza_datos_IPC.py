import pandas as pd
import numpy as np
import xlrd 
import urllib.request
import os
from pathlib import Path

def read_ipc_from_xls(filename, start_date="2017-01-01"):
    """
    Lee valores de IPC desde archivo XLS y retorna DataFrame
    """
    # Leer archivo XLS
    workbook = xlrd.open_workbook(filename)
    sheet = workbook.sheet_by_name("Índices IPC Cobertura Nacional")
    
    # Extraer valores
    ipc_values = []
    for col in range(2, sheet.ncols):
        value = sheet.cell_value(9, col)
        if value:
            ipc_values.append(value)
    
    # Crear fechas y DataFrame
    ipc_dates = pd.date_range(start=start_date, periods=len(ipc_values), freq='MS')
    
    ipc = pd.read_csv("datos/ipc_crudo.csv", parse_dates=["fecha"])
    ultimo_indice = ipc["indice"].iloc[-1]
    ipc_values = [x * ultimo_indice/100 for x in ipc_values]
    ipc2 = pd.DataFrame({"fecha": ipc_dates, "indice": ipc_values})
    ipc = pd.concat([ipc, ipc2], ignore_index=True)

    return ipc

# INDEC ya no publica los archivos mensuales sh_ipc_MM_YY.xls en esa ruta.
# En su lugar mantiene este archivo único con la serie completa (misma hoja
# "Índices IPC Cobertura Nacional" y misma estructura que los mensuales).
SERIES_FILE = "sh_ipc_divisiones.xls"

def download_ipc_file(filename, data_dir):
    """
    Downloads IPC file from INDEC website
    """
    url = f"https://www.indec.gob.ar/ftp/cuadros/economia/{filename}"
    temp_path = data_dir / (filename + ".tmp")
    dest_path = data_dir / filename
    try:
        urllib.request.urlretrieve(url, temp_path)
        # Verify it's a valid Excel file before replacing the previous one
        try:
            xlrd.open_workbook(temp_path)
        except Exception as e:
            print(f"Downloaded file is not valid: {e}")
            return False
        os.replace(temp_path, dest_path)
        return True
    except Exception as e:
        print(f"Error downloading {filename}: {e}")
        return False
    finally:
        if temp_path.exists():
            temp_path.unlink()

def update_ipc_data(df):
    """
    Actualiza datos de IPC si es necesario
    """
    data_dir = Path("datos")
    data_dir.mkdir(exist_ok=True)

    series_path = data_dir / SERIES_FILE

    # Descargar la serie actualizada desde INDEC
    print(f"Descargando serie IPC actualizada: {SERIES_FILE}...")
    downloaded = download_ipc_file(SERIES_FILE, data_dir)

    # Si falla la descarga y no hay serie local, usar el último archivo mensual que quedó guardado
    if not series_path.exists():
        legacy_path = None
        try:
            with open("version_IPC.txt", "r") as f:
                legacy_file = f.read().strip()
            legacy_path = data_dir / legacy_file
        except FileNotFoundError:
            pass

        if legacy_path is not None and legacy_path.exists():
            print(f"No se pudo descargar la serie. Usando archivo local {legacy_path.name}...")
            series_path = legacy_path
        else:
            print(f"No se pudo descargar {SERIES_FILE} y no hay datos locales disponibles")
            return None

    if downloaded:
        # Update version file only if the downloaded file is valid
        with open("version_IPC.txt", "w") as f:
            f.write(SERIES_FILE)

    # Leer IPC actual
    try:
        ipc = read_ipc_from_xls(series_path)
    except Exception as e:
        print(f"Error leyendo archivo {series_path.name}: {e}")
        return None

    # Estimar meses faltantes si es necesario
    while ipc["fecha"].max() < df["fecha"].max():
        print(f"Falta dato de IPC para {(ipc['fecha'].max() + pd.DateOffset(months=1)).strftime('%Y-%m')}. Estimando...")
        ultimo_indice = ipc["indice"].iloc[-1] * (ipc["indice"].iloc[-1] / ipc["indice"].iloc[-2])
        siguiente_fecha = ipc["fecha"].max() + pd.DateOffset(months=1)
        ipc = pd.concat([ipc, pd.DataFrame({
            "fecha": [siguiente_fecha],
            "indice": [ultimo_indice]
        })], ignore_index=True)

    # Guardar datos actualizados
    ipc.to_csv(data_dir / "ipc_nuevo.csv", index=False)
    return ipc

def main():
    """
    Función principal
    """
    try:
        df = pd.read_csv("datos/crudo_cic.csv", parse_dates=["fecha"])
        ipc = update_ipc_data(df)
        if ipc is not None:
            print("Actualización de IPC completada exitosamente")
    except Exception as e:
        print(f"Error en el proceso: {e}")

if __name__ == "__main__":
    main()