@echo off
setlocal
set "ARCGIS_PY=C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe"
"%ARCGIS_PY%" -m pip install --user -r "%~dp0..\requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
exit /b %ERRORLEVEL%
