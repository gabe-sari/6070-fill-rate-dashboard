@echo off
REM RDC Fill Rate Analyzer - Windows Batch Script
REM Quick launcher for analyzing CSV files

echo ================================================
echo   RDC FILL RATE ANALYZER
echo ================================================
echo.

cd /d "%~dp0"

REM Activate virtual environment
call .venv\Scripts\activate.bat

REM Run the analyzer
python process_csv.py "C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"

echo.
echo ================================================
echo   Analysis Complete!
echo   Results saved to: rdc_analysis_results.json
echo ================================================
echo.

pause
