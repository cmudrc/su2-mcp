"""Coverage for STEP-to-mesh tool behavior under deterministic mocks."""

from __future__ import annotations

import base64
from pathlib import Path

import pytest

from su2_mcp import cpacs_adapter
from su2_mcp.tools import mesh_tools, session

VALID_STEP_B64 = base64.b64encode(b"ISO-10303-21;\nENDSEC;\n").decode("utf-8")


def test_generate_mesh_from_step_invalid_session() -> None:
    """Unknown sessions should return not_found immediately."""
    result = mesh_tools.generate_mesh_from_step("missing", VALID_STEP_B64)
    assert result["error"]["type"] == "not_found"


def test_generate_mesh_from_step_rejects_custom_template() -> None:
    """Caller-controlled Gmsh scripts must never be executed."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    try:
        result = mesh_tools.generate_mesh_from_step(
            session_id,
            VALID_STEP_B64,
            geo_template_path="template.geo",
        )
        assert result["error"]["type"] == "invalid_input"
        assert "disabled" in result["error"]["message"]
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_generate_mesh_from_step_missing_gmsh(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing gmsh binary should return a missing_dependency error."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    try:
        monkeypatch.setattr(mesh_tools.shutil, "which", lambda _name: None)
        result = mesh_tools.generate_mesh_from_step(session_id, VALID_STEP_B64)
        assert result["error"]["type"] == "missing_dependency"
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_generate_mesh_from_step_rejects_invalid_base64(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed base64 payloads should return a validation-style error."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    try:
        monkeypatch.setattr(mesh_tools.shutil, "which", lambda _name: "/usr/bin/gmsh")
        result = mesh_tools.generate_mesh_from_step(session_id, "not-base64")
        assert result["error"]["type"] == "invalid_input"
        assert "base64-encoded" in result["error"]["message"]
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_generate_mesh_from_step_rejects_non_step_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """STEP bytes must start with the expected ISO-10303-21 marker."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    try:
        monkeypatch.setattr(mesh_tools.shutil, "which", lambda _name: "/usr/bin/gmsh")
        bad_b64 = base64.b64encode(b"not-a-step").decode("utf-8")
        result = mesh_tools.generate_mesh_from_step(session_id, bad_b64)
        assert result["error"]["type"] == "validation_error"
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_generate_mesh_from_step_mesher_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bundled mesher failures should map to a stable tool error."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])
    try:
        monkeypatch.setattr(mesh_tools.shutil, "which", lambda _name: "/usr/bin/gmsh")
        monkeypatch.setattr(cpacs_adapter, "_mesh_step_with_gmsh", lambda *_args: False)
        cpacs_adapter._LAST_MESH_FAILURE.clear()
        result = mesh_tools.generate_mesh_from_step(session_id, VALID_STEP_B64)
        assert result["error"]["type"] == "meshing_failure"
    finally:
        session.close_su2_session(session_id, delete_workdir=True)


def test_generate_mesh_from_step_success_updates_session_mesh(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The bundled mesher should attach the generated mesh to the session."""
    created = session.create_su2_session()
    session_id = str(created["session_id"])

    def fake_mesher(_step: str, output: str, _settings: dict[str, object]) -> bool:
        Path(output).write_bytes(b"NDIME= 3\nNPOIN= 0\nNELEM= 0\n")
        return True

    try:
        monkeypatch.setattr(mesh_tools.shutil, "which", lambda _name: "/usr/bin/gmsh")
        monkeypatch.setattr(cpacs_adapter, "_mesh_step_with_gmsh", fake_mesher)
        result = mesh_tools.generate_mesh_from_step(
            session_id,
            VALID_STEP_B64,
            output_mesh_name="generated",
        )
        assert result["success"] is True
        assert result["mesh_bytes"] > 0
        info = session.get_session_info(session_id)
        mesh_path = Path(str(info["mesh_path"]))
        assert mesh_path.name == "generated.su2"
        assert mesh_path.exists()
    finally:
        session.close_su2_session(session_id, delete_workdir=True)
