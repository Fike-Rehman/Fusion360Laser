"""Project Phoebe - Fusion 360 entry point."""

import traceback
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import adsk.core
import adsk.fusion
import math

# Dimensions in millimeters.
BOARD_WIDTH_MM = 139.9
MATERIAL_THICKNESS_MM = 21.0

INTERIOR_WIDTH_MM = BOARD_WIDTH_MM - 2 * MATERIAL_THICKNESS_MM
INTERIOR_DEPTH_MM = BOARD_WIDTH_MM

WALL_HEIGHT_MM = 220.0  # Temporary overall height from floor underside.

ENTRANCE_DIAMETER_MM = 28.575
ENTRANCE_CENTER_ABOVE_FLOOR_MM = 150.0

ENTRANCE_PLATE_WIDTH_MM = 50.0
ENTRANCE_PLATE_HEIGHT_MM = 50.0
ENTRANCE_PLATE_THICKNESS_MM = 3.0
ENTRANCE_PLATE_CORNER_RADIUS_MM = 8.0

ROOF_SLOPE_DEG = 12.0
ROOF_THICKNESS_MM = 5.0
ROOF_SIDE_OVERHANG_MM = 20.0
ROOF_FRONT_OVERHANG_MM = 30.0
ROOF_REAR_OVERHANG_MM = 4.0
ROOF_FRONT_CORNER_RADIUS_MM = 12.0

CAMERA_CLEARANCE_FRONT_MM = 30.0

CAVITY_WALL_THICKNESS_MM = 3.0
CAVITY_INSET_MM = 2.0
CAVITY_TAB_WIDTH_MM = 16.0
CAVITY_TAB_PROJECTION_MM = 12.0
CAVITY_TAB_THICKNESS_MM = 5.0
CAVITY_MOUNT_HOLE_DIAMETER_MM = 4.0

ROOF_TAB_LENGTH_MM = 16.0       # Front-to-back length.
ROOF_TAB_PROJECTION_MM = 12.0  # Projection into the cavity.
ROOF_TAB_THICKNESS_MM = 8.0    # Vertical thickness.

# Provisional: confirm against the selected inserts before printing.
ROOF_INSERT_POCKET_DIAMETER_MM = 4.6
ROOF_INSERT_POCKET_DEPTH_MM = 5.0

ROOF_SCREW_CLEARANCE_MM = 3.4

CAVITY_RIM_WIDTH_MM = 6.0
CAVITY_RIM_DEPTH_MM = 3.0  # Measured perpendicular to the roof.

# Provisional compressed thickness of a 1 mm foam gasket.
ROOF_GASKET_COMPRESSED_MM = 0.7

ROOF_SKIRT_DEPTH_MM = 5.0
ROOF_SKIRT_THICKNESS_MM = 1.5
ROOF_SKIRT_CLEARANCE_MM = 1.5

FLOOR_HINGE_END_OFFSET_MM = 30.0
FLOOR_LEFT_GAP_MM = 1.0
FLOOR_RIGHT_GAP_MM = 4.0
FLOOR_END_GAP_MM = 1.0

# 0 = closed; 90 = hanging downward.
FLOOR_OPEN_ANGLE_DEG = 0.0

FLOOR_DRAIN_DIAMETER_MM = 9.525  # 3/8" drill bit.
FLOOR_DRAIN_EDGE_OFFSET_MM = 22.0  # Hole center from each edge.

VENT_DIAMETER_MM = 15.875  # 5/8" drill bit.
VENT_CENTER_BELOW_CEILING_MM = 15.0
VENT_END_OFFSET_MM = 35.0  # From front/back edge of side board.

DOOR_ARCH_WIDTH_MM = 80.0
DOOR_ARCH_HEIGHT_MM = 125.0
DOOR_ARCH_BAND_MM = 12.0
DOOR_ARCH_THICKNESS_MM = 3.0

def run(_context):
    """Entry point called by Fusion 360."""
    ui = None

    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            ui.messageBox(
                "Please open or create a Fusion Design before running Phoebe."
            )
            return

        helper_path = (
            Path(__file__).resolve().parents[1]
            / "src" / "geometry" / "primitives.py"
        )
        spec = spec_from_file_location("phoebe_primitives", helper_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load Phoebe's helper at {helper_path}")

        primitives = module_from_spec(spec)
        spec.loader.exec_module(primitives)
        create_panel = primitives.create_panel
        cut_entrance_hole = primitives.cut_entrance_hole

        root = design.rootComponent

        # Remove previous Phoebe test geometry.
        for occurrence in list(root.occurrences):
            if occurrence.component.name in (
                "Floor", "Left Wall", "Right Wall",
                "Back", "Front", "Interior Roof", "Entrance Plate", 
                "Outer Roof", "Camera Cavity", "Floor Hinge Front", "Floor Hinge Rear",
                "Door Arch"
            ):
                occurrence.deleteMe()

        floor_center_x_mm = (
            FLOOR_LEFT_GAP_MM - FLOOR_RIGHT_GAP_MM
        ) / 2

        floor = create_panel(
            parent=root,
            name="Floor",
            width_mm=(
                INTERIOR_WIDTH_MM
                - FLOOR_LEFT_GAP_MM
                - FLOOR_RIGHT_GAP_MM
            ),
            depth_mm=INTERIOR_DEPTH_MM - 2 * FLOOR_END_GAP_MM,
            height_mm=MATERIAL_THICKNESS_MM,
            x_mm=floor_center_x_mm,
        )

        # Dimensions of the trimmed, hinged floor.
        floor_width_mm = (
            INTERIOR_WIDTH_MM
            - FLOOR_LEFT_GAP_MM
            - FLOOR_RIGHT_GAP_MM
        )
        floor_depth_mm = INTERIOR_DEPTH_MM - 2 * FLOOR_END_GAP_MM

        drain_x_mm = floor_width_mm / 2 - FLOOR_DRAIN_EDGE_OFFSET_MM
        drain_y_mm = floor_depth_mm / 2 - FLOOR_DRAIN_EDGE_OFFSET_MM

        # Coordinates are local to the floor component.
        primitives.cut_circle_pattern(
            component=floor,
            sketch_plane=floor.xYConstructionPlane,
            centers_mm=[
                (x, y, 0)
                for x in (-drain_x_mm, drain_x_mm)
                for y in (-drain_y_mm, drain_y_mm)
            ],
            diameter_mm=FLOOR_DRAIN_DIAMETER_MM,
            reach_mm=MATERIAL_THICKNESS_MM + 1.0,
            name="Floor Drainage Holes",
        )

        # Distance from the assembly center to each wall's center.
        side_offset_mm = (
            INTERIOR_WIDTH_MM / 2 + MATERIAL_THICKNESS_MM / 2
        )
        end_offset_mm = (
            INTERIOR_DEPTH_MM / 2 + MATERIAL_THICKNESS_MM / 2
        )

        left_wall = create_panel(
            parent=root,
            name="Left Wall",
            width_mm=MATERIAL_THICKNESS_MM,
            depth_mm=INTERIOR_DEPTH_MM,
            height_mm=WALL_HEIGHT_MM,
            x_mm=-side_offset_mm,
        )

        right_wall = create_panel(
            parent=root,
            name="Right Wall",
            width_mm=MATERIAL_THICKNESS_MM,
            depth_mm=INTERIOR_DEPTH_MM,
            height_mm=WALL_HEIGHT_MM,
            x_mm=side_offset_mm,
        )

        # Ventilate the nesting space below the solid interior ceiling.
        vent_z_mm = (
            WALL_HEIGHT_MM
            - MATERIAL_THICKNESS_MM
            - VENT_CENTER_BELOW_CEILING_MM
        )

        vent_y_mm = INTERIOR_DEPTH_MM / 2 - VENT_END_OFFSET_MM

        for wall in (left_wall, right_wall):
            primitives.cut_circle_pattern(
                component=wall,
                sketch_plane=wall.yZConstructionPlane,
                centers_mm=[
                    (0, -vent_y_mm, vent_z_mm),
                    (0, vent_y_mm, vent_z_mm),
                ],
                diameter_mm=VENT_DIAMETER_MM,
                reach_mm=MATERIAL_THICKNESS_MM / 2 + 1.0,
                name="Upper Ventilation Holes",
            )

        back = create_panel(
            parent=root,
            name="Back",
            width_mm=BOARD_WIDTH_MM,
            depth_mm=MATERIAL_THICKNESS_MM,
            height_mm=WALL_HEIGHT_MM,
            y_mm=end_offset_mm,
        )

        front = create_panel(
            parent=root,
            name="Front",
            width_mm=BOARD_WIDTH_MM,
            depth_mm=MATERIAL_THICKNESS_MM,
            height_mm=WALL_HEIGHT_MM,
            y_mm=-end_offset_mm,
        )

        cut_entrance_hole(
            component=front,
            diameter_mm=ENTRANCE_DIAMETER_MM,
            center_z_mm=(
                MATERIAL_THICKNESS_MM + ENTRANCE_CENTER_ABOVE_FLOOR_MM
            ),
            thickness_mm=MATERIAL_THICKNESS_MM,
        )

        interior_roof = create_panel(
            parent=root,
            name="Interior Roof",
            width_mm=INTERIOR_WIDTH_MM,
            depth_mm=INTERIOR_DEPTH_MM,
            height_mm=MATERIAL_THICKNESS_MM,
            z_mm=WALL_HEIGHT_MM - MATERIAL_THICKNESS_MM,
        )

        entrance_center_z_mm = (
            MATERIAL_THICKNESS_MM + ENTRANCE_CENTER_ABOVE_FLOOR_MM
        )

        # Outside the front panel, toward negative Y.
        plate_center_y_mm = -(
            INTERIOR_DEPTH_MM / 2
            + MATERIAL_THICKNESS_MM
            + ENTRANCE_PLATE_THICKNESS_MM / 2
        )

        # Draw the plate flat in its local XY plane, then stand it
        # against the front wall. Extrusion points outward.
        entrance_plate = create_panel(
            parent=root,
            name="Entrance Plate",
            width_mm=ENTRANCE_PLATE_WIDTH_MM,
            depth_mm=ENTRANCE_PLATE_HEIGHT_MM,
            height_mm=ENTRANCE_PLATE_THICKNESS_MM,
            y_mm=-(
                INTERIOR_DEPTH_MM / 2 + MATERIAL_THICKNESS_MM
            ),
            z_mm=entrance_center_z_mm,
            rotation_x_deg=90,
            front_corner_radius_mm=ENTRANCE_PLATE_CORNER_RADIUS_MM,
        )

        primitives.cut_circle_pattern(
            component=entrance_plate,
            sketch_plane=entrance_plate.xYConstructionPlane,
            centers_mm=[(0, 0, 0)],
            diameter_mm=ENTRANCE_DIAMETER_MM,
            reach_mm=ENTRANCE_PLATE_THICKNESS_MM + 1.0,
            name="Entrance Plate Hole",
        )
                
        roof_angle = math.radians(ROOF_SLOPE_DEG)

        body_depth_mm = (
            INTERIOR_DEPTH_MM + 2 * MATERIAL_THICKNESS_MM
        )

        roof_width_mm = (
            BOARD_WIDTH_MM + 2 * ROOF_SIDE_OVERHANG_MM
        )

        # Horizontal coverage, viewed from above.
        roof_run_mm = (
            body_depth_mm
            + ROOF_FRONT_OVERHANG_MM
            + ROOF_REAR_OVERHANG_MM
        )

        # Actual panel length must account for its slope.
        roof_length_mm = roof_run_mm / math.cos(roof_angle)

        roof_center_y_mm = (
            ROOF_REAR_OVERHANG_MM - ROOF_FRONT_OVERHANG_MM
        ) / 2

        front_wall_y_mm = -body_depth_mm / 2

        # Height of the roof underside at its center.
        roof_center_z_mm = (
            WALL_HEIGHT_MM
            + CAMERA_CLEARANCE_FRONT_MM
            + (roof_center_y_mm - front_wall_y_mm)
            * math.tan(roof_angle)
        )

        outer_roof = create_panel(
            parent=root,
            name="Outer Roof",
            width_mm=roof_width_mm,
            depth_mm=roof_length_mm,
            height_mm=ROOF_THICKNESS_MM,
            y_mm=(
                roof_center_y_mm
                - ROOF_GASKET_COMPRESSED_MM * math.sin(roof_angle)
            ),
            z_mm=(
                roof_center_z_mm
                + ROOF_GASKET_COMPRESSED_MM * math.cos(roof_angle)
            ),
            rotation_x_deg=ROOF_SLOPE_DEG,
            front_corner_radius_mm=ROOF_FRONT_CORNER_RADIUS_MM
        )

        cavity_width_mm = (
            BOARD_WIDTH_MM - 2 * CAVITY_INSET_MM
        )
        cavity_depth_mm = (
            body_depth_mm - 2 * CAVITY_INSET_MM
        )

        # Moving inward from the front raises the roof underside.
        cavity_front_height_mm = (
            CAMERA_CLEARANCE_FRONT_MM
            + CAVITY_INSET_MM * math.tan(roof_angle)
        )

        camera_cavity = primitives.create_roof_cavity(
            parent=root,
            name="Camera Cavity",
            width_mm=cavity_width_mm,
            depth_mm=cavity_depth_mm,
            wall_mm=CAVITY_WALL_THICKNESS_MM,
            front_height_mm=cavity_front_height_mm,
            slope_deg=ROOF_SLOPE_DEG,
            base_z_mm=WALL_HEIGHT_MM,
        )

        primitives.add_cavity_mounting_tabs(
            component=camera_cavity,
            width_mm=cavity_width_mm,
            depth_mm=cavity_depth_mm,
            wall_mm=CAVITY_WALL_THICKNESS_MM,
            tab_width_mm=CAVITY_TAB_WIDTH_MM,
            tab_projection_mm=CAVITY_TAB_PROJECTION_MM,
            tab_thickness_mm=CAVITY_TAB_THICKNESS_MM,
            hole_diameter_mm=CAVITY_MOUNT_HOLE_DIAMETER_MM,
        )

        primitives.add_roof_mounting_tabs(
            component=camera_cavity,
            width_mm=cavity_width_mm,
            depth_mm=cavity_depth_mm,
            wall_mm=CAVITY_WALL_THICKNESS_MM,
            front_height_mm=cavity_front_height_mm,
            slope_deg=ROOF_SLOPE_DEG,
            tab_length_mm=ROOF_TAB_LENGTH_MM,
            tab_projection_mm=ROOF_TAB_PROJECTION_MM,
            tab_thickness_mm=ROOF_TAB_THICKNESS_MM,
        )

        primitives.add_cavity_gasket_ledge(
            component=camera_cavity,
            width_mm=cavity_width_mm,
            depth_mm=cavity_depth_mm,
            wall_mm=CAVITY_WALL_THICKNESS_MM,
            front_height_mm=cavity_front_height_mm,
            slope_deg=ROOF_SLOPE_DEG,
            rim_width_mm=CAVITY_RIM_WIDTH_MM,
            rim_depth_mm=CAVITY_RIM_DEPTH_MM,
        )

        primitives.add_roof_fastener_holes(
            cavity=camera_cavity,
            roof=outer_roof,
            cavity_width_mm=cavity_width_mm,
            cavity_depth_mm=cavity_depth_mm,
            cavity_wall_mm=CAVITY_WALL_THICKNESS_MM,
            tab_projection_mm=ROOF_TAB_PROJECTION_MM,
            tab_thickness_mm=ROOF_TAB_THICKNESS_MM,
            front_height_mm=cavity_front_height_mm,
            slope_deg=ROOF_SLOPE_DEG,
            roof_center_y_mm=roof_center_y_mm,
            roof_thickness_mm=ROOF_THICKNESS_MM,
            pocket_diameter_mm=ROOF_INSERT_POCKET_DIAMETER_MM,
            pocket_depth_mm=ROOF_INSERT_POCKET_DEPTH_MM,
            screw_clearance_mm=ROOF_SCREW_CLEARANCE_MM,
        )

        primitives.add_roof_weather_skirt(
            roof=outer_roof,
            cavity_width_mm=cavity_width_mm,
            cavity_depth_mm=cavity_depth_mm,
            roof_center_y_mm=roof_center_y_mm,
            slope_deg=ROOF_SLOPE_DEG,
            clearance_mm=ROOF_SKIRT_CLEARANCE_MM,
            thickness_mm=ROOF_SKIRT_THICKNESS_MM,
            skirt_depth_mm=ROOF_SKIRT_DEPTH_MM,
        )

        # Hinges bridge the underside seam between floor and left wall.
        hinge_x_mm = -INTERIOR_WIDTH_MM / 2
        hinge_y_mm = (
            INTERIOR_DEPTH_MM / 2 - FLOOR_HINGE_END_OFFSET_MM
        )

        for name, y_mm in (
            ("Floor Hinge Front", -hinge_y_mm),
            ("Floor Hinge Rear", hinge_y_mm),
        ):
            primitives.create_floor_hinge(
                parent=root,
                name=name,
                x_mm=hinge_x_mm,
                y_mm=y_mm,
            )

        # Preview the floor rotating about the hinge barrel axis.
        # This moves only the floor; the simplified hinges remain static.
        if FLOOR_OPEN_ANGLE_DEG != 0:
            angle = math.radians(FLOOR_OPEN_ANGLE_DEG)

            pivot_x_mm = -INTERIOR_WIDTH_MM / 2
            pivot_z_mm = -3.81 / 2  # Matches create_floor_hinge().

            # Position of the floor component origin relative to the pivot.
            dx_mm = floor_center_x_mm - pivot_x_mm
            dz_mm = -pivot_z_mm

            transform = adsk.core.Matrix3D.create()
            transform.setToRotation(
                angle,
                adsk.core.Vector3D.create(0, 1, 0),
                adsk.core.Point3D.create(0, 0, 0),
            )

            transform.translation = adsk.core.Vector3D.create(
                (
                    pivot_x_mm
                    + dx_mm * math.cos(angle)
                    + dz_mm * math.sin(angle)
                ) / 10,
                0,
                (
                    pivot_z_mm
                    - dx_mm * math.sin(angle)
                    + dz_mm * math.cos(angle)
                ) / 10,
            )

            for occurrence in root.occurrences:
                if occurrence.component.name == "Floor":
                    occurrence.transform2 = transform
                    break

        door_arch = primitives.create_door_arch(
            parent=root,
            width_mm=DOOR_ARCH_WIDTH_MM,
            height_mm=DOOR_ARCH_HEIGHT_MM,
            band_mm=DOOR_ARCH_BAND_MM,
            thickness_mm=DOOR_ARCH_THICKNESS_MM,
            front_surface_y_mm=-(
                INTERIOR_DEPTH_MM / 2 + MATERIAL_THICKNESS_MM
            ),
)           
        ui.messageBox(
            "Birdhouse body, entrance plate, both roofs, "
            "and camera cavity created successfully.\n"
            f"Cavity wall thickness: {CAVITY_WALL_THICKNESS_MM:.1f} mm."
        )

    except Exception:
        if ui is None:
            raise
        ui.messageBox(traceback.format_exc())