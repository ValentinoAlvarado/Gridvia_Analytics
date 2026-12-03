def test_gridvia_reexports_nomoyra_core():
    from gridvia.core import Config as LegacyConfig
    from nomoyra.core import Config

    assert LegacyConfig is Config


def test_nomoyra_package_branding():
    from nomoyra import __project_name__, __version__

    assert __project_name__ == "Nomoyra Analytics"
    assert __version__ == "0.2.0"
