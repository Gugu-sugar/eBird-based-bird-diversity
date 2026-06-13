@echo off
setlocal
call "%~dp0arcgis_python.bat" -c "import sys; print(sys.executable, flush=True); import pandas,numpy,geopandas,statsmodels,matplotlib,requests,boto3,ee; print('non-arcpy imports ok', flush=True); import arcpy; print('arcpy ok', flush=True); print(arcpy.GetInstallInfo().get('Version'), flush=True)"
exit /b %ERRORLEVEL%
