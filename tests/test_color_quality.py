"""
Tests for the color quality (TM-30 / chromaticity) charts.

Each chart is rendered from a built-in colour-science illuminant or a blackbody
and saved to a temporary file.
"""

import matplotlib

matplotlib.use("Agg")

import colour
import pytest

from beautiful_photometry import color_quality as cq
from beautiful_photometry.cli import create_parser, color_quality_command


@pytest.fixture(scope="module")
def fl2():
    return colour.SDS_ILLUMINANTS["FL2"].copy()


@pytest.fixture(scope="module")
def blackbody():
    sd = colour.sd_blackbody(2700, colour.SpectralShape(360, 780, 1))
    sd.name = "Blackbody 2700 K"
    return sd


def _assert_saved(path):
    assert path.exists()
    assert path.stat().st_size > 1000


def test_tm30_values(fl2):
    spec = cq.tm30(fl2)
    assert len(spec.R_fs) == 16
    assert len(spec.R_s) == 99
    assert 60 < spec.R_f < 80


def test_reference_comparison(tmp_path, fl2, blackbody):
    for sd in (fl2, blackbody):
        path = tmp_path / f"reference_{sd.name}.png"
        cq.plot_reference_comparison(sd, title="Reference", filename=str(path), suppress=True)
        _assert_saved(path)
    path = tmp_path / "reference_nobar.png"
    cq.plot_reference_comparison(fl2, colorbar=False, melanopic_curve=False, filename=str(path), suppress=True)
    _assert_saved(path)


@pytest.mark.parametrize("metric", ["fidelity", "chroma", "hue"])
def test_hue_bins(tmp_path, fl2, metric):
    path = tmp_path / f"hue_bins_{metric}.png"
    cq.plot_tm30_hue_bins(fl2, metric, title=metric, filename=str(path), suppress=True)
    _assert_saved(path)


def test_hue_bins_rejects_unknown_metric(fl2):
    with pytest.raises(ValueError):
        cq.plot_tm30_hue_bins(fl2, "saturation", suppress=True)


def test_fidelity_by_sample(tmp_path, fl2):
    path = tmp_path / "fidelity_by_sample.png"
    cq.plot_tm30_fidelity_by_sample(fl2, filename=str(path), suppress=True)
    _assert_saved(path)


def test_color_vector(tmp_path, fl2):
    path = tmp_path / "color_vector.png"
    cq.plot_tm30_color_vector(fl2, title="Vectors", filename=str(path), suppress=True)
    _assert_saved(path)


def test_chromaticity_single_and_multi(tmp_path, fl2, blackbody):
    for spds, name in ((fl2, "one"), ([fl2, blackbody, colour.SDS_ILLUMINANTS["D65"]], "many")):
        path = tmp_path / f"chromaticity_{name}.png"
        cq.plot_chromaticity(spds, filename=str(path), suppress=True)
        _assert_saved(path)


def test_gamut_single_and_multi(tmp_path, fl2, blackbody):
    for spds, name in ((blackbody, "one"), ([fl2, blackbody], "many")):
        path = tmp_path / f"rf_rg_{name}.png"
        cq.plot_tm30_gamut(spds, filename=str(path), suppress=True)
        _assert_saved(path)


def test_cli_color_quality(tmp_path, blackbody):
    csv = tmp_path / "bb2700.csv"
    csv.write_text("\n".join(f"{int(w)},{v}" for w, v in zip(blackbody.wavelengths, blackbody.values)))
    outdir = tmp_path / "charts"
    args = create_parser().parse_args(
        ["--no-show", "color-quality", str(csv), "--outdir", str(outdir), "--charts", "color-vector", "rf-rg"]
    )
    color_quality_command(args)
    _assert_saved(outdir / "color-vector_bb2700.png")
    _assert_saved(outdir / "rf-rg.png")


def test_macadam_ellipse_scale_and_shape():
    import colour
    import numpy as np
    from beautiful_photometry.color_quality import macadam_ellipse_uv
    # MacAdam (1942) centre 14 (x 0.385, y 0.393): calculated semi-axes 3.70e-3 / 1.48e-3 in xy
    uv = colour.xy_to_Luv_uv(np.array([0.385, 0.393]))
    xy = colour.Luv_uv_to_xy(macadam_ellipse_uv(uv, 1))
    r = np.hypot(*(xy - [0.385, 0.393]).T)
    assert abs(r.max() - 3.70e-3) < 5e-5 and abs(r.min() - 1.48e-3) < 5e-5
    # n steps scales linearly
    r3 = np.hypot(*(colour.Luv_uv_to_xy(macadam_ellipse_uv(uv, 3)) - [0.385, 0.393]).T)
    assert np.allclose(r3, 3 * r)
