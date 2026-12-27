@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cl /nologo /std:c++14 /O2 /LD /EHsc /MD /I"C:\Python313\Include" /I"C:\Users\manas\AppData\Roaming\Python\Python313\site-packages\pybind11\include" "C:\Projects\Ultron\native\kernels.cpp" /Fe:"C:\Projects\Ultron\native\ultron_native.cp313-win_amd64.pyd" /link /LIBPATH:"C:\Python313\libs" python313.lib
