web: sh -c "flask db upgrade && flask seed --no-demo-users && flask create-host && exec gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 180 run:app"
