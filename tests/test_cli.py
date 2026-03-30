from pathlib import Path

from typer.testing import CliRunner

from thermoshield.cli import app


def test_run_scenario_cli_smoke(tmp_path: Path) -> None:
    config_path = tmp_path / "scenario.yaml"
    config_path.write_text(
        "\n".join(
            [
                "scenario_name: cli-smoke",
                "duration_s: 20",
                "time_step_s: 1",
            ]
        )
    )
    output_dir = tmp_path / "outputs"
    result = CliRunner().invoke(
        app,
        ["run-scenario", "--config", str(config_path), "--output-dir", str(output_dir)],
    )
    assert result.exit_code == 0
    run_dirs = list(output_dir.iterdir())
    assert run_dirs
    assert (run_dirs[0] / "summary.json").exists()
    assert (run_dirs[0] / "manifest.json").exists()


def test_check_regression_cli_smoke(tmp_path: Path) -> None:
    baseline_path = Path("configs/regression_baselines.json")
    output_dir = tmp_path / "regression"
    result = CliRunner().invoke(
        app,
        ["check-regression", "--baseline-file", str(baseline_path), "--output-dir", str(output_dir)],
    )
    assert result.exit_code == 0
    assert (output_dir / "regression_results.json").exists()
    assert (output_dir / "manifest.json").exists()
