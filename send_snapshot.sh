curl -X POST \
-H "X-API-Key: " \
-F "screen_id=1" \
-F "timestamp=$(date -u +%Y-%m-%dT%H:%M:%S.000Z)" \
-F "file=@1766759932753.jpg;type=image/jpeg" \
"http://10.178.201.13:8000/api/v1/upload"