from click.testing import CliRunner

from step2quant.research.cli import main


def test_research_cli_help():
    result = CliRunner().invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "create" in result.output
    assert "generate" in result.output
