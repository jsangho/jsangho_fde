# 가짜 주문 API, 트래픽 생성기, MCP 서버(order-mcp, zabbix-mcp)가 같이 쓰는 이미지
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.* "uvicorn==0.32.*" "httpx==0.28.*" "mcp==1.*"
COPY common.py order_api.py order_mcp.py zabbix_mcp.py loadgen.py check_mcp.py fake_zabbix.py setup_zabbix.py fault.py console_api.py console.html policy.json causes.py directory.py add_staff.py set_staff_login.py reset_demo.py deploy_guard.py rotate_data.py ./
ENV ORDER_DATA_DIR=/data PYTHONUNBUFFERED=1
CMD ["uvicorn", "order_api:app", "--host", "0.0.0.0", "--port", "8090"]
