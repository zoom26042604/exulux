@echo off
rem Ouvre le compagnon dans le navigateur. Fermer cette fenetre l'arrete.
cd /d "%~dp0"
uv run poe2 play
if errorlevel 1 pause
