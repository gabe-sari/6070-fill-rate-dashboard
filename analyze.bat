@echo off
REM RDC Fill Rate Analyzer - Windows Batch Script
REM Quick launcher for analyzing CSV files and generating HTML report

echo ================================================
echo   RDC FILL RATE ANALYZER - DC 6070
echo ================================================
echo.

cd /d "%~dp0"

REM Step 1: Run the analysis
echo [1/2] Analyzing CSV file...
python process_csv.py "C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"

echo.
echo [2/2] Generating HTML report...
python generate_report.py

echo.
echo ================================================
echo   Done! Opening report in browser...
echo ================================================
echo.

REM Open the HTML report directly in browser
start rdc_fill_rate_report.html

pause
