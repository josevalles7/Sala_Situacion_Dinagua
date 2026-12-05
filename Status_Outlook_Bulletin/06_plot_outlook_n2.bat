@echo off
set "CONDA_ENV=HydroSOS"
set "SCRIPTS_DIR=python_scripts"
set "DEFAULT_FOLDER=waterbalance/balance_hidrico_regional/output_modelo/esp"

cd /d "%~dp0"

:: 1. Mensaje de bienvenida dinamico
echo ========================================================
echo       GENERACION DE GRAFICOS Y TERCILES PERSPECTIVAS (N2)
echo                       HYDROSOS
echo ========================================================
echo   Entorno Conda : %CONDA_ENV%
echo   Procesos      : Graficos de cuenca + Calculo de terciles
echo ========================================================
echo.

:: 2. Captura de parametros del usuario
set /p "codcuenca_n2=Ingrese el codigo cuenca nivel 2 que desea graficar: "
echo.
set /p "end_date=Ingrese fecha de analisis (YYYY-MM-01): "
echo.
echo Ruta por defecto (relativa a la raiz del proyecto): %DEFAULT_FOLDER%
set /p "forecast_folder=Ingrese la ruta de salidas del modelo (Enter para defecto): "
if "%forecast_folder%"=="" set "forecast_folder=%DEFAULT_FOLDER%"
echo.

:: Limpiar comillas si el usuario arrastro la carpeta a la consola
set "forecast_folder=%forecast_folder:"=%"

:: Quitar barra final (\ o /) para evitar que \" escape las comillas en Python
if "%forecast_folder:~-1%"=="\" set "forecast_folder=%forecast_folder:~0,-1%"
if "%forecast_folder:~-1%"=="/" set "forecast_folder=%forecast_folder:~0,-1%"

:: 3. Activacion de Conda (PATH o busqueda local portable)
call conda activate %CONDA_ENV% 2>nul
if %errorlevel% neq 0 (
    echo [INFO] Buscando instalacion local de Conda...
    if exist "%USERPROFILE%\anaconda3\Scripts\activate.bat" (
        call "%USERPROFILE%\anaconda3\Scripts\activate.bat" %CONDA_ENV%
    ) else if exist "%USERPROFILE%\miniconda3\Scripts\activate.bat" (
        call "%USERPROFILE%\miniconda3\Scripts\activate.bat" %CONDA_ENV%
    ) else if exist "%ProgramData%\anaconda3\Scripts\activate.bat" (
        call "%ProgramData%\anaconda3\Scripts\activate.bat" %CONDA_ENV%
    ) else if exist "%ProgramData%\miniconda3\Scripts\activate.bat" (
        call "%ProgramData%\miniconda3\Scripts\activate.bat" %CONDA_ENV%
    ) else (
        echo [ERROR] No se encontro Conda ni en PATH ni en las rutas estandar.
        pause
        exit /b 1
    )
)

echo [OK] Entorno "%CONDA_ENV%" activado.
echo.

:: 4. Ejecucion de la cadena de scripts
echo [1/2] Generando graficos para el pronostico hidrologico...
python "%SCRIPTS_DIR%\plot_outlook_codcuenca_n2.py" "%codcuenca_n2%" "%end_date%" "%forecast_folder%"
if %errorlevel% neq 0 (
    echo [ERROR] Fallo la generacion de graficos de la cuenca %codcuenca_n2%.
    pause
    exit /b %errorlevel%
)
echo.

echo [2/2] Calculando terciles perspectivas...
python "%SCRIPTS_DIR%\compute_outlook_terciles.py" "%end_date%" "%codcuenca_n2%" "%forecast_folder%"
if %errorlevel% neq 0 (
    echo [ERROR] Fallo el calculo de terciles perspectivas.
    pause
    exit /b %errorlevel%
)

:: 5. Mensaje de finalizacion
echo.
echo ========================================================
echo                 PROCESO FINALIZADO
echo ========================================================
echo Graficos y terciles procesados para cuenca: %codcuenca_n2%
echo Fecha de corte : %end_date%
echo Carpeta salidas: %forecast_folder%
echo ========================================================
pause