@echo off
cd /d "C:\Users\CUSCO\AppData\CuscoVoiWesite - 2.0.8"
call venv\scripts\activate
python manage.py runserver 192.168.0.120:8000
