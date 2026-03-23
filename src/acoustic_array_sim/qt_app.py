from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from PySide6 import QtCore, QtWidgets

from acoustic_array_sim.analysis import SimulationState, rotate_local_points_z, simulate_scenario
from acoustic_array_sim.models import WorldObjectConfig
from acoustic_array_sim.scenario import load_scenario
from acoustic_array_sim.terrain import terrain_height


def _default_scenario_path() -> str:
    repo_root = Path(__file__).resolve().parents[2]
    return str(repo_root / "examples" / "basic_scenario.json")


def _display_stride(total_points: int, target_points: int = 2200) -> int:
    return max(1, int(math.ceil(total_points / target_points)))


def _downsample_series(x: np.ndarray, y: np.ndarray, target_points: int = 2200) -> tuple[np.ndarray, np.ndarray]:
    stride = _display_stride(len(x), target_points=target_points)
    return x[::stride], y[::stride]


def _heat_color(value: float) -> tuple[float, float, float, float]:
    t = float(np.clip(value, 0.0, 1.0))
    if t < 0.33:
        u = t / 0.33
        r = 0.12 + 0.55 * u
        g = 0.16 + 0.12 * u
        b = 0.38 - 0.18 * u
    elif t < 0.66:
        u = (t - 0.33) / 0.33
        r = 0.67 + 0.28 * u
        g = 0.28 + 0.42 * u
        b = 0.20 - 0.12 * u
    else:
        u = (t - 0.66) / 0.34
        r = 0.95 + 0.05 * u
        g = 0.70 + 0.26 * u
        b = 0.08 + 0.72 * u
    return (min(1.0, r), min(1.0, g), min(1.0, b), 0.98)


class Scene3DWidget(gl.GLViewWidget):
    def __init__(self, state: SimulationState) -> None:
        super().__init__()
        self.state = state
        self.setCameraPosition(distance=max(state.scenario.world.width_m, state.scenario.world.height_m) * 1.2, elevation=26, azimuth=38)
        self.opts["center"] = pg.Vector(
            state.scenario.world.width_m / 2.0,
            state.scenario.world.height_m / 2.0,
            20.0,
        )
        self.label_panel = QtWidgets.QFrame(self)
        self.label_panel.setStyleSheet("background: rgba(17, 24, 39, 190); border-radius: 8px;")
        self.label_layout = QtWidgets.QVBoxLayout(self.label_panel)
        self.label_layout.setContentsMargins(10, 8, 10, 8)
        self.label_layout.setSpacing(4)
        self._build_scene()
        self._build_label_panel()

    def _build_scene(self) -> None:
        scenario = self.state.scenario
        width = scenario.world.width_m
        height = scenario.world.height_m
        x = np.linspace(0.0, width, 35)
        y = np.linspace(0.0, height, 35)
        xx, yy = np.meshgrid(x, y)
        zz = terrain_height(scenario.terrain, xx, yy)
        terrain = gl.GLSurfacePlotItem(x=x, y=y, z=zz.T, shader="shaded", color=(0.85, 0.84, 0.78, 0.9))
        terrain.translate(0, 0, 0)
        self.addItem(terrain)

        grid = gl.GLGridItem()
        grid.scale(width / 20.0, height / 20.0, 1.0)
        grid.translate(width / 2.0, height / 2.0, 0.0)
        self.addItem(grid)

        self._add_objects()
        self._add_source_path()
        self._add_nodes()

    def _build_label_panel(self) -> None:
        title = QtWidgets.QLabel("Node Tags")
        title.setStyleSheet("color: #f9fafb; font-weight: 700;")
        self.label_layout.addWidget(title)
        subtitle = QtWidgets.QLabel(
            "Mic dots use heat + size for amplitude. Yellow = mounting yaw. Green = true 3D ray to source. Cyan = estimated 3D ray to fused estimate. Magenta = fused estimate."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #cbd5e1;")
        self.label_layout.addWidget(subtitle)
        for node in self.state.nodes:
            item = QtWidgets.QLabel(node.node_id)
            item.setStyleSheet(
                "color: #f9fafb; background: rgba(37, 99, 235, 180); "
                "border: 1px solid rgba(191, 219, 254, 150); border-radius: 4px; padding: 2px 6px;"
            )
            self.label_layout.addWidget(item)
        self.label_panel.adjustSize()

    def _add_objects(self) -> None:
        for obj in self.state.scenario.objects:
            if obj.type == "box":
                self._add_box(obj)
            else:
                self._add_cylinder(obj)

    def _add_box(self, obj: WorldObjectConfig) -> None:
        sx, sy, sz = obj.size_m
        mesh = gl.MeshData.cylinder(rows=2, cols=4, radius=[1.0, 1.0], length=1.0)
        item = gl.GLMeshItem(meshdata=mesh, smooth=False, color=pg.mkColor(obj.color), shader="shaded", drawEdges=False)
        item.scale(sx / 2.0, sy / 2.0, sz)
        item.translate(obj.position_m[0] + sx / 2.0, obj.position_m[1] + sy / 2.0, obj.position_m[2])
        self.addItem(item)

    def _add_cylinder(self, obj: WorldObjectConfig) -> None:
        mesh = gl.MeshData.cylinder(rows=12, cols=24, radius=[obj.radius_m, obj.radius_m], length=obj.height_m)
        item = gl.GLMeshItem(meshdata=mesh, smooth=True, color=pg.mkColor(obj.color), shader="shaded", drawEdges=False)
        item.translate(obj.position_m[0], obj.position_m[1], obj.position_m[2] + obj.height_m / 2.0)
        self.addItem(item)

    def _terrain_projected_path(self, origin_xy: np.ndarray, direction_xy: np.ndarray, length: float, samples: int = 20) -> np.ndarray:
        direction_xy = np.asarray(direction_xy, dtype=np.float64)
        norm = float(np.linalg.norm(direction_xy))
        if norm < 1e-9:
            direction_xy = np.array([1.0, 0.0], dtype=np.float64)
            norm = 1.0
        unit = direction_xy / norm
        distances = np.linspace(0.0, length, samples, dtype=np.float64)
        xy = origin_xy[None, :] + distances[:, None] * unit[None, :]
        xy[:, 0] = np.clip(xy[:, 0], 0.0, self.state.scenario.world.width_m)
        xy[:, 1] = np.clip(xy[:, 1], 0.0, self.state.scenario.world.height_m)
        z = terrain_height(self.state.scenario.terrain, xy[:, 0], xy[:, 1]) + 0.2
        return np.column_stack([xy[:, 0], xy[:, 1], z]).astype(np.float32)

    def _add_nodes(self) -> None:
        self.node_markers: list[gl.GLScatterPlotItem] = []
        self.mic_markers: list[gl.GLScatterPlotItem] = []
        self.mic_spokes: list[gl.GLLinePlotItem] = []
        self.axis_lines: list[gl.GLLinePlotItem] = []
        self.array_outline_lines: list[gl.GLLinePlotItem] = []
        self.facing_arrows: list[gl.GLLinePlotItem] = []
        self.facing_arrow_heads: list[gl.GLLinePlotItem] = []
        self.true_bearing_arrows: list[gl.GLLinePlotItem] = []
        self.true_bearing_arrow_heads: list[gl.GLLinePlotItem] = []
        self.bearing_arrows: list[gl.GLLinePlotItem] = []
        self.bearing_arrow_heads: list[gl.GLLinePlotItem] = []
        self.projected_true_lines: list[gl.GLLinePlotItem] = []
        self.projected_est_lines: list[gl.GLLinePlotItem] = []
        self.node_visual_mic_positions: list[np.ndarray] = []
        self.node_amplitude_scales: list[float] = []
        self.node_configs = list(self.state.scenario.nodes)
        visual_scale_m = 55.0

        for node, node_cfg in zip(self.state.nodes, self.node_configs):
            base_z = float(
                terrain_height(
                    self.state.scenario.terrain,
                    np.array([node.node_position_m[0]]),
                    np.array([node.node_position_m[1]]),
                )[0]
            )
            line_pts = np.array(
                [
                    [node.node_position_m[0], node.node_position_m[1], base_z],
                    [node.node_position_m[0], node.node_position_m[1], node.node_position_m[2]],
                ],
                dtype=np.float32,
            )
            line = gl.GLLinePlotItem(pos=line_pts, color=(0.25, 0.32, 0.4, 1.0), width=2.0, antialias=True)
            self.addItem(line)

            node_marker = gl.GLScatterPlotItem(
                pos=np.array([node.node_position_m], dtype=np.float32),
                size=6.0,
                color=(0.34, 0.42, 0.56, 0.9),
            )
            self.addItem(node_marker)
            self.node_markers.append(node_marker)

            local_mics = np.asarray(node_cfg.microphones_m, dtype=np.float64)
            rotated_local = rotate_local_points_z(local_mics, node_cfg.yaw_deg)
            visual_positions = rotated_local * visual_scale_m + node.node_position_m[None, :]
            visual_positions[:, 2] = node.node_position_m[2] + 2.0
            self.node_visual_mic_positions.append(visual_positions.astype(np.float32))

            mic_marker = gl.GLScatterPlotItem(pos=visual_positions.astype(np.float32), size=10.0)
            self.addItem(mic_marker)
            self.mic_markers.append(mic_marker)
            amp_scale = float(np.percentile(np.abs(node.audio), 99.2))
            self.node_amplitude_scales.append(max(1e-6, amp_scale))

            center = np.array(node.node_position_m, dtype=np.float32)
            center[2] = node.node_position_m[2] + 2.0
            for mic_pos in visual_positions:
                spoke = gl.GLLinePlotItem(
                    pos=np.array([center, mic_pos], dtype=np.float32),
                    color=(0.58, 0.65, 0.75, 0.45),
                    width=2.0,
                    antialias=True,
                )
                self.addItem(spoke)
                self.mic_spokes.append(spoke)

            if visual_positions.shape[0] >= 4:
                outline_order = [0, 1, 2, 3, 0]
                outline = gl.GLLinePlotItem(
                    pos=np.array([visual_positions[i] for i in outline_order], dtype=np.float32),
                    color=(0.82, 0.87, 0.95, 0.65),
                    width=2.0,
                    antialias=True,
                )
                self.addItem(outline)
                self.array_outline_lines.append(outline)

            if visual_positions.shape[0] >= 4:
                x_axis = gl.GLLinePlotItem(
                    pos=np.array([visual_positions[0], visual_positions[2]], dtype=np.float32),
                    color=(0.92, 0.26, 0.21, 0.32),
                    width=2.0,
                    antialias=True,
                )
                y_axis = gl.GLLinePlotItem(
                    pos=np.array([visual_positions[1], visual_positions[3]], dtype=np.float32),
                    color=(0.13, 0.77, 0.37, 0.32),
                    width=2.0,
                    antialias=True,
                )
                self.addItem(x_axis)
                self.addItem(y_axis)
                self.axis_lines.extend([x_axis, y_axis])

            yaw_rad = np.deg2rad(node_cfg.yaw_deg)
            forward = np.array([np.cos(yaw_rad), np.sin(yaw_rad), 0.0], dtype=np.float32)
            arrow_start = np.array(node.node_position_m, dtype=np.float32) + np.array([0.0, 0.0, 2.4], dtype=np.float32)
            arrow_end = arrow_start + forward * 28.0
            arrow = gl.GLLinePlotItem(
                pos=np.array([arrow_start, arrow_end], dtype=np.float32),
                color=(1.0, 0.84, 0.04, 1.0),
                width=4.0,
                antialias=True,
            )
            self.addItem(arrow)
            self.facing_arrows.append(arrow)

            head_len = 7.5
            left_dir = np.array(
                [
                    np.cos(yaw_rad + np.deg2rad(155.0)),
                    np.sin(yaw_rad + np.deg2rad(155.0)),
                    0.0,
                ],
                dtype=np.float32,
            )
            right_dir = np.array(
                [
                    np.cos(yaw_rad - np.deg2rad(155.0)),
                    np.sin(yaw_rad - np.deg2rad(155.0)),
                    0.0,
                ],
                dtype=np.float32,
            )
            left_head = gl.GLLinePlotItem(
                pos=np.array([arrow_end, arrow_end + left_dir * head_len], dtype=np.float32),
                color=(1.0, 0.84, 0.04, 1.0),
                width=3.0,
                antialias=True,
            )
            right_head = gl.GLLinePlotItem(
                pos=np.array([arrow_end, arrow_end + right_dir * head_len], dtype=np.float32),
                color=(1.0, 0.84, 0.04, 1.0),
                width=3.0,
                antialias=True,
            )
            self.addItem(left_head)
            self.addItem(right_head)
            self.facing_arrow_heads.extend([left_head, right_head])

            true_color = (0.34, 0.9, 0.48, 0.95)
            true_start = np.array(node.node_position_m, dtype=np.float32) + np.array([0.0, 0.0, 5.2], dtype=np.float32)
            true_end = true_start + np.array([0.0, 1.0, 0.0], dtype=np.float32) * 22.0
            true_arrow = gl.GLLinePlotItem(
                pos=np.array([true_start, true_end], dtype=np.float32),
                color=true_color,
                width=4.0,
                antialias=True,
            )
            left_true_head = gl.GLLinePlotItem(
                pos=np.array([true_end, true_end], dtype=np.float32),
                color=true_color,
                width=3.0,
                antialias=True,
            )
            right_true_head = gl.GLLinePlotItem(
                pos=np.array([true_end, true_end], dtype=np.float32),
                color=true_color,
                width=3.0,
                antialias=True,
            )
            self.addItem(true_arrow)
            self.addItem(left_true_head)
            self.addItem(right_true_head)
            self.true_bearing_arrows.append(true_arrow)
            self.true_bearing_arrow_heads.extend([left_true_head, right_true_head])

            bearing_color = (0.16, 0.86, 0.96, 0.95)
            bearing_start = np.array(node.node_position_m, dtype=np.float32) + np.array([0.0, 0.0, 3.8], dtype=np.float32)
            bearing_end = bearing_start + np.array([0.0, 1.0, 0.0], dtype=np.float32) * 22.0
            bearing_arrow = gl.GLLinePlotItem(
                pos=np.array([bearing_start, bearing_end], dtype=np.float32),
                color=bearing_color,
                width=4.0,
                antialias=True,
            )
            left_bearing_head = gl.GLLinePlotItem(
                pos=np.array([bearing_end, bearing_end], dtype=np.float32),
                color=bearing_color,
                width=3.0,
                antialias=True,
            )
            right_bearing_head = gl.GLLinePlotItem(
                pos=np.array([bearing_end, bearing_end], dtype=np.float32),
                color=bearing_color,
                width=3.0,
                antialias=True,
            )
            self.addItem(bearing_arrow)
            self.addItem(left_bearing_head)
            self.addItem(right_bearing_head)
            self.bearing_arrows.append(bearing_arrow)
            self.bearing_arrow_heads.extend([left_bearing_head, right_bearing_head])

            projected_true = gl.GLLinePlotItem(
                pos=np.array([[node.node_position_m[0], node.node_position_m[1], base_z + 0.2]], dtype=np.float32),
                color=(0.34, 0.9, 0.48, 0.2),
                width=2.0,
                antialias=True,
            )
            projected_est = gl.GLLinePlotItem(
                pos=np.array([[node.node_position_m[0], node.node_position_m[1], base_z + 0.2]], dtype=np.float32),
                color=(0.16, 0.86, 0.96, 0.18),
                width=2.0,
                antialias=True,
            )
            self.addItem(projected_true)
            self.addItem(projected_est)
            self.projected_true_lines.append(projected_true)
            self.projected_est_lines.append(projected_est)

        self._update_node_mic_visuals(0)
        self._update_bearing_visuals(0)

    def _add_source_path(self) -> None:
        path = gl.GLLinePlotItem(pos=self.state.source_positions.astype(np.float32), color=(0.98, 0.45, 0.09, 1.0), width=2.5, antialias=True)
        self.addItem(path)

        self.source_marker = gl.GLScatterPlotItem(
            pos=np.array([self.state.source_positions[0]], dtype=np.float32),
            size=16.0,
            color=(0.96, 0.62, 0.05, 1.0),
        )
        self.addItem(self.source_marker)

        self.fused_marker = gl.GLScatterPlotItem(
            pos=np.empty((0, 3), dtype=np.float32),
            size=16.0,
            color=(0.92, 0.2, 0.83, 0.96),
        )
        self.addItem(self.fused_marker)

    def set_frame(self, frame_index: int) -> None:
        pos = np.array([self.state.source_positions[frame_index]], dtype=np.float32)
        self.source_marker.setData(pos=pos)
        self._update_node_mic_visuals(frame_index)
        self._update_bearing_visuals(frame_index)

    def _update_node_mic_visuals(self, frame_index: int) -> None:
        for node, mic_marker, visual_positions, amp_scale in zip(
            self.state.nodes,
            self.mic_markers,
            self.node_visual_mic_positions,
            self.node_amplitude_scales,
        ):
            amplitudes = np.abs(node.audio[frame_index]).astype(np.float32)
            colors = []
            sizes = []
            for amp in amplitudes:
                t = min(1.0, float(amp) / amp_scale)
                colors.append(_heat_color(t))
                sizes.append(8.0 + 24.0 * t)
            mic_marker.setData(pos=visual_positions, color=np.array(colors, dtype=np.float32), size=np.array(sizes, dtype=np.float32))

    def _update_bearing_visuals(self, frame_index: int) -> None:
        head_len = 8.0
        for idx, node in enumerate(self.state.nodes):
            true_origin = np.array(node.node_position_m, dtype=np.float32) + np.array([0.0, 0.0, 5.2], dtype=np.float32)
            true_target = self.state.source_positions[frame_index].astype(np.float32)
            true_end = true_target
            true_direction_xyz = np.array(node.true_bearing_world_xyz[frame_index], dtype=np.float32)
            if float(np.linalg.norm(true_direction_xyz)) < 1e-6:
                true_direction_xyz = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            true_direction_xyz = true_direction_xyz / max(1e-6, float(np.linalg.norm(true_direction_xyz)))
            true_color = np.array([(0.34, 0.9, 0.48, 0.9)] * 2, dtype=np.float32)
            self.true_bearing_arrows[idx].setData(pos=np.array([true_origin, true_end], dtype=np.float32), color=true_color)

            true_dir_xy = true_direction_xyz[:2]
            true_angle = float(np.arctan2(true_dir_xy[1], true_dir_xy[0]))
            true_left_dir = np.array([np.cos(true_angle + np.deg2rad(155.0)), np.sin(true_angle + np.deg2rad(155.0)), 0.0], dtype=np.float32)
            true_right_dir = np.array([np.cos(true_angle - np.deg2rad(155.0)), np.sin(true_angle - np.deg2rad(155.0)), 0.0], dtype=np.float32)
            self.true_bearing_arrow_heads[idx * 2].setData(
                pos=np.array([true_end, true_end + true_left_dir * head_len], dtype=np.float32),
                color=true_color,
            )
            self.true_bearing_arrow_heads[idx * 2 + 1].setData(
                pos=np.array([true_end, true_end + true_right_dir * head_len], dtype=np.float32),
                color=true_color,
            )

            est_origin = np.array(node.node_position_m, dtype=np.float32) + np.array([0.0, 0.0, 3.8], dtype=np.float32)
            confidence = float(node.bearing_confidence[frame_index])
            fused_xyz = self.state.fused_estimate_xyz[frame_index]
            est_direction_xyz = np.array(node.bearing_world_xyz[frame_index], dtype=np.float32)
            has_fused_target = not np.any(np.isnan(fused_xyz)) and float(np.linalg.norm(est_direction_xyz)) >= 1e-6
            if has_fused_target:
                est_end = fused_xyz.astype(np.float32)
                est_direction_xyz = est_direction_xyz / max(1e-6, float(np.linalg.norm(est_direction_xyz)))
            else:
                est_direction_xyz = np.array([0.0, 1.0, 0.0], dtype=np.float32)
                est_end = est_origin + est_direction_xyz * 18.0
                confidence = 0.0
            est_alpha = 0.25 + 0.7 * confidence
            est_color = np.array([(0.16, 0.86, 0.96, est_alpha)] * 2, dtype=np.float32)
            self.bearing_arrows[idx].setData(pos=np.array([est_origin, est_end], dtype=np.float32), color=est_color)

            est_dir_xy = est_direction_xyz[:2]
            est_angle = float(np.arctan2(est_dir_xy[1], est_dir_xy[0]))
            est_left_dir = np.array([np.cos(est_angle + np.deg2rad(155.0)), np.sin(est_angle + np.deg2rad(155.0)), 0.0], dtype=np.float32)
            est_right_dir = np.array([np.cos(est_angle - np.deg2rad(155.0)), np.sin(est_angle - np.deg2rad(155.0)), 0.0], dtype=np.float32)
            self.bearing_arrow_heads[idx * 2].setData(
                pos=np.array([est_end, est_end + est_left_dir * head_len], dtype=np.float32),
                color=est_color,
            )
            self.bearing_arrow_heads[idx * 2 + 1].setData(
                pos=np.array([est_end, est_end + est_right_dir * head_len], dtype=np.float32),
                color=est_color,
            )

            node_xy = np.array(node.node_position_m[:2], dtype=np.float64)
            true_projected = self._terrain_projected_path(node_xy, node.true_bearing_world_xy[frame_index], length=380.0)
            est_projected = self._terrain_projected_path(node_xy, node.bearing_world_xy[frame_index], length=380.0)
            self.projected_true_lines[idx].setData(pos=true_projected, color=np.array([(0.34, 0.9, 0.48, 0.18)] * len(true_projected), dtype=np.float32))
            self.projected_est_lines[idx].setData(pos=est_projected, color=np.array([(0.16, 0.86, 0.96, 0.18 + 0.2 * confidence)] * len(est_projected), dtype=np.float32))

        fused_xyz = self.state.fused_estimate_xyz[frame_index]
        fused_conf = float(self.state.fused_estimate_confidence[frame_index])
        if np.any(np.isnan(fused_xyz)):
            self.fused_marker.setData(pos=np.empty((0, 3), dtype=np.float32))
        else:
            self.fused_marker.setData(
                pos=np.array([[fused_xyz[0], fused_xyz[1], fused_xyz[2]]], dtype=np.float32),
                size=10.0 + 12.0 * fused_conf,
                color=np.array([(0.92, 0.2, 0.83, 0.55 + 0.4 * fused_conf)], dtype=np.float32),
            )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        margin = 12
        self.label_panel.adjustSize()
        self.label_panel.move(margin, margin)


class SensorNodeWidget(QtWidgets.QWidget):
    def __init__(self, node_state, timeline_s: np.ndarray, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.node_state = node_state
        self.timeline_s = timeline_s
        self.display_timeline_s, self.display_rms = _downsample_series(timeline_s, node_state.rms)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        title = QtWidgets.QLabel(node_state.node_id)
        title.setStyleSheet("font-weight: 700; font-size: 14px;")
        layout.addWidget(title)

        self.rms_plot = pg.PlotWidget()
        self.rms_plot.setBackground("#111827")
        self.rms_plot.setLabel("left", "RMS")
        self.rms_plot.setLabel("bottom", "Time", units="s")
        self.rms_plot.showGrid(x=True, y=True, alpha=0.2)
        self.rms_plot.setMouseEnabled(x=False, y=False)
        self.rms_plot.setMenuEnabled(False)
        self.rms_curve = self.rms_plot.plot(self.display_timeline_s, self.display_rms, pen=pg.mkPen("#3b82f6", width=2))
        self.rms_vline = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#f59e0b", width=2, style=QtCore.Qt.PenStyle.DotLine))
        self.rms_plot.addItem(self.rms_vline)
        layout.addWidget(self.rms_plot, stretch=1)

        self.amp_plot = pg.PlotWidget()
        self.amp_plot.setBackground("#111827")
        self.amp_plot.setLabel("left", "Amplitude")
        self.amp_plot.setLabel("bottom", "Mic Channel")
        self.amp_plot.showGrid(x=True, y=True, alpha=0.2)
        self.amp_plot.setMouseEnabled(x=False, y=False)
        self.amp_plot.setMenuEnabled(False)
        self.bar = pg.BarGraphItem(
            x=np.arange(node_state.audio.shape[1]),
            height=np.zeros(node_state.audio.shape[1]),
            width=0.65,
            brush=pg.mkBrush("#8b5cf6"),
        )
        self.amp_plot.addItem(self.bar)
        layout.addWidget(self.amp_plot, stretch=1)

    def set_frame(self, frame_index: int) -> None:
        time_s = float(self.timeline_s[frame_index])
        self.rms_vline.setPos(time_s)
        amplitudes = np.abs(self.node_state.audio[frame_index])
        self.bar.setOpts(x=np.arange(len(amplitudes)), height=amplitudes, width=0.65, brush=pg.mkBrush("#8b5cf6"))


class ArrayGridWidget(QtWidgets.QWidget):
    def __init__(self, microphone_positions_m: np.ndarray, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.microphone_positions_m = np.asarray(microphone_positions_m, dtype=np.float32)
        self.channel_count = self.microphone_positions_m.shape[0]
        self.max_extent = max(0.25, float(np.max(np.abs(self.microphone_positions_m[:, :2]))) * 1.8)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.plot = pg.PlotWidget()
        self.plot.setBackground("#111827")
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.setMenuEnabled(False)
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setLabel("left", "Local Y")
        self.plot.setLabel("bottom", "Local X")
        self.plot.setFixedHeight(180)
        self.plot.setAspectLocked(True)

        self.plot.setXRange(-self.max_extent, self.max_extent, padding=0.0)
        self.plot.setYRange(-self.max_extent, self.max_extent, padding=0.0)

        self.center_marker = pg.ScatterPlotItem(
            x=[0.0],
            y=[0.0],
            size=18,
            brush=pg.mkBrush("#334155"),
            pen=pg.mkPen("#94a3b8", width=1.5),
        )
        self.plot.addItem(self.center_marker)

        self.mic_scatter = pg.ScatterPlotItem(size=20, pxMode=True)
        self.plot.addItem(self.mic_scatter)

        true_pen = pg.mkPen("#4ade80", width=2.2)
        est_pen = pg.mkPen("#22d3ee", width=2.5)
        self.true_bearing_line = self.plot.plot([], [], pen=true_pen)
        self.true_bearing_head_left = self.plot.plot([], [], pen=true_pen)
        self.true_bearing_head_right = self.plot.plot([], [], pen=true_pen)
        self.est_bearing_line = self.plot.plot([], [], pen=est_pen)
        self.est_bearing_head_left = self.plot.plot([], [], pen=est_pen)
        self.est_bearing_head_right = self.plot.plot([], [], pen=est_pen)
        self.bearing_text = pg.TextItem(text="", color="#cbd5e1", anchor=(0.0, 0.0))
        self.bearing_text.setPos(-self.max_extent, self.max_extent)
        self.plot.addItem(self.bearing_text)

        self.text_items: list[pg.TextItem] = []
        for idx, pos in enumerate(self.microphone_positions_m[:, :2]):
            text = pg.TextItem(text=f"ch{idx}", color="#e5e7eb", anchor=(0.5, 1.6))
            text.setPos(float(pos[0]), float(pos[1]))
            self.plot.addItem(text)
            self.text_items.append(text)

        layout.addWidget(self.plot)
        self.set_frame(
            np.zeros(self.channel_count, dtype=np.float32),
            np.zeros(2, dtype=np.float32),
            np.zeros(2, dtype=np.float32),
            0.0,
            0.0,
            0.0,
        )

    def _set_arrow(
        self,
        line,
        head_left,
        head_right,
        direction_xy: np.ndarray,
        confidence: float,
    ) -> None:
        direction = np.asarray(direction_xy[:2], dtype=np.float32)
        norm = float(np.linalg.norm(direction))
        if norm < 1e-6:
            line.setData([], [])
            head_left.setData([], [])
            head_right.setData([], [])
            return

        direction = direction / norm
        length = self.max_extent * (0.52 + 0.28 * confidence)
        end = direction * length
        head_len = self.max_extent * 0.14
        angle = math.atan2(float(direction[1]), float(direction[0]))
        left_dir = np.array([math.cos(angle + math.radians(155.0)), math.sin(angle + math.radians(155.0))], dtype=np.float32)
        right_dir = np.array([math.cos(angle - math.radians(155.0)), math.sin(angle - math.radians(155.0))], dtype=np.float32)
        line.setData([0.0, float(end[0])], [0.0, float(end[1])])
        head_left.setData(
            [float(end[0]), float(end[0] + left_dir[0] * head_len)],
            [float(end[1]), float(end[1] + left_dir[1] * head_len)],
        )
        head_right.setData(
            [float(end[0]), float(end[0] + right_dir[0] * head_len)],
            [float(end[1]), float(end[1] + right_dir[1] * head_len)],
        )

    def set_frame(
        self,
        amplitudes: np.ndarray,
        est_bearing_local_xy: np.ndarray,
        true_bearing_local_xy: np.ndarray,
        est_bearing_angle_deg: float,
        true_bearing_angle_deg: float,
        confidence: float,
    ) -> None:
        scale = max(1e-6, float(np.percentile(amplitudes, 95))) if np.any(amplitudes > 0) else 1.0
        spots = []
        for idx, pos in enumerate(self.microphone_positions_m[:, :2]):
            value = float(amplitudes[idx]) if idx < len(amplitudes) else 0.0
            intensity = min(1.0, value / scale)
            r, g, b, _ = _heat_color(intensity)
            spots.append(
                {
                    "pos": (float(pos[0]), float(pos[1])),
                    "data": idx,
                    "brush": pg.mkBrush(int(r * 255), int(g * 255), int(b * 255), 220),
                    "pen": pg.mkPen("#e5e7eb", width=1.0),
                    "size": 16 + 12 * intensity,
                }
            )
            self.text_items[idx].setText(f"ch{idx}\n{value:.3f}")
        self.mic_scatter.setData(spots)

        self._set_arrow(self.true_bearing_line, self.true_bearing_head_left, self.true_bearing_head_right, true_bearing_local_xy, 1.0)
        self._set_arrow(self.est_bearing_line, self.est_bearing_head_left, self.est_bearing_head_right, est_bearing_local_xy, confidence)
        self.bearing_text.setText(
            f"true: {true_bearing_angle_deg:.0f} deg  est: {est_bearing_angle_deg:.0f} deg  conf: {confidence:.2f}"
        )


class HeatmapPanel(QtWidgets.QWidget):
    def __init__(self, state: SimulationState, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.window_size = min(240, len(state.timeline_s))
        self.image_items: list[pg.ImageItem] = []
        self.cursor_lines: list[pg.InfiniteLine] = []
        self.summary_labels: list[QtWidgets.QLabel] = []
        self.array_grid_widgets: list[ArrayGridWidget] = []

        layout = QtWidgets.QGridLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)

        for idx, node in enumerate(state.nodes):
            box = QtWidgets.QGroupBox(node.node_id)
            box_layout = QtWidgets.QVBoxLayout(box)
            box_layout.setContentsMargins(6, 6, 6, 6)

            summary = QtWidgets.QLabel("distance: -   delay: -   peak amp: -   true: -   est: -   err: -")
            summary.setStyleSheet("color: #cbd5e1;")
            box_layout.addWidget(summary)

            local_mic_positions = node.microphone_world_positions_m - node.node_position_m[None, :]
            grid_widget = ArrayGridWidget(local_mic_positions)
            box_layout.addWidget(grid_widget)

            plot = pg.PlotWidget()
            plot.setBackground("#111827")
            plot.setMouseEnabled(x=False, y=False)
            plot.setMenuEnabled(False)
            plot.showGrid(x=True, y=True, alpha=0.15)
            plot.setLabel("left", "Channel")
            plot.setLabel("bottom", "Recent Samples")

            image = pg.ImageItem(axisOrder="row-major")
            plot.addItem(image)
            plot.getViewBox().invertY(True)
            plot.setLimits(xMin=0, xMax=self.window_size, yMin=0, yMax=node.audio.shape[1])
            plot.setXRange(0, self.window_size, padding=0.0)
            plot.setYRange(0, node.audio.shape[1], padding=0.0)

            cursor = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#f59e0b", width=2))
            plot.addItem(cursor)

            box_layout.addWidget(plot)
            layout.addWidget(box, idx // 2, idx % 2)
            self.image_items.append(image)
            self.cursor_lines.append(cursor)
            self.summary_labels.append(summary)
            self.array_grid_widgets.append(grid_widget)

    def set_frame(self, frame_index: int) -> None:
        for node, image, cursor, summary, grid_widget in zip(
            self.state.nodes,
            self.image_items,
            self.cursor_lines,
            self.summary_labels,
            self.array_grid_widgets,
        ):
            start = max(0, frame_index - self.window_size + 1)
            end = frame_index + 1
            window = np.abs(node.audio[start:end].T)
            if window.shape[1] < self.window_size:
                pad = np.zeros((window.shape[0], self.window_size - window.shape[1]), dtype=window.dtype)
                window = np.hstack([pad, window])
            image.setImage(window, autoLevels=False)
            levels = (0.0, max(1e-6, float(np.max(window))))
            image.setLevels(levels)
            cursor.setPos(self.window_size - 1)
            min_distance = float(np.min(node.distances_m[frame_index]))
            min_delay = float(np.min(node.delays_ms[frame_index]))
            current_amplitudes = np.abs(node.audio[frame_index])
            peak_amp = float(np.max(current_amplitudes))
            local_bearing_deg = float(
                np.rad2deg(np.arctan2(node.bearing_local_xy[frame_index, 1], node.bearing_local_xy[frame_index, 0]))
            )
            true_local_bearing_deg = float(
                np.rad2deg(np.arctan2(node.true_bearing_local_xy[frame_index, 1], node.true_bearing_local_xy[frame_index, 0]))
            )
            true_bearing_deg = float(node.true_bearing_angle_deg[frame_index])
            bearing_deg = float(node.bearing_angle_deg[frame_index])
            confidence = float(node.bearing_confidence[frame_index])
            error_deg = float(node.bearing_error_deg[frame_index])
            summary.setText(
                f"distance: {min_distance:.1f} m   delay: {min_delay:.2f} ms   "
                f"peak amp: {peak_amp:.3f}   true: {true_bearing_deg:.0f} deg   est: {bearing_deg:.0f} deg   err: {error_deg:.1f} deg"
            )
            grid_widget.set_frame(
                current_amplitudes,
                node.bearing_local_xy[frame_index],
                node.true_bearing_local_xy[frame_index],
                local_bearing_deg,
                true_local_bearing_deg,
                confidence,
            )


class StatsPanel(QtWidgets.QGroupBox):
    def __init__(self, state: SimulationState, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__("Source Stats", parent)
        self.state = state
        self.labels: dict[str, QtWidgets.QLabel] = {}
        layout = QtWidgets.QFormLayout(self)
        for key in [
            "Time",
            "Position",
            "Nearest Node",
            "Nearest Distance",
            "Fused XYZ",
            "Fused Error",
            "Duration",
            "Sample Rate",
            "Nodes",
            "Objects",
            "Terrain",
        ]:
            value = QtWidgets.QLabel("-")
            value.setStyleSheet("font-weight: 600;")
            layout.addRow(f"{key}:", value)
            self.labels[key] = value

        self.labels["Duration"].setText(f"{state.duration_s:.2f} s")
        self.labels["Sample Rate"].setText(f"{state.sample_rate_hz} Hz")
        self.labels["Nodes"].setText(str(len(state.nodes)))
        self.labels["Objects"].setText(str(len(state.scenario.objects)))
        self.labels["Terrain"].setText(state.scenario.terrain.kind)

    def set_frame(self, frame_index: int) -> None:
        pos = self.state.source_positions[frame_index]
        distances = [float(np.min(node.distances_m[frame_index])) for node in self.state.nodes]
        nearest_idx = int(np.argmin(distances))
        self.labels["Time"].setText(f"{self.state.timeline_s[frame_index]:.2f} s")
        self.labels["Position"].setText(f"({pos[0]:.1f}, {pos[1]:.1f}, {pos[2]:.1f})")
        self.labels["Nearest Node"].setText(self.state.nodes[nearest_idx].node_id)
        self.labels["Nearest Distance"].setText(f"{distances[nearest_idx]:.1f} m")
        fused_xyz = self.state.fused_estimate_xyz[frame_index]
        if np.any(np.isnan(fused_xyz)):
            self.labels["Fused XYZ"].setText("n/a")
            self.labels["Fused Error"].setText("n/a")
        else:
            self.labels["Fused XYZ"].setText(f"({fused_xyz[0]:.1f}, {fused_xyz[1]:.1f}, {fused_xyz[2]:.1f})")
            self.labels["Fused Error"].setText(f"{self.state.fused_estimate_error_m[frame_index]:.1f} m")


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, state: SimulationState) -> None:
        super().__init__()
        self.state = state
        self.frame_index = 0
        self.setWindowTitle("Acoustic Array Simulator")
        self.resize(1680, 1060)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.display_timeline_s = None
        self.display_node_rms: list[np.ndarray] = []
        self._build_ui()
        self.set_frame(0)

    def _build_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        controls = QtWidgets.QHBoxLayout()
        self.play_button = QtWidgets.QPushButton("Play")
        self.pause_button = QtWidgets.QPushButton("Pause")
        self.reset_button = QtWidgets.QPushButton("Reset")
        self.speed_box = QtWidgets.QComboBox()
        self.speed_box.addItems(["1x", "2x", "4x", "8x"])
        controls.addWidget(self.play_button)
        controls.addWidget(self.pause_button)
        controls.addWidget(self.reset_button)
        controls.addWidget(QtWidgets.QLabel("Speed"))
        controls.addWidget(self.speed_box)
        controls.addStretch(1)
        root.addLayout(controls)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        self.scene_widget = Scene3DWidget(self.state)
        self.scene_widget.setMinimumHeight(560)
        splitter.addWidget(self.scene_widget)

        right_panel = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.stats_panel = StatsPanel(self.state)
        right_layout.addWidget(self.stats_panel)

        self.global_plot = pg.PlotWidget()
        self.global_plot.setBackground("#111827")
        self.global_plot.setLabel("left", "Node RMS")
        self.global_plot.setLabel("bottom", "Time", units="s")
        self.global_plot.showGrid(x=True, y=True, alpha=0.2)
        self.global_plot.setMouseEnabled(x=False, y=False)
        self.global_plot.setMenuEnabled(False)
        self.global_lines = []
        palette = ["#3b82f6", "#8b5cf6", "#ef4444", "#10b981"]
        self.display_timeline_s, _ = _downsample_series(self.state.timeline_s, self.state.nodes[0].rms)
        for idx, node in enumerate(self.state.nodes):
            _, display_rms = _downsample_series(self.state.timeline_s, node.rms)
            self.display_node_rms.append(display_rms)
            line = self.global_plot.plot(self.display_timeline_s, display_rms, pen=pg.mkPen(palette[idx % len(palette)], width=2), name=node.node_id)
            self.global_lines.append(line)
        self.global_vline = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#f59e0b", width=2))
        self.global_plot.addItem(self.global_vline)
        right_layout.addWidget(self.global_plot, stretch=1)
        splitter.addWidget(right_panel)
        splitter.setSizes([1180, 420])
        root.addWidget(splitter, stretch=3)

        self.node_widgets: list[SensorNodeWidget] = []
        self.heatmap_panel = HeatmapPanel(self.state)
        root.addWidget(self.heatmap_panel, stretch=2)

        slider_row = QtWidgets.QHBoxLayout()
        self.timeline_label = QtWidgets.QLabel("Time: 0.00 s")
        self.timeline_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.timeline_slider.setMinimum(0)
        self.timeline_slider.setMaximum(len(self.state.timeline_s) - 1)
        self.timeline_slider.setSingleStep(max(1, self.state.sample_rate_hz // 30))
        self.timeline_slider.setPageStep(max(1, self.state.sample_rate_hz // 10))
        slider_row.addWidget(self.timeline_label)
        slider_row.addWidget(self.timeline_slider, stretch=1)
        root.addLayout(slider_row)

        self.play_button.clicked.connect(self.start_playback)
        self.pause_button.clicked.connect(self.stop_playback)
        self.reset_button.clicked.connect(lambda: self.set_frame(0))
        self.timeline_slider.valueChanged.connect(self.set_frame)

    def playback_interval_ms(self) -> int:
        speed_map = {"1x": 1, "2x": 2, "4x": 4, "8x": 8}
        speed = speed_map[self.speed_box.currentText()]
        base_fps = 24
        interval = max(12, int(1000 / (base_fps * speed)))
        return interval

    def frame_stride(self) -> int:
        speed_map = {"1x": 1, "2x": 2, "4x": 4, "8x": 8}
        speed = speed_map[self.speed_box.currentText()]
        return max(1, int(self.state.sample_rate_hz / 24) * speed)

    def start_playback(self) -> None:
        self.timer.start(self.playback_interval_ms())

    def stop_playback(self) -> None:
        self.timer.stop()

    def _tick(self) -> None:
        next_frame = self.frame_index + self.frame_stride()
        if next_frame >= len(self.state.timeline_s):
            next_frame = len(self.state.timeline_s) - 1
            self.stop_playback()
        self.set_frame(next_frame)

    def set_frame(self, frame_index: int) -> None:
        self.frame_index = int(np.clip(frame_index, 0, len(self.state.timeline_s) - 1))
        self.timeline_slider.blockSignals(True)
        self.timeline_slider.setValue(self.frame_index)
        self.timeline_slider.blockSignals(False)
        self.timeline_label.setText(f"Time: {self.state.timeline_s[self.frame_index]:.2f} s")
        self.scene_widget.set_frame(self.frame_index)
        self.stats_panel.set_frame(self.frame_index)
        self.global_vline.setPos(float(self.state.timeline_s[self.frame_index]))
        self.heatmap_panel.set_frame(self.frame_index)


def main() -> None:
    app = QtWidgets.QApplication(sys.argv)
    pg.setConfigOptions(antialias=True)
    scenario_path = sys.argv[1] if len(sys.argv) > 1 else _default_scenario_path()
    scenario = load_scenario(scenario_path)
    state = simulate_scenario(scenario)
    window = MainWindow(state)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
