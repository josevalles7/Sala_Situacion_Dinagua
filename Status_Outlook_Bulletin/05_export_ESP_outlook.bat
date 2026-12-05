@echo off
set "CONDA_ENV=HydroSOS"
set "SCRIPT_NAME=python_scripts\outlook_tertiles.py"
set "DEFAULT_FOLDER=./waterbalance/balance_hidrico_regional/output_modelo/esp"

cd /d "%~dp0"

:: 1. Mensaje de bienvenida dinamico
echo ========================================================
echo       PRONOSTICO POR TERCILOS (OUTLOOK 1, 2 Y 3M)
echo                       HYDROSOS
echo ========================================================
echo   Entorno Conda : %CONDA_ENV%
echo   Script Python : %SCRIPT_NAME%
echo ========================================================
echo.

:: 2. Captura de parametros del usuario (ya no pide leadtime)
set /p "end_date=Ingrese fecha de analisis (YYYY-MM-01): "
echo.
echo Ruta por defecto: %DEFAULT_FOLDER%
set /p "folder_path=Ingrese la ruta de salidas ESP (Enter para usar defecto): "
if "%folder_path%"=="" set "folder_path=%DEFAULT_FOLDER%"
echo.

:: Limpiar comillas y barra final (\ o /) para evitar errores en Python
set "folder_path=%folder_path:"=%"
if "%folder_path:~-1%"=="\" set "folder_path=%folder_path:~0,-1%"
if "%folder_path:~-1%"=="/" set "folder_path=%folder_path:~0,-1%"

:: Verificar que la ruta exista
if not exist "%folder_path%" (
    echo [ERROR] La carpeta especificada no existe: "%folder_path%"
    pause
    exit /b 1
)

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

:: 4. Ejecucion secuencial para leadtimes 1, 2 y 3 meses
for %%L in (1 2 3) do (
    echo --------------------------------------------------------
    echo [%%L/3] Ejecutando pronostico ESP - Lead time: %%L mes^(es^)
    echo        - Fecha   : %end_date%
    echo        - Carpeta : %folder_path%
    echo --------------------------------------------------------
    python "%SCRIPT_NAME%" "%%L" "%end_date%" "%folder_path%"
    if errorlevel 1 (
        echo.
        echo [ERROR] Fallo la ejecucion para lead time = %%L. Proceso detenido.
        pause
        exit /b 1
    )
    echo.
)

:: 5. Mensaje de finalizacion
echo ========================================================
echo        PROCESO FINALIZADO (LEAD TIMES 1, 2 Y 3M)
echo ========================================================
pause