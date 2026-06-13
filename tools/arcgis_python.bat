@echo off
setlocal
set "ARCGIS_PRO=C:\Program Files\ArcGIS\Pro"
set "ARCGIS_ENV=%ARCGIS_PRO%\bin\Python\envs\arcgispro-py3"
set "AWS_CLI=C:\Program Files\Amazon\AWSCLIV2"
set "USER_PY_SCRIPTS=%APPDATA%\Python\Python313\Scripts"
set "CONDA_PREFIX=%ARCGIS_ENV%"
set "GDAL_DATA=%ARCGIS_ENV%\Library\share\gdal"
set "PROJ_LIB=%ARCGIS_ENV%\Library\share\proj"
set "GDAL_DRIVER_PATH=%ARCGIS_PRO%\bin\gdalplugins"
set "PATH=%ARCGIS_ENV%;%ARCGIS_ENV%\Library\mingw-w64\bin;%ARCGIS_ENV%\Library\usr\bin;%ARCGIS_ENV%\Library\bin;%ARCGIS_ENV%\Scripts;%ARCGIS_ENV%\bin;%ARCGIS_PRO%\bin;%ARCGIS_PRO%\Resources\ArcPy;%AWS_CLI%;%USER_PY_SCRIPTS%;%PATH%"
"%ARCGIS_ENV%\python.exe" %*
exit /b %ERRORLEVEL%
