#!/usr/bin/env python3
"""
patch_process_endpoints.py

Parchea /api/processes/list y /api/processes/status/<pid> en
hexstrike_server.py para que no intenten serializar a JSON el objeto
subprocess.Popen crudo guardado bajo la clave "process" en cada entrada
de active_processes -- eso es lo que causaba el 500 Internal Server Error.

Uso: python3 patch_process_endpoints.py /ruta/a/hexstrike_server.py

Idempotente: si el patrón ya fue parcheado (o cambió en una versión nueva
del upstream), avisa por stderr y no rompe el build.
"""
import sys

PATCHES = [
    (
        '''@app.route("/api/processes/list", methods=["GET"])
def list_processes():
    """List all active processes"""
    try:
        processes = ProcessManager.list_active_processes()

        # Add calculated fields for each process
        for pid, info in processes.items():
            runtime = time.time() - info["start_time"]
            info["runtime_formatted"] = f"{runtime:.1f}s"

            if info["progress"] > 0:
                eta = (runtime / info["progress"]) * (1.0 - info["progress"])
                info["eta_formatted"] = f"{eta:.1f}s"
            else:
                info["eta_formatted"] = "Unknown"

        return jsonify({
            "success": True,
            "active_processes": processes,
            "total_count": len(processes)
        })
    except Exception as e:
        logger.error(f"\U0001f4a5 Error listing processes: {str(e)}")
        return jsonify({"error": f"Server error: {str(e)}"}), 500''',
        '''@app.route("/api/processes/list", methods=["GET"])
def list_processes():
    """List all active processes"""
    try:
        raw_processes = ProcessManager.list_active_processes()
        processes = {}

        # Add calculated fields for each process, and strip non-JSON-serializable
        # fields (the raw subprocess.Popen object under "process") which caused
        # jsonify() to raise and get swallowed into a generic 500 error.
        for pid, info in raw_processes.items():
            safe_info = {k: v for k, v in info.items() if k != "process"}
            runtime = time.time() - safe_info["start_time"]
            safe_info["runtime_formatted"] = f"{runtime:.1f}s"

            if safe_info["progress"] > 0:
                eta = (runtime / safe_info["progress"]) * (1.0 - safe_info["progress"])
                safe_info["eta_formatted"] = f"{eta:.1f}s"
            else:
                safe_info["eta_formatted"] = "Unknown"

            processes[pid] = safe_info

        return jsonify({
            "success": True,
            "active_processes": processes,
            "total_count": len(processes)
        })
    except Exception as e:
        logger.error(f"\U0001f4a5 Error listing processes: {str(e)}")
        return jsonify({"error": f"Server error: {str(e)}"}), 500''',
    ),
    (
        '''@app.route("/api/processes/status/<int:pid>", methods=["GET"])
def get_process_status(pid):
    """Get status of a specific process"""
    try:
        process_info = ProcessManager.get_process_status(pid)

        if process_info:
            # Add calculated fields
            runtime = time.time() - process_info["start_time"]
            process_info["runtime_formatted"] = f"{runtime:.1f}s"

            if process_info["progress"] > 0:
                eta = (runtime / process_info["progress"]) * (1.0 - process_info["progress"])
                process_info["eta_formatted"] = f"{eta:.1f}s"
            else:
                process_info["eta_formatted"] = "Unknown"

            return jsonify({
                "success": True,
                "process": process_info
            })
        else:''',
        '''@app.route("/api/processes/status/<int:pid>", methods=["GET"])
def get_process_status(pid):
    """Get status of a specific process"""
    try:
        raw_info = ProcessManager.get_process_status(pid)

        if raw_info:
            process_info = {k: v for k, v in raw_info.items() if k != "process"}
            # Add calculated fields
            runtime = time.time() - process_info["start_time"]
            process_info["runtime_formatted"] = f"{runtime:.1f}s"

            if process_info["progress"] > 0:
                eta = (runtime / process_info["progress"]) * (1.0 - process_info["progress"])
                process_info["eta_formatted"] = f"{eta:.1f}s"
            else:
                process_info["eta_formatted"] = "Unknown"

            return jsonify({
                "success": True,
                "process": process_info
            })
        else:''',
    ),
]


def main():
    if len(sys.argv) != 2:
        print("Uso: patch_process_endpoints.py <ruta_hexstrike_server.py>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    with open(path, "r") as f:
        content = f.read()

    applied = 0
    for old, new in PATCHES:
        if old in content:
            content = content.replace(old, new)
            applied += 1
        elif new in content:
            print(f"AVISO: un patch ya estaba aplicado en {path}, se saltea.", file=sys.stderr)
        else:
            print(f"AVISO: el patrón esperado no matchea en {path} -- "
                  f"el upstream puede haber cambiado este código. Revisar a mano.",
                  file=sys.stderr)

    if applied:
        with open(path, "w") as f:
            f.write(content)
        print(f"OK: {applied} patch(es) aplicados en {path}")
    else:
        print("Ningun patch nuevo aplicado (ver avisos arriba).", file=sys.stderr)


if __name__ == "__main__":
    main()
