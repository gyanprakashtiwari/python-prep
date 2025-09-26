from flask import Flask, request, jsonify, g
import time
import random
from ddtrace import tracer, patch_all

patch_all()  # automatically patches Flask and requests

app = Flask(__name__)

# Simulated in-memory task DB
TASKS_DB = {}

# ----------------------------
# Global hooks for tracing + TAT
# ----------------------------
@app.before_request
def start_trace():
    g.start_time = time.time()
    span_name = f"endpoint.{request.method}_{request.path.replace('/', '_')}"
    g.span = tracer.trace(span_name, service="task-api")
    g.span.set_tag("http.method", request.method)
    g.span.set_tag("http.url", request.path)
    g.span.set_tag("client.ip", request.remote_addr)


@app.after_request
def end_trace(response):
    duration = time.time() - g.start_time
    g.span.set_tag("http.status_code", response.status_code)
    g.span.set_metric("request.duration.seconds", duration)
    g.span.finish()
    # Optional: print TAT locally
    print(f"{request.method} {request.path} completed in {duration:.4f}s")
    return response


@app.errorhandler(Exception)
def handle_exception(e):
    if hasattr(g, "span"):
        g.span.set_tag("error", True)
        g.span.set_tag("error.msg", str(e))
    return jsonify({"error": str(e)}), 500


# ----------------------------
# API Endpoints
# ----------------------------
@app.route("/task", methods=["POST"])
def create_task():
    data = request.json
    task_name = data.get("name")
    task_id = len(TASKS_DB) + 1
    TASKS_DB[task_id] = {"name": task_name, "status": "pending"}
    return jsonify({"task_id": task_id, "status": "pending"}), 201


@app.route("/task/<int:task_id>/process", methods=["POST"])
def process_task(task_id):
    if task_id not in TASKS_DB:
        raise ValueError("Task not found")
    # Simulate processing time
    time.sleep(random.uniform(0.1, 0.5))
    TASKS_DB[task_id]["status"] = "completed"
    return jsonify(TASKS_DB[task_id])


@app.route("/task/<int:task_id>", methods=["GET"])
def get_task(task_id):
    if task_id not in TASKS_DB:
        raise ValueError("Task not found")
    return jsonify(TASKS_DB[task_id])


# ----------------------------
# Run the app
# ----------------------------
if __name__ == "__main__":
    app.run(debug=True)
