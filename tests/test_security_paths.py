"""Regression tests for caller-controlled path handling."""

from __future__ import annotations

import base64

import pytest

from su2_mcp.path_safety import require_plain_filename, resolve_session_path
from su2_mcp.tools import config_tools, results_tools, run_tools, session


@pytest.mark.parametrize(
    "value",
    [
        "../mesh.su2",
        "subdir/mesh.su2",
        r"subdir\mesh.su2",
        "/tmp/mesh.su2",
        r"C:\mesh.su2",
    ],
)
def test_plain_filename_rejects_paths(value: str) -> None:
    """File-name parameters must not select a directory."""
    with pytest.raises(ValueError, match="plain file name"):
        require_plain_filename(value, "mesh_file_name", suffix=".su2")


def test_resolve_session_path_rejects_traversal_and_symlink(tmp_path) -> None:
    """Relative paths and existing symlinks must stay beneath the session root."""
    root = tmp_path / "session"
    root.mkdir()
    outside = tmp_path / "outside.csv"
    outside.write_text("value\n1\n", encoding="utf-8")
    (root / "escape.csv").symlink_to(outside)

    with pytest.raises(ValueError, match="inside the session"):
        resolve_session_path(root, "../outside.csv", "relative_path")
    with pytest.raises(ValueError, match="inside the session"):
        resolve_session_path(root, "escape.csv", "relative_path")


def test_session_mesh_names_reject_traversal() -> None:
    """Session creation and mesh replacement must not write outside a session."""
    mesh = base64.b64encode(b"NDIME= 3\nNELEM= 0\n").decode("utf-8")
    created = session.create_su2_session(
        initial_mesh=mesh,
        mesh_file_name="../outside.su2",
    )
    assert created["error"]["type"] == "invalid_input"

    valid = session.create_su2_session()
    session_id = str(valid["session_id"])
    try:
        updated = config_tools.set_mesh(
            session_id,
            mesh,
            mesh_file_name="../outside.su2",
        )
        assert updated["error"]["type"] == "invalid_input"
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_result_readers_reject_traversal_and_symlink(tmp_path) -> None:
    """Every result reader must enforce the same session boundary."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    record = session.SESSION_MANAGER.require(session_id)
    outside = tmp_path / "outside.csv"
    outside.write_text("marker,cp\nWALL,0.2\n", encoding="utf-8")
    (record.workdir / "escape.csv").symlink_to(outside)

    try:
        listing = results_tools.list_result_files(session_id)
        calls = [
            results_tools.get_result_file_base64(session_id, "../outside.csv"),
            results_tools.read_history_csv(session_id, "../outside.csv"),
            results_tools.sample_surface_solution(
                session_id, "../outside.csv", None, ["cp"]
            ),
            results_tools.get_result_file_base64(session_id, "escape.csv"),
            results_tools.read_history_csv(session_id, "escape.csv"),
            results_tools.sample_surface_solution(
                session_id, "escape.csv", None, ["cp"]
            ),
        ]
        assert "escape.csv" not in {item["path"] for item in listing["files"]}
        assert all(item["error"]["type"] == "validation_error" for item in calls)
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_solver_paths_reject_session_escapes() -> None:
    """Solver config and output arguments must remain session-local."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    try:
        override = run_tools.run_su2_solver(
            session_id,
            config_override_path="../outside.cfg",
        )
        deformation_config = run_tools.generate_deformed_mesh(
            session_id,
            def_config_path="../outside.cfg",
        )
        deformation_output = run_tools.generate_deformed_mesh(
            session_id,
            output_mesh_name="../outside.su2",
        )
        assert override["error"]["type"] == "invalid_input"
        assert deformation_config["error"]["type"] == "invalid_input"
        assert deformation_output["error"]["type"] == "invalid_input"
    finally:
        session.close_su2_session(session_id, delete_workdir=True)
