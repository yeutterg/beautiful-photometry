"""
Color quality charts: ANSI/IES TM-30-18 and CIE 1976 chromaticity

Every function takes a colour-science SpectralDistribution (or a list of them for
the multi-source charts) and follows the conventions of plot.py:

    figsize     The (width,height) of the figure. Linear charts default to 8 x 4,
                the chromaticity, gamut and vector charts to a square 5 x 5.
    title       If not None, display the specified title text
    filename    If specified, the figure is saved to this file
    suppress    If True, the plot is not shown (and the figure is closed)

Each function returns the matplotlib Figure.

The functions are:

    * tm30                          - The TM-30-18 calculation (with additional data)
    * plot_reference_comparison     - SPD vs. the TM-30 reference illuminant at the same CCT
    * plot_tm30_hue_bins            - Local fidelity, chroma shift or hue shift by hue-angle bin
    * plot_tm30_fidelity_by_sample  - Fidelity of each of the 99 color evaluation samples
    * plot_tm30_color_vector        - The TM-30 color vector graphic
    * plot_chromaticity             - CIE 1976 u'v' chromaticity with blackbody and daylight loci
    * plot_tm30_gamut               - TM-30 fidelity (Rf) vs. gamut (Rg)

The CIE R1-R15 bar chart is in r_values.py and the multi-SPD overlay is
plot.plot_multi_spectrum.
"""
from functools import wraps

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import Polygon, Wedge
from matplotlib.ticker import FuncFormatter
import colour
from colour import SpectralShape

from .plot import generate_color_spectrum, plot_melanopic_curve

WIDE = (8, 4)
SQUARE = (5, 5)
INK = 'black'
MUTED = '#6b6b6b'
LIGHT = '#bdbdbd'
DASHED = (0, (4, 3))

# IES TM-30 hue-bin colors (bins 1-16)
tm30_bin_hex_colors = [
    '#a35c60', '#cc765e', '#cc8145', '#d8ac62', '#ac9959', '#919e5d', '#668b5e', '#61b290',
    '#7bbaa6', '#297a7e', '#55788d', '#708ab2', '#988caa', '#735877', '#8f6682', '#ba7a8e',
]

STYLE = {
    'font.family': 'DejaVu Sans',
    'font.size': 11,
    'axes.titlesize': 15,
    'axes.labelsize': 12,
    'xtick.labelsize': 11,
    'ytick.labelsize': 11,
    'legend.fontsize': 11,
    'legend.edgecolor': '#d6d6d6',
    'legend.fancybox': True,
    'axes.edgecolor': INK,
    'savefig.facecolor': 'white',
}


def _styled(func):
    """Draws the chart inside the Beautiful Photometry rc style, then saves/shows it."""
    @wraps(func)
    def wrapper(*args, filename=None, suppress=False, **kwargs):
        with plt.rc_context(STYLE):
            fig = func(*args, **kwargs)
            if filename:
                fig.savefig(filename, dpi=300)
        if suppress:
            plt.close(fig)
        else:
            plt.show()
        return fig
    return wrapper


def _style_axes(ax):
    ax.spines['top'].set_color('none')
    ax.spines['right'].set_color('none')


def _name(spd):
    return getattr(spd, 'display_name', None) or spd.name


def _k(cct):
    return f'{int(round(float(cct))):,} K'


def _series_color(i):
    return plt.get_cmap('tab10')(i % 10)


def _as_list(spds):
    return list(spds) if isinstance(spds, (list, tuple)) else [spds]


def _spectral_bar(ax, xlim):
    wl = np.arange(xlim[0], xlim[1] + 1)
    ax.imshow(np.vstack([wl, wl]), clim=xlim, extent=(xlim[0], xlim[1], 0, 1),
              cmap=generate_color_spectrum(xlim), aspect='auto')
    ax.yaxis.set_visible(False)
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_color('none')


"""
Computes ANSI/IES TM-30-18 with additional data

@param SpectralDistribution spd     The SPD

@return ColourQuality_Specification_ANSIIESTM3018    R_f, R_g, R_fs, R_cs (%), R_hs (rad), R_s, bins, CCT,
                                                     D_uv, sd_reference, averages_test/reference, ...
"""
def tm30(spd):
    return colour.quality.colour_fidelity_index_ANSIIESTM3018(spd, additional_data=True)


def _reference_name(cct):
    if cct < 4000:
        return 'Blackbody'
    if cct > 5000:
        return 'Daylight (CIE D)'
    return 'Blackbody/daylight blend'


"""
Plots an SPD against its TM-30 reference illuminant (blackbody below 4000 K, CIE D above 5000 K,
a blend in between) at the same CCT. Both are scaled to equal luminous flux, and the higher peak is 1.

@param SpectralDistribution spd         The SPD
@param tuple xlim [optional]            The (min,max) wavelengths for the x axis
@param int xtick [optional]             The x axis tick spacing
@param bool melanopic_curve [optional]  Display the melanopic sensitivity curve
@param bool colorbar [optional]         Display the spectral color bar beneath
@param string legend_loc [optional]     The legend location
"""
@_styled
def plot_reference_comparison(spd, figsize=WIDE, title=None, xlim=(380, 780), xtick=50,
                              melanopic_curve=True, colorbar=True, legend_loc='best'):
    spec = tm30(spd)
    shape = SpectralShape(xlim[0], xlim[1], 1)
    wl = np.arange(xlim[0], xlim[1] + 1)
    test = np.clip(spd.copy().align(shape).values, 0, None)
    ref = np.clip(spec.sd_reference.copy().align(shape).values, 0, None)
    v = colour.colorimetry.SDS_LEFS_PHOTOPIC['CIE 1924 Photopic Standard Observer'].copy().align(shape).values
    ref = ref * np.sum(test * v) / np.sum(ref * v)
    peak = max(test.max(), ref.max())

    if colorbar:
        fig, (ax, bar) = plt.subplots(2, 1, figsize=figsize, sharex=True, layout='constrained',
                                      gridspec_kw={'height_ratios': [10, 1]})
        fig.get_layout_engine().set(hspace=0.01)
    else:
        fig, ax = plt.subplots(figsize=figsize, layout='constrained')
    plot_melanopic_curve(ax, melanopic_curve)
    ax.plot(wl, test / peak, color=_series_color(0), linewidth=2, zorder=5,
            label=f'{_name(spd)} ({_k(spec.CCT)})')
    ax.plot(wl, ref / peak, color=_series_color(1), linewidth=2, zorder=4,
            label=f'{_reference_name(spec.CCT)} {_k(spec.CCT)}')
    ax.set_ylim(0, 1.04)
    ax.set_xlim(*xlim)
    ax.set_ylabel('Relative power')
    _style_axes(ax)
    ax.legend(loc=legend_loc, frameon=True)
    if title:
        ax.set_title(title)
    axis = ax
    if colorbar:
        ax.spines['bottom'].set_color('none')
        ax.tick_params(axis='x', bottom=False)
        _spectral_bar(bar, xlim)
        axis = bar
    axis.set_xticks(np.arange(np.ceil(xlim[0] / xtick) * xtick, xlim[1] + 1, xtick))
    axis.set_xlabel('Wavelength (nm)')
    return fig


def _fmt(fmt, val):
    text = fmt.format(val)
    if text.lstrip('+-').strip('0.%') == '':  # no "-0" or "+0%"
        text = fmt.format(0.0).replace('+', '')
    return text.replace('-', '\u2212')  # match matplotlib's tick minus sign


def _bar_labels(ax, xs, vals, fmt, pad, fontsize):
    for x, val in zip(xs, vals):
        text = _fmt(fmt, val)
        below = val < 0 and text != _fmt(fmt, 0.0)
        ax.text(x, val - pad if below else val + pad, text, ha='center',
                va='top' if below else 'bottom', fontsize=fontsize, color=INK)


HUE_BIN_METRICS = {
    # metric: (attribute, y label, default title, value format)
    'fidelity': ('R_fs', 'Local fidelity, Rf,hj', 'TM-30 color fidelity by hue', '{:.0f}'),
    'chroma': ('R_cs', 'Local chroma shift, Rcs,hj', 'TM-30 chroma shift by hue', '{:+.0f}%'),
    'hue': ('R_hs', 'Local hue shift, Rhs,hj (rad)', 'TM-30 hue shift by hue', '{:+.2f}'),
}


"""
Plots a TM-30 hue-bin bar chart (16 bins, in the IES hue-bin colors)

@param SpectralDistribution spd     The SPD
@param string metric [optional]     'fidelity' (Rf,hj), 'chroma' (Rcs,hj, percent) or 'hue' (Rhs,hj, radians)
@param float limit [optional]       For chroma and hue, the symmetric y limit. By default it fits the data
                                    (at least 10% / 0.1 rad); pass the same value to compare several SPDs.
@param bool showvals [optional]     If True, numbers are displayed at each bar
"""
@_styled
def plot_tm30_hue_bins(spd, metric='fidelity', figsize=WIDE, title=None, limit=None, showvals=True):
    if metric not in HUE_BIN_METRICS:
        raise ValueError(f"metric must be one of {sorted(HUE_BIN_METRICS)}")
    attr, ylabel, _, fmt = HUE_BIN_METRICS[metric]
    vals = np.asarray(getattr(tm30(spd), attr), dtype=float)
    if metric == 'fidelity':
        ylim, yticks = (0, 108), range(0, 101, 20)
    else:
        step = 10.0 if metric == 'chroma' else 0.1
        if limit is None:
            limit = max(step, step * np.ceil(np.abs(vals).max() * 1.25 / step))
            if limit > 2 * step:  # keep the quarter-span ticks round
                limit = 2 * step * np.ceil(limit / (2 * step))
        ylim, yticks = (-limit, limit), np.linspace(-limit, limit, 5)

    fig, ax = plt.subplots(figsize=figsize, tight_layout=True)
    xs = np.arange(1, 17)
    ax.bar(xs, vals, color=tm30_bin_hex_colors, width=0.8, zorder=2)
    if ylim[0] < 0:
        ax.axhline(0, color=INK, linewidth=0.8, zorder=3)
    if showvals:
        _bar_labels(ax, xs, vals, fmt, pad=(ylim[1] - ylim[0]) * 0.012,
                    fontsize=10 if ylim[0] >= 0 else 9)
    ax.set_xticks(xs)
    ax.set_xlabel('Hue-angle bin')
    ax.set_ylim(*ylim)
    ax.set_yticks(yticks)
    if metric != 'fidelity':
        tick_fmt = '{:+.0f}%' if metric == 'chroma' else '{:+.2f}'
        ax.yaxis.set_major_formatter(FuncFormatter(lambda t, _: _fmt(tick_fmt, t)))
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title)
    _style_axes(ax)
    return fig


"""
Plots the TM-30 fidelity of each of the 99 color evaluation samples, colored by hue bin,
with the overall Rf as a dashed line

@param SpectralDistribution spd     The SPD
"""
@_styled
def plot_tm30_fidelity_by_sample(spd, figsize=WIDE, title=None):
    spec = tm30(spd)
    vals = np.asarray(spec.R_s, dtype=float)
    bins = np.asarray(spec.bins, dtype=int)
    fig, ax = plt.subplots(figsize=figsize, tight_layout=True)
    xs = np.arange(1, len(vals) + 1)
    ax.bar(xs, vals, color=[tm30_bin_hex_colors[b] for b in bins], width=0.8, zorder=2)
    rf = float(spec.R_f)
    ax.axhline(rf, color=MUTED, linewidth=1, linestyle=DASHED, zorder=3)
    ax.annotate(f'Rf {rf:.0f}', (1, rf), xycoords=('axes fraction', 'data'), xytext=(4, 0),
                textcoords='offset points', ha='left', va='center', fontsize=10, color=MUTED)
    ax.set_xlim(0, len(vals) + 1)
    ax.set_xticks([1, *range(10, len(vals), 10), len(vals)])
    ax.set_xlabel('Color evaluation sample')
    ax.set_ylim(min(0, vals.min() - 5), 105)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel('Fidelity index, Rf,CES')
    if title:
        ax.set_title(title)
    _style_axes(ax)
    return fig


"""
Plots the TM-30 color vector graphic: the reference circle, the test source's normalized
average chromaticity in each hue bin, and an arrow per bin from reference to test

@param SpectralDistribution spd     The SPD
"""
@_styled
def plot_tm30_color_vector(spd, figsize=SQUARE, title=None):
    spec = tm30(spd)
    norms = np.asarray(spec.average_norms)
    ref = np.asarray(spec.averages_reference) / norms[:, None]
    test = np.asarray(spec.averages_test) / norms[:, None]
    lim = max(1.5, np.ceil(np.abs(test).max() * 10 + 1) / 10)

    fig, ax = plt.subplots(figsize=figsize, tight_layout=True)
    for j, c in enumerate(tm30_bin_hex_colors):
        ax.add_patch(Wedge((0, 0), lim, j * 22.5, (j + 1) * 22.5, facecolor=c, alpha=0.28,
                           edgecolor='white', linewidth=1.5, zorder=1))
    t = np.linspace(0, 2 * np.pi, 361)
    ax.plot(np.cos(t), np.sin(t), color=INK, linewidth=1.2, zorder=3, label='Reference')
    ax.add_patch(Polygon(test, closed=True, fill=False, edgecolor='#d62728', linewidth=2, zorder=4,
                         label=_name(spd)))
    for j, c in enumerate(tm30_bin_hex_colors):
        ax.annotate('', xy=test[j], xytext=ref[j], zorder=5,
                    arrowprops={'arrowstyle': '-|>', 'color': c, 'lw': 1.6,
                                'mutation_scale': 11, 'shrinkA': 0, 'shrinkB': 0})
        ax.plot(*ref[j], 'o', color=c, markersize=4, zorder=5)
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.text(0, 0.06, f'Rf {spec.R_f:.0f}', ha='center', va='bottom', fontsize=13, color=INK)
    ax.text(0, -0.06, f'Rg {spec.R_g:.0f}', ha='center', va='top', fontsize=13, color=INK)
    if title:
        ax.set_title(title)
    ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.06), ncol=2, frameon=True)
    return fig


def _uv_prime(uv):
    return colour.xy_to_Luv_uv(colour.UCS_uv_to_xy(uv))


def macadam_ellipse_uv(uvp, steps=1, k=4, n=180):
    """
    Returns an n-step MacAdam ellipse around a CIE 1976 u'v' point, as an (n, 2) u'v' polygon

    The 1-step metric is interpolated (inverse-distance weighting of the k nearest centres) from
    the MacAdam (1942) "calculated" ellipses in CIE 1931 xy (Wyszecki & Stiles, Table 2(5.4.1)),
    so it works at any chromaticity; far from MacAdam's 25 centres (e.g. below ~2,000 K) it is
    an extrapolation.
    """
    from colour.models import DATA_MACADAM_1942_ELLIPSES
    c = colour.Luv_uv_to_xy(np.asarray(uvp, dtype=float))
    centres, tensors = [], []
    for x, y, _a, _b, _t, a, b, t in DATA_MACADAM_1942_ELLIPSES:
        a, b, t = a * 1e-3, b * 1e-3, np.radians(t)
        rot = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        centres.append((x, y))
        tensors.append(rot @ np.diag([1 / a ** 2, 1 / b ** 2]) @ rot.T)
    d = np.hypot(*(np.array(centres) - c).T)
    idx = np.argsort(d)[:k]
    w = 1 / np.maximum(d[idx], 1e-6) ** 2
    g = sum(wi * tensors[i] for wi, i in zip(w, idx)) / w.sum()
    vals, vecs = np.linalg.eigh(g)
    th = np.linspace(0, 2 * np.pi, n)
    xy = c + steps * (vecs @ (np.vstack([np.cos(th), np.sin(th)]) / np.sqrt(vals)[:, None])).T
    return colour.xy_to_Luv_uv(xy)


def _uv_background(ax, xlim, ylim, n=800):
    """Fills the u'v' view with the colour of each chromaticity (sRGB, brightest channel = 1)"""
    u, v = np.meshgrid(np.linspace(*xlim, n), np.linspace(*ylim, n))
    xy = colour.Luv_uv_to_xy(np.dstack([u, v]))
    rgb = np.clip(colour.XYZ_to_sRGB(colour.xy_to_XYZ(xy), apply_cctf_encoding=False), 0, None)
    rgb /= rgb.max(axis=-1, keepdims=True)
    rgb = np.clip(colour.cctf_encoding(rgb), 0, 1)
    # Only real chromaticities: leave everything outside the spectral locus white.
    cmfs = colour.MSDS_CMFS['CIE 1931 2 Degree Standard Observer']
    edge = colour.xy_to_Luv_uv(colour.XYZ_to_xy(cmfs.values))
    locus = Path(edge)
    inside = locus.contains_points(np.c_[u.ravel(), v.ravel()]).reshape(u.shape)
    rgba = np.dstack([rgb, inside.astype(float)])
    ax.imshow(rgba, origin='lower', extent=(*xlim, *ylim), interpolation='bilinear',
              zorder=0, aspect='auto')
    ax.plot(edge[:, 0], edge[:, 1], color='#9e9e9e', linewidth=1, zorder=1)  # spectral locus
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)


"""
Plots one or more SPDs on the CIE 1976 u'v' chromaticity diagram, with the blackbody (Planckian)
locus, the CIE daylight locus, and isotemperature lines (Duv +/-0.01) for orientation

@param SpectralDistribution/list spds   The SPD, or a list of SPDs
@param tuple xlim, ylim [optional]      The u' and v' limits. By default they fit the 1500-7000 K
                                        range and expand to include every SPD.
@param list isotherms [optional]        The CCTs (K) at which to draw isotemperature lines
@param string legend_loc [optional]     The legend location
@param bool background [optional]       Fill the plot with the colour of each chromaticity (default True)
@param tuple macadam_steps [optional]   MacAdam ellipse sizes (steps) drawn around each SPD; () for none.
                                        Interpolated from MacAdam (1942); see macadam_ellipse_uv
"""
@_styled
def plot_chromaticity(spds, figsize=SQUARE, title=None, xlim=None, ylim=None,
                      isotherms=(1800, 2500, 3000, 4000, 5000, 6500), legend_loc='lower right',
                      background=True, macadam_steps=(1, 3, 5)):
    spds = _as_list(spds)
    points = []
    for spd in spds:
        xy = colour.XYZ_to_xy(colour.sd_to_XYZ(spd))
        cct, duv = colour.uv_to_CCT(colour.xy_to_UCS_uv(xy))
        points.append((colour.xy_to_Luv_uv(xy), cct, duv))

    if xlim is None or ylim is None:
        us = [0.18, 0.345] + [p[0][0] for p in points]
        vs = [0.42, 0.585] + [p[0][1] for p in points]
        # keep the plot square: use the larger span for both axes
        span = max(max(us) - min(us), max(vs) - min(vs)) + 0.02
        uc, vc = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
        xlim = xlim or (uc - span / 2, uc + span / 2)
        ylim = ylim or (vc - span / 2, vc + span / 2)

    fig, ax = plt.subplots(figsize=figsize, tight_layout=True)
    if background:
        _uv_background(ax, xlim, ylim)
    # darker guides when they sit on the coloured background
    guide, label_ink, daylight = ('#555555', INK, '#444444') if background else (LIGHT, MUTED, MUTED)
    ks = np.linspace(1000, 25000, 600)
    loc = np.array([_uv_prime(colour.temperature.CCT_to_uv_Planck1900(t)) for t in ks])
    ax.plot(loc[:, 0], loc[:, 1], color=INK, linewidth=1.2, zorder=2, label='Blackbody locus')
    dks = np.linspace(4000, 25000, 300)
    dl = np.array([colour.xy_to_Luv_uv(colour.temperature.CCT_to_xy_CIE_D(t)) for t in dks])
    ax.plot(dl[:, 0], dl[:, 1], color=daylight, linewidth=1, linestyle=DASHED, zorder=2, label='Daylight locus')
    for t in isotherms:
        ends = np.array([_uv_prime(colour.temperature.CCT_to_uv_Ohno2013(np.array([t, d])))
                         for d in (-0.01, 0.01)])
        ax.plot(ends[:, 0], ends[:, 1], color=guide, linewidth=0.8, zorder=1)
        # label just beyond the +Duv end, continuing along the isotherm away from the loci
        at = _uv_prime(colour.temperature.CCT_to_uv_Ohno2013(np.array([t, 0.015])))
        ax.text(at[0], at[1], _k(t), ha='center', va='center', fontsize=9, color=label_ink, clip_on=True)
    for i, (uvp, cct, duv) in enumerate(points):
        for j, steps in enumerate(macadam_steps):
            e = macadam_ellipse_uv(uvp, steps)
            ls = DASHED if j == len(macadam_steps) - 1 and len(macadam_steps) > 1 else '-'
            ax.plot(e[:, 0], e[:, 1], color=_series_color(i), linewidth=0.9, linestyle=ls, zorder=4)
        small = bool(macadam_steps)
        ax.plot(uvp[0], uvp[1], 'o', color=_series_color(i), markersize=4 if small else 9, zorder=5,
                markeredgecolor='white', markeredgewidth=0.8 if small else 2,
                label=f'{_name(spds[i])} ({_k(cct)}, Duv {_fmt("{:+.4f}", duv)})')
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect('equal')
    ax.set_xlabel('u′')
    ax.set_ylabel('v′')
    if title:
        ax.set_title(title)
    _style_axes(ax)
    if macadam_steps:
        steps = list(macadam_steps)
        solid = ', '.join(str(n) for n in (steps[:-1] if len(steps) > 1 else steps))
        ax.plot([], [], color=INK, linewidth=0.9, label=f'{solid}-step MacAdam ellipse' + ('s' if len(steps) > 2 else ''))
        if len(steps) > 1:
            ax.plot([], [], color=INK, linewidth=0.9, linestyle=DASHED, label=f'{steps[-1]}-step MacAdam ellipse')
    ax.legend(loc=legend_loc, frameon=True, fontsize=8 if macadam_steps else 9)
    return fig


"""
Plots TM-30 fidelity (Rf) against gamut (Rg) for one or more SPDs

@param SpectralDistribution/list spds   The SPD, or a list of SPDs
@param string legend_loc [optional]     The legend location
"""
@_styled
def plot_tm30_gamut(spds, figsize=SQUARE, title=None, legend_loc='best'):
    spds = _as_list(spds)
    specs = [tm30(spd) for spd in spds]
    rfs = np.array([float(s.R_f) for s in specs])
    rgs = np.array([float(s.R_g) for s in specs])
    # square axes ending at Rf 100, centered on Rg 100; 75-100 unless the data needs more room
    span = max(25.0, 5 * np.ceil((100 - rfs.min() + 3) / 5), 10 * np.ceil((np.abs(rgs - 100).max() + 3) / 5))
    xlo = 100 - span
    step = 5 if span <= 30 else 10

    fig, ax = plt.subplots(figsize=figsize, tight_layout=True)
    ax.axhline(100, color=LIGHT, linewidth=1, zorder=1)
    for i, (spd, rf, rg) in enumerate(zip(spds, rfs, rgs)):
        ax.plot(rf, rg, 'o', color=_series_color(i), markersize=10, zorder=5,
                markeredgecolor='white', markeredgewidth=2, clip_on=False,
                label=f'{_name(spd)} (Rf {rf:.0f}, Rg {rg:.0f})')
    ax.set_xlim(xlo, 100)
    ax.set_ylim(100 - span / 2, 100 + span / 2)
    ax.set_aspect('equal')
    ax.set_xticks(np.arange(np.ceil(xlo / step) * step, 100.1, step))
    ax.set_yticks(np.arange(np.ceil((100 - span / 2) / step) * step, 100 + span / 2 + 0.1, step))
    ax.set_xlabel('Fidelity index, Rf')
    ax.set_ylabel('Gamut index, Rg')
    pad = span / 50
    ax.text(xlo + pad, 100 + pad / 2, 'More saturated', fontsize=9, color=MUTED, va='bottom')
    ax.text(xlo + pad, 100 - pad / 2, 'Less saturated', fontsize=9, color=MUTED, va='top')
    if title:
        ax.set_title(title)
    _style_axes(ax)
    ax.legend(loc=legend_loc, frameon=True, fontsize=9)
    return fig
