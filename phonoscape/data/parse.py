from pathlib import Path
from importlib import import_module
from importlib.util import spec_from_file_location, module_from_spec
import sys
import re
from fnmatch import fnmatch
from collections.abc import Sequence
from typing import TypedDict, Literal, TypeVar, cast, Any

import numpy as np
import matplotlib.pyplot as plt
from scipy.io import loadmat
from numpy.typing import NDArray

from ..state import (
    DatasetVariable,
    Trajectory,
    TrajDisplay,
    AudioTrajDisplay,
    ScalarTrajDisplay,
    SpatialTrajDisplay,
    Color,
    AppConfig,
    Label,
    get_component_names,
)
from ..dproc.protocol import DataProcedure
from ..lproc.protocol import LabelProcedure
from ..pproc.protocol import PlottingProcedure


class CmdArgs(TypedDict, total=False):
    palate: str | None
    pharynx: str | None
    spline: list[str] | None
    polyline_spline: bool | None
    audio: str | None
    framing: str | None
    temporal_display: list[str] | None
    spatial_exclude: list[str] | None
    comps: int | list[int] | None
    view: tuple[float, float, float] | None
    head: float | None
    tail: float | None
    sex: Literal["M", "F"] | None
    spect_lim: float | None
    lproc: type[LabelProcedure] | None
    dproc: Sequence[DataProcedure] | None
    pproc: type[PlottingProcedure] | None


def get_optional(arr: np.ndarray, name: str) -> np.ndarray | list[None]:
    if arr.dtype.names and name in arr.dtype.names:
        return arr[name]
    else:
        return [None] * len(arr)


def normalize_traj_name(name: str) -> str:
    return str(name).strip().upper().replace("_", "")


def is_data(arr: np.ndarray) -> bool:
    return (
        arr.dtype.names is not None
        and "NAME" in arr.dtype.names
        and "SRATE" in arr.dtype.names
        and "SIGNAL" in arr.dtype.names
    )


def load_variables(
    file: str | Path, variables_pattern: str, comps: int | list[int] | None
) -> tuple[dict[str, DatasetVariable], dict[str, Any], Literal[2, 3]]:
    raw = loadmat(file, squeeze_me=True)

    raw = {k: v for k, v in raw.items() if not k.startswith("__")}
    data = {k: v for k, v in raw.items() if is_data(v)}
    other = {k: v for k, v in raw.items() if not is_data(v)}

    if variables_pattern != "*":
        data = {k: v for k, v in data.items() if fnmatch(k, variables_pattern)}

    structured_data: dict[str, DatasetVariable] = {}
    seen_dimensions = set()
    for k, v in data.items():
        trajectories: dict[str, Trajectory] = {}
        estimated_durations = []
        known_fields = {
            "NAME",
            "SRATE",
            "SIGNAL",
            "COLOR",
            "NCOMPS",
            "ANGLES",
            # Labels are managed by LPROCs and are intentionally not imported
            # as part of a dataset or exposed to DPROCs as metadata.
            "LABELS",
        }
        for trajectory_index, (name, srate, signal, color, nComps, angles) in enumerate(
            zip(
                v["NAME"],
                v["SRATE"],
                v["SIGNAL"],
                get_optional(v, "COLOR"),
                get_optional(v, "NCOMPS"),
                get_optional(v, "ANGLES"),
            )
        ):
            name = normalize_traj_name(name)
            if signal.ndim == 0 or signal.ndim > 2:
                raise ValueError(
                    f"Don't know how to process trajectory not in the shape of [n_samples × n_dims]: {k}/{name}"
                )
            kind = (
                "spatial" if signal.ndim == 2 else "scalar" if srate < 5000 else "audio"
            )
            source_signal = signal
            if nComps is None:
                nComps = comps or (
                    list(range(min(3, signal.shape[1]))) if signal.ndim == 2 else [0]
                )
            if np.isscalar(nComps):
                nComps = list(range(int(nComps)))
            else:
                nComps = list(nComps)
            if signal.ndim == 2:
                if max(nComps) >= signal.shape[1]:
                    raise ValueError(
                        f"NCOMPS {nComps} is invalid for trajectory with shape {signal.shape}"
                    )
                elif len(set(nComps)) != len(nComps):
                    raise ValueError(f"NCOMPS {nComps} contains duplicates")
                elif len(nComps) > 3 or len(nComps) < 2:
                    raise ValueError(
                        f"NCOMPS {nComps} must specify 2 or 3 dimensions for spatial trajectory"
                    )
                remaining_comps = set(range(source_signal.shape[1])) - set(nComps)
                signal = source_signal[:, nComps]
                if angles is None and remaining_comps:
                    angles = source_signal[:, sorted(remaining_comps)]
            trajectories[name] = Trajectory(
                name=name,
                kind=kind,
                sample_rate_hz=float(srate),
                n_samples=signal.shape[0],
                color=(
                    color
                    if isinstance(color, str)
                    else tuple(color) if color is not None else None
                ),
                data=signal,
                angles=angles,
                metadata={
                    field_name: v[field_name][trajectory_index]
                    for field_name in (v.dtype.names or ())
                    if field_name not in known_fields
                },
            )
            estimated_durations.append(signal.shape[0] / float(srate))
        seen_dimensions.add(
            max(
                traj.data.shape[1]
                for traj in trajectories.values()
                if traj.kind == "spatial"
            )
        )
        structured_data[k] = DatasetVariable(
            name=k,
            # Added later because we only know the default audio traj *after* loading
            audio_traj=None,
            duration_s=min(estimated_durations) if estimated_durations else 0.0,
            trajectories=trajectories,
        )
    seen_dimensions.discard(0)
    if len(seen_dimensions) > 1:
        raise ValueError(
            f"Mix of 2D and 3D spatial trajectories found across variables. Please specify --comps to disambiguate."
        )

    return structured_data, other, next(iter(seen_dimensions)) if seen_dimensions else 2


def parse_trajectory_display_spec(
    name: str, first_variable: DatasetVariable, dimensions: Literal[2, 3]
) -> TrajDisplay:
    if match := re.match(r"^(.*)_(SPECT|RMS|ZC|F0)$", name):
        base_name, content = match.groups()
        if (
            base_name in first_variable.trajectories
            and first_variable.trajectories[base_name].kind == "audio"
        ):
            return AudioTrajDisplay(
                traj_name=base_name,
                content=cast(Literal["SPECT", "RMS", "ZC", "F0"], content),
            )
        else:
            raise ValueError(
                f"Trajectory '{name}' does not match any known audio trajectory for variable '{first_variable.name}'{f" (but this trajectory exists as {first_variable.trajectories[base_name].kind} trajectory)" if base_name in first_variable.trajectories else ''}"
            )
    if match := re.match(r"^(.*)_(VEL|ABSVEL)$", name):
        base_name, content = match.groups()
        if (
            base_name in first_variable.trajectories
            and first_variable.trajectories[base_name].kind == "scalar"
        ):
            return ScalarTrajDisplay(
                traj_name=base_name, content=cast(Literal["VEL", "ABSVEL"], content)
            )
        else:
            raise ValueError(
                f"Trajectory '{name}' does not match any known scalar trajectory for variable '{first_variable.name}'{f" (but this trajectory exists as {first_variable.trajectories[base_name].kind} trajectory)" if base_name in first_variable.trajectories else ''}"
            )
    match = re.match(r"^([va])?(.*?)(x)?(y)?(z)?$", name)
    if not match:
        raise Exception(f"Unexpected non-match")
    content, base_name, x, y, z = match.groups()
    if (
        base_name in first_variable.trajectories
        and first_variable.trajectories[base_name].kind == "spatial"
    ):
        components: list[Literal["x", "y", "z"]] = []
        if x:
            components.append("x")
        if y:
            components.append("y")
        if z:
            if dimensions < 3:
                raise ValueError(
                    f"Trajectory '{name}' specifies z component but data has only {dimensions} dimensions"
                )
            components.append("z")
        if not components:
            components = get_component_names(dimensions)
        return SpatialTrajDisplay(
            traj_name=base_name,
            traj_dims=dimensions,
            content=(
                "velocity"
                if content == "v"
                else "acceleration" if content == "a" else "movement"
            ),
            components=components,
        )
    elif base_name in first_variable.trajectories and first_variable.trajectories[
        base_name
    ].kind in ("scalar", "audio"):
        if content or x or y or z:
            raise ValueError(
                f"Trajectory '{base_name}' is {first_variable.trajectories[base_name].kind}"
            )
        if first_variable.trajectories[base_name].kind == "audio":
            return AudioTrajDisplay(traj_name=base_name, content="SIGNAL")
        else:
            return ScalarTrajDisplay(traj_name=base_name, content="MOVEMENT")
    else:
        raise ValueError(
            f"Trajectory '{name}' does not match any known trajectory for variable '{first_variable.name}'{f" (but this trajectory exists as {first_variable.trajectories[base_name].kind} trajectory)" if base_name in first_variable.trajectories else ''}"
        )


def normalize_args(
    file: Path,
    variables_pattern: str,
    args: CmdArgs,
    data: dict[str, DatasetVariable],
    other_data: dict[str, Any],
    dimensions: Literal[2, 3],
):
    first_variable_name, first_variable = next(iter(data.items()))

    comps = args.get("comps")
    # Assume it's somewhat valid, because if it's not, the error should have
    # happened earlier when loading trajectories
    if np.isscalar(comps):
        comps = list(range(comps))

    palate_variable = args.get("palate")
    palate_trace = None
    if (
        palate_variable is None
        and "pal" in other_data
        and isinstance(other_data["pal"], np.ndarray)
        and other_data["pal"].ndim == 2
        and other_data["pal"].shape[1] >= 2
    ):
        palate_variable = "pal"
    if palate_variable is not None:
        palate_trace = other_data[palate_variable]
        if not isinstance(palate_trace, np.ndarray):
            raise ValueError(
                f"Palate trace variable '{palate_variable}' found but is not a numpy array"
            )
        if palate_trace.ndim != 2 or palate_trace.shape[1] < 2:
            raise ValueError(
                f"Palate trace variable '{palate_variable}' must be a 2D array with at least 2 columns for spatial data, but has shape {palate_trace.shape}"
            )
        if comps is not None:
            if max(comps) >= palate_trace.shape[1]:
                raise ValueError(
                    f"--comps {comps} is invalid for palate trace with shape {palate_trace.shape}"
                )
            palate_trace = palate_trace[:, comps]
        elif palate_trace.shape[1] > dimensions:
            palate_trace = palate_trace[:, :dimensions]
        del other_data[palate_variable]

    pharynx_variable = args.get("pharynx")
    pharynx_trace = None
    if (
        pharynx_variable is None
        and "pha" in other_data
        and isinstance(other_data["pha"], np.ndarray)
        and other_data["pha"].ndim == 2
        and other_data["pha"].shape[1] >= 2
    ):
        pharynx_variable = "pha"
    if pharynx_variable is not None:
        pharynx_trace = other_data[pharynx_variable]
        if not isinstance(pharynx_trace, np.ndarray):
            raise ValueError(
                f"Pharynx trace variable '{pharynx_variable}' found but is not a numpy array"
            )
        if pharynx_trace.ndim != 2 or pharynx_trace.shape[1] < 2:
            raise ValueError(
                f"Pharynx trace variable '{pharynx_variable}' must be a 2D array with at least 2 columns for spatial data, but has shape {pharynx_trace.shape}"
            )
        if pharynx_trace.shape[1] == 2 and dimensions == 3:
            # If only 2 columns, assume it's x/z and add a dummy y column of zeros for easier handling downstream
            # This is consistent with MVIEW, which requires pharynx traces to be 2D
            # TODO: should the extra column be y or z or customizable?
            pharynx_trace = np.hstack(
                [
                    pharynx_trace[:, 0:1],
                    np.zeros((pharynx_trace.shape[0], 1)),
                    pharynx_trace[:, 1:2],
                ]
            )
            print(
                "Your pharynx trace is 2D but your spatial data is 3D. This is allowed by MVIEW and an extra y column of zeros has been added, but editing your data to be 3D is recommended."
            )
        if comps is not None:
            if max(comps) >= pharynx_trace.shape[1]:
                raise ValueError(
                    f"--comps {comps} is invalid for pharynx trace with shape {pharynx_trace.shape}"
                )
            pharynx_trace = pharynx_trace[:, comps]
        elif pharynx_trace.shape[1] > dimensions:
            pharynx_trace = pharynx_trace[:, :dimensions]
        del other_data[pharynx_variable]

    dprocs = tuple(args.get("dproc") or ())
    dproc_processed_variables = reset_data_procedures(
        data,
        dprocs,
        (first_variable_name,),
        palate_trace,
        pharynx_trace,
    )

    # DPROCs can add trajectories, so defaults and validation below must use
    # the processed first variable rather than the pre-DPROC shape.
    first_variable = next(iter(data.values()))

    spline_trajs = args.get("spline")
    if spline_trajs is None:
        spline_trajs = [
            name
            for name, val in first_variable.trajectories.items()
            if name.startswith("T") and val.kind == "spatial"
        ]
    else:
        spline_trajs = [normalize_traj_name(name) for name in spline_trajs]
        for name in spline_trajs:
            for variable in data.values():
                if name not in variable.trajectories:
                    raise ValueError(
                        f"Spline trajectory '{name}' not found in variable '{variable.name}'"
                    )
                if variable.trajectories[name].kind != "spatial":
                    raise ValueError(
                        f"Spline trajectory '{name}' found in variable '{variable.name}' but is not spatial"
                    )

    audio_traj = args.get("audio")
    if audio_traj is None:
        audio_traj = next(
            (
                name
                for name, traj in first_variable.trajectories.items()
                if traj.kind == "audio"
            ),
            None,
        )
    else:
        audio_traj = normalize_traj_name(audio_traj)
        if audio_traj not in first_variable.trajectories:
            raise ValueError(
                f"Audio trajectory '{audio_traj}' not found among trajectories of variable '{first_variable.name}'"
            )
        if first_variable.trajectories[audio_traj].kind != "audio":
            raise ValueError(f"Audio trajectory '{audio_traj}' found but is not audio")

    framing_traj = args.get("framing", audio_traj)
    if framing_traj is None:
        framing_traj = next(iter(first_variable.trajectories.keys()))
    else:
        framing_traj = normalize_traj_name(framing_traj)
        if framing_traj not in first_variable.trajectories:
            raise ValueError(
                f"Framing trajectory '{framing_traj}' not found among trajectories of variable '{first_variable.name}'"
            )

    temporal_display = args.get("temporal_display")
    if temporal_display is None:
        temporal_display = list(first_variable.trajectories.keys())
        if audio_traj:
            temporal_display.remove(audio_traj)
            temporal_display = [
                audio_traj,
                f"{audio_traj}_SPECT",
            ] + temporal_display
    temporal_disp_specs = [
        parse_trajectory_display_spec(name, first_variable, dimensions)
        for name in temporal_display
    ]

    spatial_exclude = args.get("spatial_exclude") or []
    spatial_exclude = [normalize_traj_name(name) for name in spatial_exclude]
    for name in spatial_exclude:
        found = False
        for variable in data.values():
            if name in variable.trajectories:
                traj = variable.trajectories[name]
                if traj.kind == "spatial":
                    found = True
                    break
                else:
                    raise ValueError(
                        f"Trajectory '{name}' specified for exclusion from spatial view, but it is not a spatial trajectory (found as {traj.kind} trajectory in variable '{variable.name}')"
                    )
        if not found:
            raise ValueError(
                f"Trajectory '{name}' specified for exclusion from spatial view was not found in any variable"
            )

    min_x, min_y, min_z = float("inf"), float("inf"), float("inf")
    max_x, max_y, max_z = float("-inf"), float("-inf"), float("-inf")
    for variable in data.values():
        for traj in variable.trajectories.values():
            if traj.kind != "spatial" or traj.name in spatial_exclude:
                continue
            if dimensions == 3:
                x, y, z = traj.data.T
                min_x, max_x = min(min_x, x.min()), max(max_x, x.max())
                min_y, max_y = min(min_y, y.min()), max(max_y, y.max())
                min_z, max_z = min(min_z, z.min()), max(max_z, z.max())
            else:
                x, y = traj.data.T
                min_x, max_x = min(min_x, x.min()), max(max_x, x.max())
                min_y, max_y = min(min_y, y.min()), max(max_y, y.max())
    if palate_trace is not None:
        if dimensions == 3:
            x, y, z = palate_trace.T
            min_x, max_x = min(min_x, x.min()), max(max_x, x.max())
            min_y, max_y = min(min_y, y.min()), max(max_y, y.max())
            min_z, max_z = min(min_z, z.min()), max(max_z, z.max())
        else:
            x, y = palate_trace.T
            min_x, max_x = min(min_x, x.min()), max(max_x, x.max())
            min_y, max_y = min(min_y, y.min()), max(max_y, y.max())

    config = AppConfig(
        file=file,
        variables_pattern=variables_pattern,
        load_comps=args.get("comps"),
        data=data,
        other_data=other_data,
        palate_trace=palate_trace,
        pharynx_trace=pharynx_trace,
        spline_trajs=spline_trajs,
        polyline_spline=args.get("polyline_spline") or False,
        audio_traj=audio_traj,
        framing_traj=framing_traj,
        spatial_bounds=(
            (min_x, max_x, min_y, max_y, min_z, max_z)
            if dimensions == 3
            else (min_x, max_x, min_y, max_y)
        ),
        spatial_exclude=spatial_exclude,
        dimensions=dimensions,
        dprocs=dprocs,
        dproc_processed_variables=dproc_processed_variables,
        is_female=(args.get("sex") == "F"),
        spectral_display_cutoff_hz=args.get("spect_lim") or 11025.0,
    )

    if audio_traj is not None:
        audio_sr = first_variable.trajectories[audio_traj].sample_rate_hz
        # Consistent with MVIEW
        config.lpc_order = round(audio_sr / 1000) + (8 if config.is_female else 4)
        config.spectral_display_cutoff_hz = args.get("spect_lim") or (audio_sr / 2)

    prop_cycle = plt.rcParams["axes.prop_cycle"]
    colors = prop_cycle.by_key()["color"]
    colors_iter = iter(colors)
    colors: dict[str, Color] = {}
    for name, traj in first_variable.trajectories.items():
        colors[name] = traj.color or (
            plt.rcParams["text.color"]
            if traj.kind == "scalar" or traj.kind == "audio"
            else next(colors_iter)
        )

    return config, temporal_disp_specs, colors


def run_data_procedures(
    variable: DatasetVariable,
    palate_trace: NDArray[np.float64] | None,
    pharynx_trace: NDArray[np.float64] | None,
    procedures: Sequence[DataProcedure] | None,
    labels: Sequence[Label] = (),
) -> None:
    """Run the application DPROC instances on one variable."""
    if not procedures:
        return

    for procedure in procedures:
        result = procedure.process(
            variable,
            palate_trace=palate_trace,
            pharynx_trace=pharynx_trace,
            labels=labels,
        )
        if result is not None:
            raise TypeError(
                f"Data procedure {type(procedure).__name__}.process() must return None, not {type(result).__name__}"
            )
    if variable.trajectories:
        variable.duration_s = min(
            trajectory.n_samples / trajectory.sample_rate_hz
            for trajectory in variable.trajectories.values()
        )


def ensure_data_procedures(config: AppConfig, variable_name: str) -> None:
    """Preprocess a variable once, immediately before its window opens."""

    if variable_name in config.dproc_processed_variables:
        return
    run_data_procedures(
        config.data[variable_name],
        config.palate_trace,
        config.pharynx_trace,
        config.dprocs,
    )
    config.dproc_processed_variables.add(variable_name)


def reset_data_procedures(
    data: dict[str, DatasetVariable],
    procedures: Sequence[DataProcedure],
    variable_names: Sequence[str],
    palate_trace: NDArray[np.float64] | None,
    pharynx_trace: NDArray[np.float64] | None,
) -> set[str]:
    """Apply DPROCs to clean variables and return the processed-variable set."""

    for variable_name in variable_names:
        run_data_procedures(
            data[variable_name],
            palate_trace,
            pharynx_trace,
            procedures,
        )
    return set(variable_names)


def reload_data_procedures(
    config: AppConfig,
    procedures: Sequence[DataProcedure],
    open_variables: Sequence[str],
) -> tuple[list[TrajDisplay], dict[str, Color]]:
    """Reload source data and apply a new DPROC set to open variables."""

    restored_data, _other_data, dimensions = load_variables(
        config.file,
        config.variables_pattern,
        config.load_comps,
    )
    if dimensions != config.dimensions:
        raise ValueError("Reloaded data has a different number of spatial dimensions")
    missing_variables = [name for name in open_variables if name not in restored_data]
    if missing_variables:
        raise ValueError(
            f"Reloaded data is missing open variables: {', '.join(missing_variables)}"
        )
    processed_variables = reset_data_procedures(
        restored_data,
        procedures,
        open_variables,
        config.palate_trace,
        config.pharynx_trace,
    )

    reference_name = open_variables[0]
    reference = restored_data[reference_name]

    if (
        config.audio_traj not in reference.trajectories
        or config.audio_traj is not None
        and reference.trajectories[config.audio_traj].kind != "audio"
    ):
        audio_traj = next(
            (
                name
                for name, trajectory in reference.trajectories.items()
                if trajectory.kind == "audio"
            ),
            None,
        )
    else:
        audio_traj = config.audio_traj
    framing_traj = config.framing_traj
    if framing_traj not in reference.trajectories:
        framing_traj = audio_traj or next(iter(reference.trajectories))

    spline_trajs = [
        name
        for name, trajectory in reference.trajectories.items()
        if name.startswith("T") and trajectory.kind == "spatial"
    ]
    spatial_bounds = calculate_spatial_bounds(
        config, open_variables, data=restored_data
    )

    temporal_display = list(reference.trajectories)
    if audio_traj:
        temporal_display.remove(audio_traj)
        temporal_display = [
            audio_traj,
            f"{audio_traj}_SPECT",
        ] + temporal_display
    temporal_specs = [
        parse_trajectory_display_spec(name, reference, config.dimensions)
        for name in temporal_display
    ]
    colors = trajectory_colors(reference)

    config.data = restored_data
    config.dprocs = tuple(procedures)
    config.dproc_processed_variables = processed_variables
    config.audio_traj = audio_traj
    config.framing_traj = framing_traj
    config.spline_trajs = spline_trajs
    config.spatial_bounds = spatial_bounds
    return temporal_specs, colors


def calculate_spatial_bounds(
    config: AppConfig,
    variable_names: Sequence[str],
    data: dict[str, DatasetVariable] | None = None,
) -> tuple[float, ...]:
    dataset = config.data if data is None else data
    minima = np.full(config.dimensions, np.inf)
    maxima = np.full(config.dimensions, -np.inf)
    for variable_name in variable_names:
        for trajectory in dataset[variable_name].trajectories.values():
            if (
                trajectory.kind != "spatial"
                or trajectory.name in config.spatial_exclude
            ):
                continue
            minima = np.minimum(minima, np.nanmin(trajectory.data, axis=0))
            maxima = np.maximum(maxima, np.nanmax(trajectory.data, axis=0))
    for contour in (config.palate_trace, config.pharynx_trace):
        if contour is not None:
            minima = np.minimum(minima, np.nanmin(contour, axis=0))
            maxima = np.maximum(maxima, np.nanmax(contour, axis=0))
    if not np.all(np.isfinite(minima)) or not np.all(np.isfinite(maxima)):
        raise ValueError("Cannot determine spatial bounds after changing DPROCs")
    if config.dimensions == 3:
        return (
            float(minima[0]),
            float(maxima[0]),
            float(minima[1]),
            float(maxima[1]),
            float(minima[2]),
            float(maxima[2]),
        )
    return (
        float(minima[0]),
        float(maxima[0]),
        float(minima[1]),
        float(maxima[1]),
    )


def trajectory_colors(variable: DatasetVariable) -> dict[str, Color]:
    color_cycle = iter(plt.rcParams["axes.prop_cycle"].by_key()["color"])
    return {
        name: trajectory.color
        or (
            plt.rcParams["text.color"]
            if trajectory.kind in ("scalar", "audio")
            else next(color_cycle)
        )
        for name, trajectory in variable.trajectories.items()
    }


T = TypeVar("T")


def import_proc_ctor(mod: str | Path, prefix: str) -> type[T]:
    if isinstance(mod, Path) or mod.endswith(".py"):
        abs_path = Path(mod).resolve()
        if not abs_path.exists():
            raise FileNotFoundError(f"Procedure file not found: {mod}")
        mod_name = abs_path.stem
        spec = spec_from_file_location(mod_name, abs_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load module from path {mod}")
        proc_ctor_module = module_from_spec(spec)
        sys.modules[mod_name] = proc_ctor_module
        spec.loader.exec_module(proc_ctor_module)
    else:
        proc_ctor_module = import_module(mod)
        _, mod_name = mod.rsplit(".", 1)
        if not mod_name.startswith(f"{prefix}_"):
            raise ValueError(
                f"Procedure name must start with '{prefix}_', but got {mod_name!r}"
            )
    proc_ctor_name = (
        "".join(
            part[:1].upper() + part[1:]
            for part in mod_name[len(prefix) + 1 :].split("_")
        )
        + prefix.upper()
    )
    proc_ctor = cast(type[T], getattr(proc_ctor_module, proc_ctor_name))
    return proc_ctor
