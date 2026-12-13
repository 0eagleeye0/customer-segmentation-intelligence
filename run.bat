@echo off
cd /d "%~dp0"
echo ==== Customer Segmentation Intelligence ====

if exist venv\installed.txt goto scores

echo First run: creating the environment with Python 3.12 (a few minutes)...
if exist venv rmdir /s /q venv
py -3.12 -m venv venv
if errorlevel 1 goto err
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto err
echo ok> venv\installed.txt

:scores
echo.
echo Checking the Profit calculator data (the first time this can take a few minutes)...
venv\Scripts\python.exe make_test_scores.py

:run
echo.
echo Starting the website. Open the address shown after "Running on" in your browser.
echo Keep this window open. Press Ctrl+C to stop.
echo.
venv\Scripts\python.exe app.py
pause
goto end

:err
echo.
echo ******** Something failed. Take a screenshot of this window and send it. ********
pause

:end
