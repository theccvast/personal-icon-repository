"""手动完整性扫描 API（H-001~H-003）。"""

from flask import jsonify

from . import api_bp, current_paths


@api_bp.post("/scans")
def run_integrity_scan():
    """手动触发一次 Formal Asset / unknown_file 完整性扫描（H-001~H-003）。"""
    from ..integrity import scan

    result = scan(current_paths())
    return jsonify(result)
