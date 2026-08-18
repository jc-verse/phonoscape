# PhonoScape

Visualize acoustics & articulatory data.

Python port of MVIEW by Mark Tiede (2005).

Tiede, M. (2005). MVIEW: software for visualization and analysis of concurrently recorded movement data. _New Haven, CT: Haskins Laboratories_.

## Quick start

### Installation as a global tool

PhonoScape, as a Python package, needs Python to run. You may have your own Python environment setup already, but PhonoScape is best run in a standalone virtual environment. We strongly recommend using [uv](https://docs.astral.sh/uv/). First following the instructions to install uv and then install the latest Python. Now you can directly install PhonoScape as a tool:

```bash
uv tool install phonoscape
```

Now, you can run PhonoScape from the command line. You do need to have your own dataset file.

```bash
phonoscape ./test_data/S02_data.mat --palate S02_pal --temporal-display AUDIO_SPECT TDx vTDx TDz vTDz
```

Later, you can update PhonoScape (installed as a tool) with:

```bash
uv tool update phonoscape
```

### Installation as a Python package

If you prefer to use your own Python environment (for example, to use a different dependency version, or to use the [programmatic API](#programmatic-invocation)), you can also install PhonoScape with:

```bash
pip install phonoscape
```

If you installed PhonoScape as a normal Python package, you must run it with `python`:

```bash
python -m phonoscape ./test_data/S02_data.mat --palate S02_pal --temporal-display AUDIO_SPECT TDx vTDx TDz vTDz
```

To upgrade, in the Python environment of your choice:

```bash
pip install --upgrade phonoscape
```

TODO: I'm considering a bundled distribution with all dependencies, including a Python interpreter, so it can be fully runnable out-of-the-box with an installation script.

### Running from source

To try the very latest features of PhonoScape, clone the repository and install the dependencies:

```bash
uv sync
source .venv/bin/activate
```

## Why PhonoScape?

PhonoScape strives to be 100% MVIEW-compatible: any input that works in MVIEW, probably works here; anything you can do in MVIEW, you probably can achieve here. Even the user interface and interactions should be familiar. Compare to MVIEW:

1. No more MATLAB. No compatibility issues; no license required; no slow startup times and unfamiliar programming environments.
2. Completely Command Line Interface (CLI) based; launch from your favorite terminal.
3. More intuitive, consistent, and modern interface.
4. Smoother interactions.
5. Tons of bugs fixed, features implemented, and quality-of-life improvements made.

## Still WIP

PhonoScape is 90% complete. The outstanding items you can find as TODOs below. In order of importance:

1. [External procedures](#external-procedures); labeling and data procedures are supported, while plotting procedures remain incomplete.
2. F0/Formant tracking
3. File export (configuration, data, etc.)
4. Dataset import: `LABELS`, `CONTOURS`, `SPREAD` fields
5. Circle-fitting (for tongue shape)
6. Small things: select playback track, auto-update/manual-update, fix entire window export layout

## Central concepts

- **Dataset**: although not hard-enforced, it is highly, highly recommended that each time PhonoScape is opened with a `.mat` file for one subject, using the same data collection procedure. Many things are shared across windows: the palate/pharynx trace, metadata about the trajectories, the spatial bounds, 2D/3D configuration, etc. If your variables are not consistent in their semantics, PhonoScape _will break_.
- **Variable**: your `.mat` file can contain many variables. Each window is associated with one variable. Each variable represents one condition. You may wish to chop up each recording session's data into many variables for easier manipulation.
- **Trajectory**: for the exact storage format, see [dataset format](#dataset-format). At a high level, these trajectories are assumed to be synchronized (sampling rate taken into account). We differentiate between three kinds of trajectories: audio (scalar, sampling rate ≥ 5000 Hz), physiological scalar (scalar, sampling rate < 5000 Hz), and spatial (2D or 3D). This determines how they can each be analyzed temporally. Each variable can have one "privileged" audio trajectory; this one is used for audio playback and spectral analysis.
- **Cursor**: TODO
- **Selection**: TODO
- **Label**: TODO

## Command-line arguments

You can run `python -m phonoscape --help` to see the full list of command-line arguments.

- First, you need to provide a `file` argument pointing to a `.mat` [dataset file](#dataset-format).
- Then, you can optionally provide a `variables` pattern. It uses [`fnmatch`](https://docs.python.org/3/library/fnmatch.html), so you can use `*` to match a sequence of characters and `?` to match a single character. If no variable pattern is provided, then all variables in the dataset file are used.
- Finally, you can provide any number of options:
  - `--palate VAR` (MVIEW `PALATE`): use the variable `VAR` (in the `file`) to plot a palate curve in the spatial view. If specified, the variable must contain a `[n_samples × n_dims]` array of palate points. If unspecified, the variable `pal` is used if it exists and contains data in the required shape; otherwise no palate is plotted.
  - `--pharynx VAR` (MVIEW `PHARYNX`): use the variable `VAR` (in the `file`) to plot a pharynx curve in the spatial view. If specified, the variable must contain a `[n_samples × n_dims]` array of pharynx points. However, per MVIEW compatibility, if the pharynx trace is 2D and the spatial data is 3D, an extra column of zeros will be added as the y-axis. If unspecified, the variable `pha` is used if it exists and contains data in the required shape; otherwise no pharynx is plotted.
  - `--spline TRAJ1 TRAJ2 ...` (MVIEW `SPLINE`): specifies that the trajectories `TRAJ1`, `TRAJ2`, etc. (in each variable) should have a spline fitted in the spatial view. If specified, all names must refer to spatial trajectories. If unspecified, then all spatial trajectories with name starting with `T` are used as default. This is slightly different from MVIEW which disables spline by default, but in the command line it's hard to differentiate between `[]` (MVIEW "use `T*`") and `0` (MVIEW "disable"). If you want to hide the spline, just use the [**Hide spline**](#view-menu) action.
  - `--polyline-spline` (MVIEW `SPLINE` with a negative first index): specifies that the spline should be plotted as a polyline instead of a smooth curve. Might improve real-time update performance.
  - `--audio TRAJ`: specifies that the trajectory `TRAJ` (in each variable) should be used as the "privileged" audio trajectory. If specified, the name must refer to an audio trajectory. If unspecified, then the first audio trajectory is used as the default. If no audio trajectory exists, then all audio-related features (spectrogram time-slice, playback, etc.) are disabled.
  - `--framing TRAJ` (MVIEW `FTRAJ`): specifies that the trajectory `TRAJ` (in each variable) should be used for temporal framing. If unspecified, then the audio trajectory is used as the default framing trajectory, and if no audio trajectory is found, then the first trajectory of any kind is used as the framing trajectory.
  - `--temporal-display SPEC1 SPEC2 ...` (MVIEW `TEMPMAP`): a list of temporal view specifications. Each specification specifies one temporal plot. See [temporal view](#temporal-view) for more details regarding their presentation.
    - If designating an audio trajectory (sampling rate ≥ 5000 Hz): `TRAJ` or `TRAJ_MODIFIER`, where `MODIFIER` can be: `SPECT` (spectrogram), `RMS` (root mean square), `ZC` (zero-crossing rate), `F0` (fundamental frequency). **Note**: unlike MVIEW, we have a strict separation of audio and physiological scalar trajectories.
    - If designating a scalar trajectory (sampling rate < 5000 Hz): `TRAJ` or `TRAJ_MODIFIER`, where `MODIFIER` can be: ``VEL` (velocity), `ABSVEL` (absolute velocity).
    - If designating a spatial trajectory: `TRAJ`, optionally prefixed by `v` or `a`, and optionally suffixed by a subset of `xyz`, indicating if the trajectory should be movement, velocity, or acceleration, and which dimensions to plot. Specifying `xyz` is equivalent to no specification.

    These specification names can also be obtained from the "Temporal layout" dialog. By default, all trajectories are included in the temporal display; if audio is available, then its signal and `SPECT` trajectories are always ordered as the first two.

  - `--spatial-exclude TRAJ1 TRAJ2 ...` (MVIEW `SPATEX`): a list of trajectory names to exclude from the spatial view (they are still included in every other analysis, including the temporal view). If unspecified, then no trajectory is excluded. Unlike MVIEW, wildcards are not supported; just pass each trajectory name individually.
  - `--comps COL1 COL2 ...` (like MVIEW `IS3D`, but better): equivalent to the dataset `NCOMPS` [field](#dataset-format), but used as a global fallback when the `NCOMPS` field is absent. This global configuration is also used for non-trajectory data, such as palate trace. A single number `N` is equivalent to `0 .. N-1`.
  - `--view ELEV AZIM ROLL` (like MVIEW `VIEW`, but matplotlib conventions): the initial view of the spatial display, in terms of elevation, azimuth, and roll (in degrees). This is only used if the data is 3D. If unspecified, it defaults to `(0, -90, 0)` (i.e., sagittal section, right view). See [spatial view](#view-menu) for more details.
  - `--head MS` (MVIEW `HEAD`): the position (in milliseconds) of the left edge of the temporal selection. If specified, it must be a non-negative number less than `--tail - 25`. If unspecified, it defaults to the start of the data (0 ms). It only has an effect on the first opened window; subsequent windows inherit the opening window's selection.
  - `--tail MS` (MVIEW `TAIL`): the position (in milliseconds) of the right edge of the temporal selection. If specified, it must be a non-negative number greater than `--head + 25`. If unspecified, it defaults to the end of the first variable's data. It only has an effect on the first opened window; subsequent windows inherit the opening window's selection.
  - `--sex SEX` (MVIEW `SEX`): the subject's sex. `M` for male; `F` for female. This can be later customized in the 'Configure spectral analysis' dialog, but it affects the default LPC degree. Default is `M`.
  - `--spect-lim HZ` (MVIEW `SPECLIM`): frequency upper limit (Hz) for spectrogram display. This affects the visualization of the spectrograms but does not affect the underlying spectral analysis. Default is the Nyquist frequency.
  - `--lproc PROC` (MVIEW `LPROC`): specifies the label procedure to use. If unspecified, then the default label procedure `phonoscape.lproc.lp_default` is used. If specified, it must be either a Python module specifier (qualified name based on `sys.path`) or a path (ending in `.py`, resolved relative to CWD) to a module starting with `lp_`. See [labeling procedures](#labeling-procedures) for more details.
  - `--dproc PROC [ARG ...]` (MVIEW `DPROC`): specifies a data procedure and optional positional arguments. Its handling is like `--lproc`, except the module must start with `dp_`, and there is no default. Arguments that parse as finite integers or floating-point numbers are passed as numbers; all others, including `nan` and infinities, are passed as strings. Repeat the option to run multiple procedures in order. See [data procedures](#data-procedures) for more details.
  - `--pproc PROC [ARG ...]` (MVIEW `PPROC`): specifies a plotting procedure and optional positional constructor arguments. Its handling is like `--dproc`, except the module must start with `pp_`. See [plotting procedures](#plotting-procedures) for more details.

Note that the framing and audio trajectory discovery is slightly different from MVIEW's; for one, we never special-case the very first trajectory, other than as a default. If you specify another trajectory to use, the first track is just like any other one for audio playback, framing, etc.

The `NAME`, `VLIST` and `VLSEL` arguments are not supported because all of their downstream effects can be easily customized, and they interact poorly with other features (e.g., "Variables" menu, the `variables` argument, etc.). Please let me know if you have a specific use case.

Other forms of `mview` data loader, including struct data and raw numeric arrays, are not supported. To pass a variable list, simply use a glob pattern like `{var1,var2}`. Other `mview` invocations including no-arg foregrounding and `abort` are also not supported because you shouldn't be interacting through the terminal.

## Dataset format

The `.mat` file contains three levels:

- Variables: each PhonoScape window views one variable.
- Trajectories: each variable contains one or more trajectories, represented as an array of structs.
- Fields: each trajectory struct has required and optional fields.

Only variables that contain structs are considered valid variables. Other variables (those that contain plain arrays) are considered supplementary data. They are only useful if some other [argument](./arguments.md) refers to them:

- `--palate`: looks for a variable containing a `[n_samples × n_dims]` array of palate points.
- `--pharynx`: looks for a variable containing a `[n_samples × n_dims]` array of pharynx points.

The following fields are required for each trajectory struct:

- `NAME` (string): trajectory name. Will be uppercased and stripped of underscores. The actual names absolutely do not matter with one quirk: if the `--spline` [argument](#command-line-arguments) is not provided, all spatial trajectories with name starting with `T` will be used as default.
- `SRATE` (float): sampling rate in Hz. The actual sampling rate value only matters in one place: trajectories with `SRATE` ≥ 5000 Hz are considered audio trajectories, and those with `SRATE` < 5000 Hz are considered physiological trajectories.
- `SIGNAL` (array `[n_samples × n_dims]`): 1D is scalar, 2D or 3D is spatial. Higher dimensions are truncated off and moved into `ANGLES`; if `ANGLES` is also provided, then the extra dimensions are ignored and `ANGLES` is used instead.

All trajectories in a variable are expected to have roughly the same `n_samples * SRATE`. When displaying, the minimum duration is used (i.e., where all trajectories have data).

For 3D data, the following axis-component mapping is preferred (configurable via the `--comps` [argument](#command-line-arguments)):

- The first component (x-axis) is sagittal (posterior = negative, anterior = positive)
- The second component (y-axis) is transverse (right = negative, left = positive)
- The third component (z-axis) is longitudinal (inferior = negative, superior = positive).

The following optional fields are effectively variable-wide metadata. Only the first struct's field is used.

- `LABELS` (data type TODO): TODO. The `--labels` [argument](#command-line-arguments) takes priority over this. Only the first struct's `LABELS` field is used.
- `CONTOURS` (data type TODO): TODO.

The following optional fields may be provided for each trajectory struct:

- `COLOR` (array `[1 × 3]`, each in range `[0, 1]`): Specifies the RGB color. If unspecified, scalar trajectories become text-color and spatial trajectories get an arbitrary color. If specified, this value takes top priority on window initialization. Can later be customized through [temporal layout](#view-menu).
- `SPREAD` (array `[1 × 2]`): TODO.
- `NCOMPS` (number or array `[1 × n_dims]`):
  - If a number, must be either 2 or 3. If 3, then the trajectory data must have at least 3 dimensions, and the first 3 are used as XYZ coordinates for the spatial view. This is practically useless, though, because it can be inferred. So the only useful case is if `NCOMPS` is 2 but the trajectory data has 3 dimensions. In that case, only the first 2 dimensions are used for the spatial view, and the 3rd dimension is treated as `ANGLES`.
  - If an array, specifies the column indices of the trajectory data for each dimension. For example, if the trajectory has 3 dimensions but `NCOMPS` is `[0, 2]`, then the 1st and 3rd dimensions (which are normally `x` and `z`) are used for the spatial view, and the 2nd dimension is treated as `ANGLES`. You may also use it to reorder dimensions, e.g., `[0, 2, 1]` uses the data's `z`-axis as the spatial `y`-axis and the data's `y`-axis as the spatial `z`-axis. It must contain no duplicates and all indices must be valid for the trajectory data dimensions.
  - If not provided, then it's inferred from `SIGNAL.shape[1]`, with the first 3 dimensions used for the spatial view (in `x`, `y`, `z` order) and any extra dimensions treated as `ANGLES`.
- `ANGLES` (array `[n_samples × n_extra]`): Only used by external data procedures.
- TODO: `AUDIO` (boolean)?

## Menu bar

### File menu

- **Variables**: Only available when viewing >1 variables. Each variable opens in a new window. The first variable is selected by default. We ensure that the same variable can only be opened in one window at a time. Opening a new window inherits most of the current configuration, _except_ the cursor position which is always reset to the beginning.
  - **Previous (Ctrl+1)**: Opens the previous variable in the order they appear in the dataset. Cycles across the boundary (slightly different from MVIEW).
  - **Next (Ctrl+2)**: Opens the next variable in the order they appear in the dataset. Cycles across the boundary (slightly different from MVIEW).
  - **Next; close current (Ctrl+3)**: As it says.
  - **Next plus export (Ctrl+4)**: TODO
  - **Next; export, close current (Ctrl+5)**: TODO
  - **Next; save labels, close current (Ctrl+6)**: TODO
  - **Next; export/save labels, close current (Ctrl+7)**: TODO
- **Save**: TODO
- **Export**: TODO
- **Open figure**: Opens one of the figures in a new window with matplotlib tools (configuring dimensions, save as file, etc.), like what you get with `plt.show()`; usually for the purpose of exporting the figure, but also useful for detailed inspection. This is equivalent to MVIEW's "Duplicate window".
  - **Temporal view**: Open the right panel only.
  - **Spatial view**: Open the top-left panel only.
  - **Entire window**: Clone all plots in the current window as a single matplotlib figure. Currently the layout is broken.
- **Close window (Ctrl+W)**: Closes the current window only.
- **Close all**: Closes all variable windows, which should quit the application.

### Data menu

- **Report**: Prints data at the cursor location to the terminal. Format:

  ```plain
  {Variable name}:  cursor @ {cursor} ms; selection is [{head} {tail}] ({duration}) ms
  Window {length} ms:  {x} zero crossings, RMS = {x} ({x} dB), F0 = {x} Hz, L1 = {x}, skew = {x}, kurt = {x}
  Formants (BW):  F1 = {loc} ({bw})  F2 = {loc} ({bw})  ...
  Traj:     TDx    TDy ...
  Vals:   -59.3   -7.6 ...
  ```

  The second row only shows analysis from the "privileged" audio track, if it exists. The analysis window length is used by all analyses on this row. The spectral center of gravity (COG) analysis (L1, skewness, kurtosis) uses some additional parameters: # FFT eval points, spectral display cutoff, pre-emphasis, and averaging window and overlap (only if the algorithm is averaging). In MVIEW, all of these parameters are hard-coded. Currently the algorithm is fixed to be averaging (instead of windowing) and the spectrum is fixed to be magnitude (instead of power).

  Note that the "Traj" list outputs at least one column for each temporally displayed trajectory (except raw audio signals and spectrograms; unlike MVIEW, analyzed trajectories of non-"privileged" audio tracks are still reported here), depending on which dimensions are being viewed.

  TODO: LaTeX/Markdown/CSV/JSON/Excel-paste-compatible output.

- **Track formants (Ctrl+J)**: TODO
- **Spectral analysis (Ctrl+A)**: Opens a dialog to configure the spectrogram parameters. These parameters may affect: the cursor spectrum in the bottom left, the temporal analysis in the temporal view (`SPECT`, `RMS`, `ZC`, `F0`), and the **Report** action. Note that the "nudge" setting has been moved to the ["Configure movement"](#movement-menu) dialog.
  - **Active analyses** (default: LPC): TODO
  - **Analysis window (ms)** (default: 30ms): Configures the window size for the `RMS` and `ZC` temporal analyses (unlike MVIEW which uses a fixed window), the window size for the **Report** output, and the cursor spectrum. The `SPECT` temporal analysis uses the **Averaging window** instead.
  - **Number of LPC coeffs** (default: `audio_sampling_rate / 1000 + 8` if female, otherwise `audio_sampling_rate / 1000 + 4`): Configures the LPC analysis (if enabled) in the cursor spectrum.
  - **# FFT eval points** (default: 256): Configures the frequency resolution of all relevant spectral analyses. Unlike MVIEW (in MATLAB fewer FFT eval points silently truncates the window), the number of FFT samples must be at least the window sample size.
  - **Averaging window (ms)** (default: 6ms): Configures the window size for the `SPECT` (I don't think this is the best way but this is how it is in MVIEW) and the AVG analysis (if enabled).
  - **Overlap (ms)** (default: 1ms): Configures the window shift for the `SPECT` and the AVG analysis (if enabled).
  - **SPL reference (μPa)** (default: 20μPa): Reference amplitude used when converting cursor/external spectra to dB. MVIEW's default is 20, corresponding nominally to 20µPa, but this is only physically meaningful for calibrated pressure signals. For ordinary digital audio, it acts as a vertical dB normalization/plotting offset.
  - **Spectral display cutoff (Hz)** (default: `audio_sampling_rate / 2`): Affects visualization only. Configures the ymax of `SPECT` and the xmax of the time-slice spectrograms.
  - **Pre-emphasis** (default: 0.98): If the **(Adaptive)** checkbox is checked, then the pre-emphasis coefficient is automatically determined by the signal (by computing the lag-1 autocorrelation). Otherwise, the specified coefficient is used (which should be between 0 and 1). Affects cursor spectrum only (TODO: this way is for MVIEW compatibility; `SPECT` uses hard-coded first-difference. I think this config should apply there too.)
  - **Subject gender** (default: `--sex` [argument](#command-line-arguments)): Affects F0 heuristics.
  - **Spectrogram** (default: wide): Acts as a multiplier for **Averaging window** (and affects `SPECT` only). **Wide** = 1, **Mid 1** = 2, **Mid 2** = 3, **Narrow** = 4. The longer the window, the better the frequency resolution but poorer the temporal resolution.
- **Data procedures**: **Configure...** opens the ordered application DPROC list. Procedures can be appended from `dp_*.py` files, deleted, or moved up and down; they execute from top to bottom. When a procedure declares constructor arguments, adding it opens a form with one text input per argument and fills optional fields with their defaults. The selected procedure's arguments can be changed later with **Arguments...**. Procedures without arguments skip this dialog. **Clear** removes the full list. Applying any change reloads the matching variables from the original `.mat` file, invalidates the processing cache, reprocesses open variables, and rebuilds their data-dependent views. Runtime DPROC switching is a PhonoScape extension; MVIEW only accepts DPROCs during window initialization.

### View menu

- **Temporal layout (Ctrl+C)**: Configure which trajectories to display in the temporal view. It launches a dialog where you can:
  - Select available trajectories from the left-hand side to add (`>`) to the display area on the right-hand side.
  - Select displayed trajectories from the right-hand side to remove (`x`) from the display area.
  - Select one displayed trajectory from the right-hand side to reorder (`^` and `v`).
  - Select one displayed trajectory from the right-hand side to customize its content. For spatial trajectories, you can choose to display position, velocity, or acceleration, and which dimensions to display. For scalar trajectories, you can choose to apply a temporal analysis (spectrogram, RMS, zero-crossing rate, fundamental frequency, etc.).
  - Select one trajectory from either side to customize its color. Unlike MVIEW, you can customize colors from the left-hand size too, which means you can customize a color in the spatial view even if you don't load it into the temporal view.
  - Select a spectrogram to customize its color contrast. This is equivalent to the MVIEW vertical slider in the bottom left. The spectrogram is power-law normalized. The higher the setting, the higher the gamma parameter, and the sharper the contrast.

  The list of names on the right-hand side are known as "temporal display specifications". They are also used in the `--temporal-display` [argument](#command-line-arguments) and the "Report" output.

- **Set common scaling**: Opens a dialog to configure the y-axis limits for all spatial trajectories.
  - **Adaptive scaling**: Each trajectory has its own y-axis limits, determined by the range of the trajectory data (i.e., matplotlib default auto-scaling logic). New in PhonoScape.
  - Configured spreads: Configure a common spread for all movement/velocity/acceleration trajectories, respectively. The `ymax - ymin` will be equal to that value, leaving an equal margin on the top and bottom.

  By default adaptive scaling is enabled and you cannot configure spreads. When you disable it, the spreads default to `1.1` of the maximum range across all _visible_ trajectories (different from MVIEW, which also considers invisible trajectories and therefore can end up with an excessively large common scale). The values you set (or default) are good for as long as the temporal display remains the same or adaptive scaling remains disabled; the next time you enable and re-disable adaptive scaling, or when you change the temporal display settings, the common scaling will be re-computed.

- **Hide spline**: Only available when the `--spline` [argument](#command-line-arguments) (including its default value) specifies a non-empty set. Toggles the display of the spline curve.
- **Spatial history**: Configures whether and how the spatial trajectories are plotted. By default it's **None**, meaning that only the current-time spatial positions are shown. When **History** is selected, each trajectory has additionally a curve showing its full spatial movement path in the selection. When **Hue** is selected, the same movement path is shown, but colored using a hue map showing the temporal progress instead of using the trajectory's color. This menu used to be available in the right-click context menu. This is significantly different from how MVIEW works, which plots one set of paths each time "Hue" or "History" is clicked, allowing multiple selections to be viewed at once; I personally think my way is clearer, but let me know if that capability is useful.
- **Spatial 3D view**: Only available when the display is 3-dimensional. Configure the view camera angle.
  - **2D/3D view (1/2/3)**: 6 predefined camera positions. These options are visually consistent with MVIEW, but MATLAB uses different specification conventions from matplotlib, so the physical parameters are different.

    | Name        | Elevation | Azimuth | Roll | Behavior                          |
    | ----------- | --------- | ------- | ---- | --------------------------------- |
    | 2D view (1) | 90        | 0       | 90   | Transverse section, superior view |
    | 2D view (2) | 0         | -90     | 0    | Sagittal section, right view      |
    | 2D view (3) | 0         | -180    | 0    | Coronal section, anterior view    |
    | 3D view (1) | 18        | 20      | 0    | Left anterosuperior view          |
    | 3D view (2) | -30       | -62.5   | 0    | Left posteroinferior view         |
    | 3D view (3) | -20       | -117    | 0    | Left anteroinferior view          |

  - **Specify view**: Opens a dialog to configure your own elevation/azimuth/roll parameters.
  - **Free rotate**: Toggles whether the spatial view can be freely rotated by dragging with the mouse.

TODO: not sure if I should implement circle-fitting.

### Play menu

Only available if an audio trajectory exists.

- **Play (Ctrl+P)**: Play the audio at the specified interval:
  - **Selection**: Between head and tail.
  - **Entire file**: From the start to the end of the data.
  - **To cursor**: Between head and the cursor. If cursor is before head, then play selection. This is different from MVIEW, which plays nothing.
  - **From cursor**: Between cursor and tail. If cursor is after tail, then play selection. This is different from MVIEW, which plays nothing.
  - **150ms @ cursor**: 150ms centered at the cursor, clamped to the selection (different from MVIEW; if you want the MVIEW behavior, slightly expand your selection).
  - **Between labels**: Only has an effect if the cursor is between two labels. Plays the audio between the previous and next labels.
- **Playback track**: When multiple audio trajectories are available, selects which
  one is played. This does not change the privileged audio trajectory used for
  spectral analysis.

Note that the behavior configured here applies to the "Play" button in the navbar as well.

### Selection menu

Currently a minimum of 25ms is enforced for the selection duration, regardless of sampling rate (slightly different from MVIEW). Customization will be allowed.

- **Set head to cursor (Ctrl+D)**: As it says; clamped to `tail - 25ms`.
- **Set tail to cursor (Ctrl+T)**: As it says; clamped to `head + 25ms`.
- **Set selection to label pair**: Only has an effect if the cursor is between two labels. Sets head to the previous label and tail to the next label. The selection is at least 25ms long and is centered at the midpoint (or touches the start/end boundaries of the data).
- **Reset selection**: Sets the selection to the whole data.
- **Shrink selection**: Shrinks the selection by 10% on each side, keeping the center fixed. The selection is at least 25ms long.
- **Expand selection**: Expands the selection by 10% on each side, keeping the center fixed. The selection is at most the whole data. If one end is out of bounds, the selection is shifted to fit instead of truncated (unless it cannot fit).
- **Shift selection left (Ctrl+L)**: Shifts the whole selection to the left by its width (until it touches the start of the data), keeping the width fixed.
- **Shift selection right (Ctrl+R)**: Shifts the whole selection to the right by its width (until it touches the end of the data), keeping the width fixed.
- **Auto-update**: TODO
- **Update (Ctrl+U)**: TODO

### Movement menu

- **Step forward (Ctrl+F)**: Moves the cursor forward by the nudge step size, bound by the selection.
- **Step backward (Ctrl+B)**: Moves the cursor backward by the nudge step size, bound by the selection.
- **Shift forward/backward**: Shifts the selection just like "Shift selection right/left", but keeps the cursor at the same relative position inside the selection. If the cursor is not inside the selection, it is set to the start of the selection.
- **Cycle forward/backward**: Continuously shifts the cursor forward/backward, wrapping around the selection boundary.
- **Reflective cycling**: Continuously shifts the cursor forward; if it hits one boundary, moves in the opposite direction.
- **Stop cycling (Ctrl+X)**: As it says.
- **Configure movement**: Opens a dialog to configure the movement behavior.
  - **Nudge step size (ms)** (default: 5ms): The amount of time to move when stepping forward/backward, in milliseconds. (In MVIEW this also controls the cycling; in PhonoScape you use playback rate instead.)
  - **Playback rate** (default: 1; i.e., synchronized with real time): How fast the simulated motion is relative to real time when cycling. For example, if the playback rate is 2, then the cursor moves twice as fast as real time, so a 10-second selection would take 5 seconds to cycle through.

  While cycling, the [read-out panel](#read-out) displays the actual nudge step size and frame rate of the simulated motion. The frame rate mostly depends on how fast your computer can process each cursor update. On my M1 mac, it's around 10 FPS, so at 1x playback, each nudge step is approximately 100 ms (sorry Python isn't really efficient for real-time stuff). You can improve the temporal resolution by reducing the playback rate.

### Label menu

Unlike MVIEW, labels are ordered by their creation, not by their temporal position; this affects most actions below. However, sorting and reordering is allowed if you prefer some other ordering.

- **Make label**: Opens a dialog to add a new simple label at the end of the labels list. By default it's at the cursor position. Unlike MVIEW: (1) this always only adds a simple label and doesn't invoke the labeling procedure; (2) a name is required.
- **Edit labels**: Opens a dialog to edit the labels list. Each label has a name, a position (in ms), and an optional note. You can delete and reorder labels. You can also edit the name, position, and note of each label. The position must be between the start and the end of the data.
- **Clear all labels (Ctrl+Y)**: As it says. Shows a confirmation dialog.
- **Export labels (Ctrl+9)**: Exports labels to a `.lab` text file. The format is the same as MVIEW:

  ```plain
  LABEL    OFFSET    NOTE
  {name}   {ms}      {optional note}
  ```

  All separators are tabs.

- **Import labels**: Imports labels from a `.lab` text file. The format is the same as MVIEW (see above). The imported labels are appended to the labels list. Only the `LABEL` and `OFFSET` columns are considered; any subsequent text is ignored (including the note).
- **Save labels**: Saves the labels to the app shared memory (analogous to the MATLAB workspace), with an associated name.
- **Load labels**: Loads the labels from the app shared memory. The loaded labels replace the current labels.
- **Labeling behavior**: Shows the active LPROC. **Clear** restores the default behavior, **Select...** loads an `lp_*.py` procedure, and **Configure... (Ctrl+K)** displays the active procedure's declared runtime settings. Selecting a configurable procedure opens the same form before installing it; cancelling keeps the previous behavior active.

## UI elements

### Navbar

The **Play** button has the exact same functionality as the one in the [play menu](#play-menu).

You can read off and edit the cursor, head, and tail positions, all in milliseconds.

### Temporal view

The temporal view is the right panel. It displays the trajectories as time series, with time on the x-axis and the trajectory value(s) on the y-axis. The first plot is the _framing trajectory_ specified with the `--framing` [argument](#command-line-arguments). It always displays the full data. The current selection is highlighted. The cursor and labels are also visible.

You can drag the selection in the framing trajectory to shift it, or drag its boundaries to resize. Double-clicking resets it to the entire data.

All remaining plots are the _temporal display trajectories_ specified with the `--temporal-display` [argument](#command-line-arguments) and customizable via the ["Temporal layout" dialog](#view-menu). They only display the data within the current selection. The cursor and labels are also visible, should they be inside the selection.

The trajectories' colors are initialized by the `COLOR` field in the dataset or otherwise arbitrarily. You can select colors through [temporal layout](#view-menu). If the data is multidimensional, each dimension is plotted separately, with x being the most opaque and z being the most transparent (with a legend).

Following MVIEW behavior, the velocity/acceleration of the whole vector (e.g., `vTD`) only displays the magnitude (and is therefore unsigned), while the velocity/acceleration of specific dimensions (e.g., `vTDx`, `vTDxy`) displays each separate dimension (and is signed).

If multiple curves are plotted, each curve will be re-centered (`curve - (max(curve) + min(curve)) / 2`) to avoid inflating the y-range.

By default, each axis' y-range is adaptive to the range of the trajectory data (using matplotlib's default auto-scaling). You can also configure [common scaling](#view-menu) for spatial trajectories, so that all movement/velocity/acceleration trajectories each share the same y-span.

If a single curve is plotted and it is not movement (i.e., scalar, velocity, or acceleration), the zero line will be indicated as a dashed line should it be within the y-span of the plot.

Unlike MVIEW, all scalar trajectories with sampling rate >5000Hz—not just audio—support spectrogram display (this was nominally supported in MVIEW but in reality it seems to be sketchy). Short Time Fourier Transform (STFT) is used. You can customize its data using the following [spectral analysis](#data-menu) options:

- **# FFT eval points**
- **Averaging window**
- **Overlap**
- **Spectral display cutoff**
- **Spectrogram**

You can also configure its contrast using the [temporal display configuration](#view-menu).

You can click in the temporal display trajectories to set the cursor, or drag to move the cursor. You can also drag a label to move it, or double-click one to edit it. You can right-click to create a label at the position (this invokes the [labeling procedure](#labeling-procedures)).

### Spatial view

The spatial view is the top-left panel. It displays the locations of all spatial signals at the cursor position. It is not affected by which ones are temporally displayed; to exclude certain signals, you can use the `--spatial-exclude` [argument](#command-line-arguments). The plot is 2D or 3D depending on the data's dimensions (configurable via the `--comps` [argument](#command-line-arguments)).

The sensors' colors are consistent with the temporal trajectories' colors.

The axes' ranges are set to contain all spatial movements across all variables, not just the current variable (unlike MVIEW).

If the `--palate` or `--pharynx` [argument(s)](#command-line-arguments) are configured, they will be plotted in the spatial view as lines.

If the `--spline` [argument](#command-line-arguments) is configured, the spline curve (as a polyline if `--polyline-spline` is also specified) will be plotted in the spatial view. You can configure its display via the [**Hide spline**](#view-menu) action.

The spatial view optionally shows the movement path of the trajectories within the selection as curves, either in the trajectory color or colored by temporal progress. You can configure this via the [**Spatial history**](#view-menu) menu. (Again, the behavior is different from MVIEW.)

When the plot is 3D, you can customize the camera via the [spatial options](#view-menu) or the `--view` [argument](#command-line-arguments). When "Free rotate" is enabled, you can drag the plot to rotate the camera. The current camera angle is shown in the [read-out panel](#read-out) at the bottom left.

On right-click, the context menu is no longer shown. Configuration of the spatial history has been moved to the [View menu](#view-menu).

### Cursor spectrum

The cursor spectrum is the bottom-left panel. It shows the frequency spectrum of the audio signal at the cursor position, computed using the parameters configured in [spectral analysis](#data-menu):

- **Active analyses**
- **Analysis window (ms)**
- **Number of LPC coeffs** (LPC-only)
- **# FFT eval points**
- **Averaging window (ms)** (AVG-only)
- **Overlap (ms)** (AVG-only)
- **SPL reference (μPa)**
- **Spectral display cutoff (Hz)**
- **Pre-emphasis**

All 4 modes are supported and displayed in the same panel: Linear Predictive Coding (LPC), Discrete Fourier Transform (DFT), Average (AVG), Cepstral (CEPS). By default only LPC is enabled. In MVIEW, only the former two are displayed in the main panel; in PhonoScape, all of them are, rendering the external spectrum unnecessary.

The x-axis limit is from 0 to the value configured by **Spectral display cutoff**. The y-axis is in dB, whose limits expand as the plot updates (i.e., as you move the cursor). The way to reset the limit is to re-adjust the [SPL reference](#data-menu) which effectively shifts the curve.

It also includes a small zoomed view of the audio signal around the cursor. This is not the same as the MVIEW's plot at this position: instead, it's more similar to the audio clip shown when right-clicked on the cursor spectrum (however, also unlike MVIEW, the clip strictly only includes `[cursor - window / 2, cursor + window / 2]`, while MVIEW includes `[cursor - window, cursor + window]`). The zoom window is always synchronized with the analysis window, so you know the raw signal that's submitted for spectral analysis. For this reason, you must configure its window size through [spectral analysis](#data-menu) **Analysis window** instead of using the right-click context menu or a separate slider. In addition to the audio signal, it shows the cursor (centered, green dash line) and the Hann window curve (yellow).

The vertical slider here that customizes the spectrogram contrast has been moved to [Temporal layout](#view-menu).

### Read-out

At the very bottom-left, there is a small panel. What it displays depends on what you just did.

1. If you just clicked on a temporal trajectory, it shows the trajectory name (new in PhonoScape!) and the value at the cursor. The text is not cleared when the mouse is released or moved outside; it is persisted so you can copy it out.
2. If you just panned the 3D spatial view, it shows the current camera angle in terms of elevation, azimuth, and roll. In MVIEW, a separate message box is used for this.
3. If you are [cycling](#movement-menu) through the selection, it shows the frame rate, playback rate, and effective nudge step size of the simulated motion.

The cursor/head/tail inputs have been moved to the [navbar](#navbar).

## External procedures

There are three types of external procedures: data procedures (DP), plotting procedures (PP), and labeling procedures (LP). They must be defined in files called `dp_<name>.py`, `pp_<name>.py`, and `lp_<name>.py`, respectively. Each module is only imported once for the lifetime of the application. Each module defines a single class that implements the corresponding protocol, with the name that's `<name>` converted to PascalCase (e.g., `dp_est_TV` → `EstTVDP`, `pp_movie` → `MoviePP`, `lp_find_gest` → `FindGestLP`). The CLI constructs DPROC instances once per application and resolves LPROC/PPROC names to constructors. When a variable window is initialized, each DPROC instance processes that variable exactly once and the window constructs its own LPROC/PPROC with its window state.

Standalone `dp_*.py`, `pp_*.py`, and `lp_*.py` procedure modules must use absolute imports. Relative imports are not supported because procedure files are loaded without package context. Import PhonoScape APIs with their full names, such as `from phonoscape.dproc.protocol import DataProcedure`.

### Data procedures

The following built-in data procedures are provided, and can be imported directly by using `--dproc phonoscape.dproc.dp_<name>`:

- `dp_agg_vel`
- `dp_az_el`
- `dp_est_TV` (TODO)
- `dp_F0` (TODO)
- `dp_FA_labels` (TODO)
- `dp_flip`
- `dp_formants` (TODO)
- `dp_jaw_angle`
- `dp_lip_aperture`
- `dp_pal_dist`
- `dp_PCA`
- `dp_subtract_jaw`
- `dp_tong_area`
- `dp_tong_vel`
- `dp_traj`
- `dp_vel`

`dp_est_TV`, `dp_F0`, and `dp_formants` are compatibility placeholders because their MATLAB implementations delegate to substantial external estimators that are not included here. `dp_FA_labels` is also a compatibility placeholder because PhonoScape intentionally does not allow datasets or DPROC results to carry labels. Constructing any of these placeholders raises `NotImplementedError` with the reason.

A custom data procedure can be defined by creating a new class that inherits from `DataProcedure`. The class must implement the following protocol (which, again, should be defined in a file `dp_my_example.py`):

```py
from typing import Unpack

from phonoscape.dproc.protocol import DataProcedure, DProcArgument, DProcArgs
from phonoscape.state import DatasetVariable, Trajectory


class MyExampleDP(DataProcedure):
    name = "My data procedure"
    arguments = (DProcArgument("output_name", default="COPY"),)

    def __init__(self, output_name: str = "COPY") -> None:
        self.output_name = output_name

    def process(
        self,
        data: DatasetVariable,
        **kwargs: Unpack[DProcArgs],
    ) -> None:
        source = data.trajectories["TT"]
        data.trajectories[self.output_name] = Trajectory(
            name=self.output_name,
            kind="scalar",
            sample_rate_hz=source.sample_rate_hz,
            n_samples=source.n_samples,
            color=None,
            data=source.data[:, 0].copy(),
            angles=None,
        )
```

The procedure receives the current variable explicitly and may mutate existing trajectories or add/remove trajectories. `kwargs` contains the palate trace, pharynx trace, and a read-only sequence of labels. Unmodeled fields from the original MATLAB trajectory struct are available in `trajectory.metadata`. DPROCs cannot produce labels; labels are managed separately by LPROCs. Under the current loading policy, the label sequence passed to a DPROC is empty.

Every `DataProcedure` subclass must declare its constructor fields in `arguments` (even if there's none, in which case declare `arguments = ()`). Use one `DProcArgument` per field, select `kind="integer"` or `kind="number"` for numeric fields, and provide `default` for optional fields. A repeatable field can declare `repeatable=True`, `minimum`, and `maximum` (the number of allowed values); tuple defaults provide its initial values. This declaration drives the data-procedure configuration form.

On the command line, constructor arguments follow their procedure name. For example, this passes `"TT"`, `"TD"`, and the number `5` to the first procedure, then runs a second procedure without arguments:

```bash
phonoscape data.mat --dproc dp_vel TT TD 5 --dproc dp_flip
```

### Plotting procedures

The following built-in plotting procedures are provided, and can be imported directly by using `--pproc phonoscape.pproc.pp_<name>`:

- `pp_movie`
- `pp_phase`

A custom plotting procedure can be defined by creating a new class that inherits from `PlottingProcedure`. The class must implement the following protocol (which, again, should be defined in a file `pp_my_example.py`):

```py
TODO
```

### Labeling procedures

A labeling procedure controls all behaviors relevant to labeling, namely:

- Configure its own behaviors (either on first load or through [Label menu > Labeling behavior > Configure](#label-menu)).
- Plotting the labels in the temporal view.
- Handling right-clicks in the temporal view (create).
- Handling double-clicks on labels in the temporal view (edit/delete).
- Handling dragging of labels in the temporal view.
- [Label menu](#label-menu) actions: edit, export, import, save, load.

Unlike MVIEW, the default labeling procedure is not special-cased; it is also defined in a file. The following built-in labeling procedures are provided, and can be imported directly by using `--lproc phonoscape.lproc.lp_<name>`:

- `lp_default`
- `lp_export_vals` (TODO)
- `lp_extents` (TODO)
- `lp_find_gest`
- `lp_peaks`
- `lp_phase_ang`
- `lp_snap_ex`

`lp_extents` and `lp_export_vals` are compatibility placeholders. The former requires procedure-owned mouse-down/drag/mouse-up callbacks, which the current label procedure protocol does not expose. The latter requires formant estimates, which are not currently implemented. Constructing either placeholder raises `NotImplementedError` with the reason.

`lp_peaks` labels every similar extremum in the current selection (Shift selects maxima; an unmodified click selects minima). `lp_snap_ex` moves a new label to the nearest extremum using the same modifier convention. `lp_phase_ang` uses a Control-click to snap a new label to a velocity minimum and exports labels as phase angles relative to a cycle bracketed by matching first and last trajectory labels. `lp_find_gest` can display its diagnostic movement/velocity plot and exports grouped offsets, positions, velocities, and peak displacements. These procedures use their original MVIEW defaults and declare their available settings for the shared configuration dialog.

Configured procedures are prompted once when the first window opens. Newly opened variable windows inherit both the active procedure class and its current configuration without prompting again. Configured export destinations follow MVIEW: `<SCREEN>` writes tabular output to the console, while a filename appends rows and writes a header only when the file is new or empty. Procedures without a configured export destination retain PhonoScape's save-file prompt.

A custom labeling procedure can be defined by creating a new class that inherits from `LabelProcedure`. The class must implement the following protocol (which, again, should be defined in a file `lp_my_example.py`):

```py
from dataclasses import dataclass
from pathlib import Path
from typing import Unpack

from phonoscape.lproc.protocol import (
    ClickContext,
    ConfigureResult,
    LabelEdit,
    LabelPlotContext,
    LabelProcedure,
    LabelUpdateResult,
    LProcConfigField,
    LPWindowState,
    RenderedLabel,
)
from phonoscape.state import Color, Label


@dataclass
class MyExampleConfig:
    threshold: float = 0.5
    enabled: bool = True


class MyExampleLP(LabelProcedure):
    # Displayed in the "Labeling behavior menu".
    name: str = "My procedure name"
    state: LPWindowState

    # PhonoScape owns the widgets, parsing, dialog lifecycle, and errors.
    configuration_fields = (
        LProcConfigField("threshold", "Threshold", "number", 0, 1),
        LProcConfigField("enabled", "Enable snapping", "boolean"),
    )

    def __init__(self, state: LPWindowState):
        super().__init__(state)
        self.config = MyExampleConfig()

    def apply_configuration(self, values) -> ConfigureResult:
        # Validate relationships between fields here by raising ValueError. The
        # inherited method atomically replaces the dataclass configuration.
        return super().apply_configuration(values)

    def plot_label(self, label: Label, context: LabelPlotContext) -> RenderedLabel:
        # The RenderedLabel object contains:
        # - `artists`: list of artists that have been added to the axes. They
        # will be removed when deleting/replotting.
        # - `hit_test_artists`: must be a subset of `artists`. They are used
        # to tell if the user is clicking on a label for dragging/editing.
        #
        # You may use context.plot_default(label) to plot a line and maybe a
        # text label, respecting the label's name, offset, and color.
        # You can add additional artists later.
        rendered = context.plot_default(label)
        text_artist = context.ax.text(
            label.offset_s, 0, f"My label", color="red", fontsize=8
        )
        rendered.artists.append(text_artist)
        return rendered

    def get_default_label_color(self, context: ClickContext) -> Color | None:
        # Called before the right-click label dialog opens. Returning None
        # uses the core default (red).
        return self.state.colors[context.spec.traj_name]

    def create_label(
        self, label: Label, context: ClickContext | None = None
    ) -> LabelUpdateResult:
        # For a right-click, label.color is the color the user ultimately
        # selected in the dialog, which may differ from the default above.
        ...

    def edit_label(
        self, label_idx: int, **kwargs: Unpack[LabelEdit]
    ) -> LabelUpdateResult:
        ...

    def move_label(
        self, label_idx: int, offset_s: float, context: ClickContext
    ) -> LabelUpdateResult:
        # Called while a label is dragged. The default delegates to edit_label.
        ...

    def delete_labels(self, labels: list[int]) -> LabelUpdateResult:
        ...

    def on_clear_labels(self) -> None:
        ...

    def import_labels(self, path: Path) -> LabelUpdateResult:
        ...

    def export_labels(self, labels: list[Label], path: Path | None) -> None:
        ...
```

Most of these methods provide sensible default implementations, so you only need to override the ones that are relevant to your procedure. See the built-in labeling procedures for examples.

Configuration declarations support string, integer, number, boolean, choice, color, and path fields. Numeric bounds, choice values, suffixes, help text, path mode, and path filters are specified through `LProcConfigField`; `configuration_description` supplies explanatory text above the form. The shared dialog collects a complete candidate configuration and calls `apply_configuration` only when the user accepts it, so cancellation never partially updates the procedure. Return `APPLIED_AND_REPLOT` when existing label artists must be rebuilt, or `APPLIED_AND_INVOKE` to request a label action after the dialog closes. Ctrl+K opens the active procedure's configuration.

For a right-click, the core calls `get_default_label_color(context)` before showing the label dialog. The method can use that particular click's trajectory, axes, modifiers, or other context to propose a color. Returning `None` uses the core default, red. After the user accepts the dialog, the core calls `create_label(label, context)` with the same click context; `label.color` contains the user's final choice, not necessarily the proposed default. A procedure that creates multiple labels or additional plot artists should propagate this final color to all of them. Ordinary **Make label** actions do not have a `ClickContext` and use the core default.

## Loading/saving configuration

TODO

## Programmatic invocation

Currently only the `phonoscape()` function is supported. It's not really designed as a utility library; you can find many better alternatives.

To import phonoscape, you must have installed it as a package instead of as a tool.

The parameters are exactly the same as the [command line arguments](#command-line-arguments) (that is to say, the CLI is a very thin wrapper around the function). Just translate `-` to `_` and remove the leading `--`. For example:

```py
from phonoscape import phonoscape

phonoscape(
    "./test_data/S02_data.mat",
    "*",
    palate="S02_pal",
    temporal_display=["AUDIO_SPECT", "TDx", "vTDx", "TDz", "vTDz"],
)
```

The only difference is procedure loading. The programmatic API accepts a `LabelProcedure` constructor and already-instantiated `DataProcedure` and `PlottingProcedure` objects. String procedure specifiers are CLI-only. Plotting procedures remember their positional constructor arguments so PhonoScape can create a fresh equivalent instance for each subsequently opened variable window. For example:

```py
from phonoscape import phonoscape
from phonoscape.dproc.dp_formants import FormantsDP
from phonoscape.lproc.lp_find_gest import FindGestLP
from pp_my_plot import MyPlotPP

phonoscape(
    "./test_data/S02_data.mat",
    "*",
    palate="S02_pal",
    temporal_display=["AUDIO_SPECT", "TDx", "vTDx", "TDz", "vTDz"],
    dproc=[FormantsDP()],
    lproc=FindGestLP,
    pproc=[MyPlotPP("TT", "Y")],
)
```

## Distribution

```bash
rm -rf dist build *.egg-info
uv build
uv run twine upload dist/*
```
